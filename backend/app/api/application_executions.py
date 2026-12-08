"""Candidate submission authorization and mock execution. No employer is contacted."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import (
    get_current_user, require_admin, require_platform_host, require_staff_member, require_staff_permission,
)
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.pagination import PageParams, page_params
from backend.app.models import StaffMember, User
from backend.app.services import application_execution_service as executions

router = APIRouter(prefix="/application-executions", tags=["application-executions"])
staff_router = APIRouter(
    prefix="/staff/application-executions",
    tags=["staff"],
    dependencies=[Depends(require_platform_host), Depends(require_staff_permission("candidates.assigned.read"))],
)
admin_router = APIRouter(
    prefix="/admin/application-executions",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


class AuthorizationIn(BaseModel):
    preparation_id: uuid.UUID
    resume_id: uuid.UUID


class StatementIn(BaseModel):
    statement: str = Field(min_length=8, max_length=300)


class RequestIn(BaseModel):
    authorization_id: uuid.UUID
    idempotency_key: str = Field(min_length=8, max_length=80)


class ScenarioIn(BaseModel):
    scenario: str = Field(default="success", max_length=32)


class ResolutionIn(BaseModel):
    resolution: str = Field(min_length=4, max_length=64)


class DestinationIn(BaseModel):
    host: str = Field(min_length=3, max_length=255)
    capability: str = Field(min_length=3, max_length=32)
    mock_only: bool = True


@router.get("")
def list_executions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": executions.list_for_candidate(db, user)})


@router.post("/authorizations")
def begin_authorization(body: AuthorizationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.begin_authorization(db, user, body.preparation_id, body.resume_id)
    db.commit()
    return ok(executions.public_authorization(db, row, user))


@router.get("/authorizations/{authorization_id}")
def get_authorization(authorization_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.core.errors import AppError
    from backend.app.models.application_execution import ApplicationExecutionAuthorization
    row = db.get(ApplicationExecutionAuthorization, authorization_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Authorization not found.", 404)
    return ok(executions.public_authorization(db, row, user))


@router.post("/authorizations/{authorization_id}/grant")
def grant(authorization_id: uuid.UUID, body: StatementIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.grant_authorization(db, user, authorization_id, body.statement)
    db.commit()
    return ok(executions.public_authorization(db, row, user))


@router.post("/authorizations/{authorization_id}/revoke")
def revoke(authorization_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.revoke_authorization(db, user, authorization_id)
    db.commit()
    return ok(executions.public_authorization(db, row, user))


@router.post("/requests")
def request_execution(body: RequestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.request_execution(db, user, body.authorization_id, body.idempotency_key)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=True))


@router.get("/{request_id}")
def get_execution(request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(executions.get_for_candidate(db, user, request_id))


@router.post("/{request_id}/cancel")
def cancel(request_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.cancel_execution(db, user, request_id)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=True))


@router.post("/{request_id}/mock-run")
def mock_run(request_id: uuid.UUID, body: ScenarioIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.run_mock(db, user, request_id, body.scenario)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=True))


@router.post("/{request_id}/interventions/resolve")
def resolve(request_id: uuid.UUID, body: ResolutionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = executions.resolve_intervention(db, user, request_id, body.resolution)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=True))


class RunIn(BaseModel):
    preparation_id: uuid.UUID


@staff_router.post("/run")
def staff_run(body: RunIn, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    staff, _member = ctx
    row = executions.run_for_candidate(db, staff, body.preparation_id)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=False))


@staff_router.post("/manual-applied")
def staff_manual_applied(body: RunIn, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    staff, _member = ctx
    app_row = executions.mark_applied_manually(db, staff, body.preparation_id)
    db.commit()
    return ok({"application_id": str(app_row.id), "status": app_row.status.value})


@staff_router.get("")
def staff_list(ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    staff, _member = ctx
    return ok({"items": executions.list_for_staff(db, staff)})


@staff_router.get("/{request_id}")
def staff_get(request_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    staff, _member = ctx
    return ok(executions.get_for_staff(db, staff, request_id))


@staff_router.post("/{request_id}/cancel")
def staff_cancel(request_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    staff, _member = ctx
    row = executions.cancel_assigned(db, staff, request_id)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=False))


@admin_router.post("/{request_id}/cancel")
def admin_cancel(request_id: uuid.UUID, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = executions.cancel_assigned(db, user, request_id)
    from backend.app.services.admin_service import _audit

    _audit(db, user, "execution.cancel", None, target_label=str(request_id))
    db.commit()
    return ok(executions.public_request(db, row, include_answers=False))


@staff_router.post("/{request_id}/interventions")
def staff_resolve(request_id: uuid.UUID, body: ResolutionIn, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    staff, _member = ctx
    row = executions.resolve_intervention(db, staff, request_id, body.resolution)
    db.commit()
    return ok(executions.public_request(db, row, include_answers=False))


@admin_router.get("/workers")
def admin_workers(db: Session = Depends(get_db)):
    from backend.app.services import playwright_worker_service
    return ok(playwright_worker_service.infrastructure_status(db))


@admin_router.get("/monitoring")
def admin_monitoring(db: Session = Depends(get_db)):
    return ok(executions.monitoring(db))


@admin_router.get("/destinations")
def admin_destinations(db: Session = Depends(get_db)):
    return ok({"items": executions.list_destinations(db)})


@admin_router.post("/destinations")
def admin_save_destination(body: DestinationIn, db: Session = Depends(get_db)):
    row = executions.save_destination(db, body.host, body.capability, body.mock_only)
    db.commit()
    return ok({"id": str(row.id), "host": row.host, "capability": row.capability, "mock_only": row.mock_only})


class DestinationReviewIn(BaseModel):
    host: str = Field(min_length=3, max_length=255)
    display_name: str = Field(default="", max_length=255)
    method: str = Field(default="local_mock", max_length=32)
    provider_name: str = Field(default="", max_length=255)
    terms_reference: str = Field(default="", max_length=255)
    note: str = Field(default="", max_length=255)


@admin_router.post("/destinations/register")
def admin_register_destination(body: DestinationReviewIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.register_destination(db, user, body.host, body.display_name, body.method, body.provider_name, body.terms_reference)
    db.commit()
    return ok(destinations.public_destination(row))


@admin_router.post("/destinations/{destination_id}/evidence")
def admin_destination_evidence(destination_id: uuid.UUID, body: DestinationReviewIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.record_evidence(db, user, destination_id, body.terms_reference or body.note)
    db.commit()
    return ok(destinations.public_destination(row))


@admin_router.post("/destinations/{destination_id}/approve")
def admin_approve_destination(destination_id: uuid.UUID, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.approve_destination(db, user, destination_id)
    db.commit()
    return ok(destinations.public_destination(row))


@admin_router.post("/destinations/{destination_id}/reject")
def admin_reject_destination(destination_id: uuid.UUID, body: DestinationReviewIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.reject_destination(db, user, destination_id, body.note)
    db.commit()
    return ok(destinations.public_destination(row))


@admin_router.post("/destinations/{destination_id}/suspend")
def admin_suspend_destination(destination_id: uuid.UUID, body: DestinationReviewIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.suspend_destination(db, user, destination_id, body.note)
    db.commit()
    return ok(destinations.public_destination(row))


@admin_router.post("/destinations/{destination_id}/reinstate")
def admin_reinstate_destination(destination_id: uuid.UUID, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.reinstate_destination(db, user, destination_id)
    db.commit()
    return ok(destinations.public_destination(row))


@admin_router.post("/destinations/{destination_id}/expire")
def admin_expire_destination(destination_id: uuid.UUID, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import destination_integration_service as destinations
    row = destinations.expire_destination(db, user, destination_id)
    db.commit()
    return ok(destinations.public_destination(row))
