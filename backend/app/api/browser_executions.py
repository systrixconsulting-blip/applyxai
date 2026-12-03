"""Browser execution API. Responses never include credential ciphertext."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import User
from backend.app.services import browser_execution_service as executions

router = APIRouter(prefix="/browser-executions", tags=["browser-executions"])
admin_router = APIRouter(
    prefix="/admin/browser-workers",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


class ConsentIn(BaseModel):
    granted: bool


class ExecutionIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=80)
    candidate_id: uuid.UUID | None = None
    execution_type: str = Field(default="authorized_workflow", max_length=64)


class CredentialIn(BaseModel):
    label: str = Field(min_length=1, max_length=64)
    secret: str = Field(min_length=1, max_length=500)


class ResumeIn(BaseModel):
    confirmation: str = Field(min_length=1, max_length=64)


@router.post("/consent")
def consent(body: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = executions.grant_consent(db, user) if body.granted else executions.revoke_consent(db, user)
    db.commit()
    return ok(result)


@router.post("", status_code=201)
def create_execution(body: ExecutionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    candidate_id = body.candidate_id or user.id
    row = executions.create_execution(
        db, user, candidate_id=candidate_id, idempotency_key=body.idempotency_key,
        execution_type=body.execution_type,
    )
    db.commit()
    return ok(executions.public_execution(row))


@router.get("")
def list_executions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": executions.list_executions(db, user)})


@router.get("/credentials")
def list_credentials(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": executions.list_credentials(db, user)})


@router.post("/credentials", status_code=201)
def store_credential(body: CredentialIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = executions.store_credential(db, user, body.label, body.secret)
    db.commit()
    return ok(result)


@router.post("/credentials/{credential_id}/revoke")
def revoke_credential(credential_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = executions.revoke_credential(db, user, credential_id)
    db.commit()
    return ok(result)


@router.get("/{execution_id}")
def get_execution(execution_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(executions.get_execution(db, user, execution_id))


@router.post("/{execution_id}/cancel")
def cancel(execution_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = executions.cancel_execution(db, user, execution_id)
    db.commit()
    return ok(result)


@router.post("/{execution_id}/resume")
def resume(execution_id: uuid.UUID, body: ResumeIn, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    if body.confirmation != "human_confirmed":
        raise AppError("INTERVENTION_UNCONFIRMED", "A human confirmation is required.", 422)
    result = executions.resume_execution(db, user, execution_id, body.confirmation)
    db.commit()
    return ok(result)


@admin_router.get("/health")
def health(db: Session = Depends(get_db)):
    return ok(executions.metrics(db))
