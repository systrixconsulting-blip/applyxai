"""Super Admin employer portals + company trust + breaker + platform accounts."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import AdminPlatformAccount, ApplicationDestination, ApplicationEmailLog, PortalAccountTask, User
from backend.app.services.admin_service import _audit as audit_action
from backend.app.services import browser_pool_service, company_trust_service, job_discovery, portal_service, telegram_service

router = APIRouter(prefix="/admin/portals", tags=["admin"], dependencies=[Depends(require_platform_host), Depends(require_admin)])


class ApproveIn(BaseModel):
    permission_basis: str = Field(min_length=8, max_length=500)
    terms_reference: str = Field(min_length=4, max_length=500)
    review_due_at: datetime
    account_policy: str | None = None


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class BreakerIn(BaseModel):
    host: str = Field(min_length=3, max_length=255)


@router.get("")
def list_all(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": portal_service.list_portals(db)})


@router.get("/pending")
def pending(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": portal_service.list_pending(db)})


@router.get("/trust")
def trust_list(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": company_trust_service.list_trusts(db)})


@router.post("/trust/{trust_id}/review")
def review(trust_id: uuid.UUID, body: RejectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    verdict = body.reason.strip().lower()
    row = company_trust_service.review_trust(db, trust_id, admin.id, verdict)
    audit_action(db, admin, "portal.trust_review", target_label=row.company_key, verdict=verdict)
    db.commit()
    return ok({"id": str(row.id), "verdict": row.verdict, "company_key": row.company_key})


@router.post("/{portal_id}/approve")
def approve(portal_id: uuid.UUID, body: ApproveIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = portal_service.approve_portal(db, portal_id, admin.id, permission_basis=body.permission_basis, terms_reference=body.terms_reference, review_due_at=body.review_due_at, account_policy=body.account_policy)
    audit_action(db, admin, "portal.approve", target_label=row.host, terms_reference=body.terms_reference, review_due_at=body.review_due_at.isoformat())
    db.commit()
    return ok(portal_service.public_portal(row))


@router.post("/{portal_id}/reject")
def reject(portal_id: uuid.UUID, body: RejectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = portal_service.reject_portal(db, portal_id, body.reason)
    audit_action(db, admin, "portal.reject", target_label=row.host, reason=body.reason)
    db.commit()
    return ok(portal_service.public_portal(row))


@router.post("/{portal_id}/manual")
def manual(portal_id: uuid.UUID, body: RejectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = portal_service.mark_manual_only(db, portal_id, body.reason)
    audit_action(db, admin, "portal.manual_only", target_label=row.host, reason=body.reason)
    db.commit()
    return ok(portal_service.public_portal(row))


@router.post("/{portal_id}/suspend")
def suspend(portal_id: uuid.UUID, body: RejectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = portal_service.suspend_portal(db, portal_id, body.reason)
    audit_action(db, admin, "portal.suspend", target_label=row.host, reason=body.reason)
    db.commit()
    return ok(portal_service.public_portal(row))


@router.post("/breaker/reset")
def breaker_reset(body: BreakerIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    browser_pool_service.reset_breaker(body.host)
    audit_action(db, admin, "portal.breaker_reset", target_label=body.host)
    db.commit()
    return ok({"host": body.host, "reset": True})


@router.get("/breaker")
def breaker_status(host: str = "general", admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin, db
    return ok(browser_pool_service.breaker_status(host))


@router.get("/job-sources/view")
def job_sources_view(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": job_discovery.list_sources(db), "health": job_discovery.health(db)})


@router.get("/telegram")
def telegram_view(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin, db
    return ok(telegram_service.new_bot_session())


@router.get("/platform-accounts")
def platform_accounts(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(AdminPlatformAccount).order_by(AdminPlatformAccount.platform)).all()
    return ok({"items": [{"id": str(r.id), "platform": r.platform, "username": r.username, "is_active": r.is_active, "last_used_at": r.last_used_at.isoformat() if r.last_used_at else None} for r in rows]})


@router.get("/tasks/global")
def global_tasks(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(PortalAccountTask).order_by(PortalAccountTask.created_at.desc()).limit(100)).all()
    return ok({"items": [{"id": str(r.id), "candidate_user_id": str(r.candidate_user_id), "portal_id": str(r.portal_id), "status": r.status, "username": r.username, "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]})


@router.get("/mail-log")
def mail_log(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(ApplicationEmailLog).order_by(ApplicationEmailLog.created_at.desc()).limit(100)).all()
    return ok({"items": [{"id": str(r.id), "candidate_user_id": str(r.candidate_user_id), "to_email": r.to_email, "subject": r.subject, "status": r.status, "message_id": r.message_id, "error_message": r.error_message} for r in rows]})


@router.get("/destinations")
def destinations_view(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(ApplicationDestination).order_by(ApplicationDestination.host).limit(100)).all()
    return ok({"items": [{"id": str(r.id), "host": getattr(r, "host", ""), "status": getattr(r, "status", ""), "enabled": getattr(r, "enabled", False)} for r in rows]})
