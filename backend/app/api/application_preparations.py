"""Candidate preparation workflow. Does not submit applications."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import (
    get_current_user, require_admin, require_institute_member, require_platform_host, require_staff_member,
    require_staff_permission,
)
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.pagination import PageParams, page_params
from backend.app.models import Institute, StaffMember, User
from backend.app.services import application_preparation_service as preparations
from backend.app.services import resume_service
from backend.app.services.application_preparation_service import CONSENT

router = APIRouter(prefix="/application-preparations", tags=["application-preparations"])
admin_router = APIRouter(
    prefix="/admin/application-preparations",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


class DraftIn(BaseModel):
    job_id: uuid.UUID
    idempotency_key: str = Field(min_length=8, max_length=80)


class AnswersIn(BaseModel):
    answers: list[dict]


class ConsentIn(BaseModel):
    consent: str = Field(min_length=8, max_length=300)
    expected_version: int = Field(ge=1)


class NoteIn(BaseModel):
    note: str = Field(default="", max_length=500)


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|changes|hold|reject)$")
    note: str = Field(default="", max_length=500)
    internal_note: str = Field(default="", max_length=500)
    expected_version: int = Field(ge=1)


class InstituteDraftIn(DraftIn):
    candidate_id: uuid.UUID


@router.post("")
def create_draft(body: DraftIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.create_draft(db, user, body.job_id, body.idempotency_key)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.get("")
def list_mine(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": preparations.list_for_candidate(db, user), "consent": CONSENT})


@router.get("/{preparation_id}")
def get_one(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(preparations.get_for_candidate(db, user, preparation_id))


@router.post("/{preparation_id}/assess")
def assess(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.assess(db, user, preparation_id)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/prepare")
def prepare(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.prepare(db, user, preparation_id)
    preparations.adopt_brief_approval(db, user, row)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/answers")
def answers(preparation_id: uuid.UUID, body: AnswersIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.save_answers(db, user, preparation_id, body.answers)
    preparations.adopt_brief_approval(db, user, row)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/changes")
def changes(preparation_id: uuid.UUID, body: NoteIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.request_changes(db, user, preparation_id, body.note)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/approve")
def approve(preparation_id: uuid.UUID, body: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.candidate_approve(db, user, preparation_id, body.consent, body.expected_version)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/withdraw")
def withdraw(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.withdraw_approval(db, user, preparation_id)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/agent-review")
def send(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.send_to_agent(db, user, preparation_id)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.post("/{preparation_id}/cancel")
def cancel(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = preparations.cancel(db, user, preparation_id)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


@router.get("/{preparation_id}/events")
def events(preparation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": preparations.events_for(db, user, preparation_id, internal=False)})


staff_router = APIRouter(
    prefix="/staff/application-preparations",
    tags=["staff"],
    dependencies=[Depends(require_platform_host), Depends(require_staff_permission("candidates.assigned.read"))],
)


@staff_router.get("")
def staff_list(
    candidate_id: uuid.UUID | None = Query(None, description="Limit to one assigned candidate"),
    ctx: tuple[User, StaffMember] = Depends(require_staff_member),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok({"items": preparations.list_for_agent(db, user, candidate_id=candidate_id)})


@staff_router.get("/{preparation_id}")
def staff_get(preparation_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    user, _member = ctx
    return ok(preparations.get_for_agent(db, user, preparation_id))


@staff_router.get("/{preparation_id}/documents/{resume_id}")
def staff_document(preparation_id: uuid.UUID, resume_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    user, _member = ctx
    resume = preparations.document_for_agent(db, user, preparation_id, resume_id)
    path = resume_service.absolute_path(resume)
    if not path.is_file():
        from backend.app.core.errors import AppError
        raise AppError("NOT_FOUND", "Resume file is missing", 404)
    return FileResponse(path, media_type="application/pdf", filename=resume.filename, headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


@staff_router.get("/{preparation_id}/events")
def staff_events(preparation_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    user, _member = ctx
    return ok({"items": preparations.events_for(db, user, preparation_id, internal=True)})


@staff_router.post("/{preparation_id}/decision")
def staff_decision(preparation_id: uuid.UUID, body: DecisionIn, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    user, _member = ctx
    row = preparations.agent_review(
        db, user, preparation_id, decision=body.decision, note=body.note,
        internal_note=body.internal_note, expected_version=body.expected_version,
    )
    db.commit()
    return ok(preparations.public_row(row, include_internal=True))


@staff_router.post("/{preparation_id}/ask-candidate")
def staff_ask_candidate(preparation_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    user, _member = ctx
    message = preparations.ask_candidate(db, user, preparation_id)
    db.commit()
    return ok({"message": message})


@staff_router.post("/{preparation_id}/capture-jd")
def staff_capture_jd(preparation_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    user, _member = ctx
    row = preparations.capture_job_description(db, user, preparation_id)
    db.commit()
    return ok(preparations.get_for_agent(db, user, row.id))


@staff_router.post("/{preparation_id}/use-brief")
def staff_use_brief(preparation_id: uuid.UUID, ctx: tuple[User, StaffMember] = Depends(require_staff_member), db: Session = Depends(get_db)):
    from backend.app.services import job_brief_service

    user, _member = ctx
    row = job_brief_service.apply_brief_to_package(db, user, preparation_id)
    db.commit()
    return ok(preparations.public_row(row, include_internal=True))


@admin_router.get("")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok(preparations.admin_overview(db))


@admin_router.get("/recent")
def recent(admin: User = Depends(require_admin), params: PageParams = Depends(page_params), db: Session = Depends(get_db)):
    del admin
    return ok(preparations.admin_list_recent(db, params))


def institute_create(body: InstituteDraftIn, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, _member = ctx
    row = preparations.create_for_assigned_student(db, user, institute, body.candidate_id, body.job_id, body.idempotency_key)
    db.commit()
    return ok(preparations.public_row(row, include_internal=False))


def institute_list(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok({"items": preparations.list_for_institute(db, institute)})
