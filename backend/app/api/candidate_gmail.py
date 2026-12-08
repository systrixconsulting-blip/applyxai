"""Candidate dedicated Gmail — store app password, request reveal, handover."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import Application, ApplicationEmailLog, PortalAccountTask, User
from backend.app.models.enums import ApplicationStatus
from backend.app.services import gmail_vault_service

router = APIRouter(prefix="/gmail", tags=["candidate"])


class StoreIn(BaseModel):
    address: str = Field(min_length=8, max_length=255)
    app_password: str = Field(min_length=8, max_length=200)


@router.get("")
def my_status(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(gmail_vault_service.status(db, actor.id))


@router.post("")
def my_store(body: StoreIn, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    gmail_vault_service.store_gmail(db, actor.id, body.address, body.app_password)
    db.commit()
    return ok(gmail_vault_service.status(db, actor.id))


@router.post("/handover-complete")
def my_handover(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = gmail_vault_service.revoke(db, actor.id)
    db.commit()
    return ok(result)


@router.get("/portal-tasks")
def my_tasks(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == actor.id).order_by(PortalAccountTask.created_at.desc()).limit(50)).all()
    return ok({"items": [{"id": str(r.id), "portal_id": str(r.portal_id), "status": r.status, "username": r.username, "job_ids": r.job_ids or []} for r in rows]})


@router.get("/mail-log")
def my_mail(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ApplicationEmailLog).where(ApplicationEmailLog.candidate_user_id == actor.id).order_by(ApplicationEmailLog.created_at.desc()).limit(50)).all()
    return ok({"items": [{"id": str(r.id), "to_email": r.to_email, "subject": r.subject, "status": r.status, "error_message": r.error_message} for r in rows]})


@router.get("/skip-reasons")
def my_skip_reasons(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Application).where(Application.user_id == actor.id, Application.status == ApplicationStatus.SKIPPED).order_by(Application.updated_at.desc()).limit(50)).all()
    out = []
    for r in rows:
        reason = r.failure_reason or "Portal pending approval or trust not verified."
        out.append({"id": str(r.id), "job_id": str(r.job_id), "reason": str(reason)})
    return ok({"items": out})
