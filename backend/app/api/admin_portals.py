"""Super Admin employer portals + company trust + breaker + platform accounts."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import AdminPlatformAccount, ApplicationDestination, ApplicationEmailLog, PortalAccountTask, User
from backend.app.services.admin_service import _audit as audit_action
from backend.app.services import browser_pool_service, company_trust_service, job_discovery, portal_service, telegram_service
from backend.app.services.platform_settings_service import encrypt_secret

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


class PlatformAccountCreateIn(BaseModel):
    platform: str = Field(min_length=1, max_length=32)
    username: str = Field(min_length=1, max_length=255)
    password: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)
    is_active: bool = True


class PlatformAccountUpdateIn(BaseModel):
    platform: str | None = Field(default=None, min_length=1, max_length=32)
    username: str | None = Field(default=None, min_length=1, max_length=255)
    password: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


def _platform_account_out(row: AdminPlatformAccount) -> dict:
    """Public shape — never includes decrypted secrets or ciphertext."""
    return {
        "id": str(row.id),
        "platform": row.platform,
        "username": row.username,
        "is_active": row.is_active,
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "has_password": bool(row.password_ciphertext),
    }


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
    del admin
    from sqlalchemy import select

    from backend.app.models import JobSource

    from backend.app.services import telegram_user_client

    payload = telegram_service.new_bot_session()
    try:
        payload["user_account"] = telegram_user_client.public_status()
    except Exception:
        payload["user_account"] = {"status": "disconnected", "api_configured": False}
    tg_sources = list(
        db.scalars(select(JobSource).where(JobSource.access_method == "telegram_channel").order_by(JobSource.key)).all()
    )
    payload["sources"] = [
        {
            "key": s.key,
            "name": s.name,
            "enabled": s.enabled,
            "crawl_tier": getattr(s, "crawl_tier", None) or "normal",
            "channel": (s.settings or {}).get("channel") or "",
            "authorization_status": s.authorization_status,
            "next_crawl_at": getattr(s, "next_crawl_at", None),
            "discovered_count": s.discovered_count,
        }
        for s in tg_sources
    ]
    return ok(payload)


@router.get("/platform-accounts")
def platform_accounts(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(AdminPlatformAccount).order_by(AdminPlatformAccount.platform)).all()
    return ok({"items": [_platform_account_out(r) for r in rows]})


@router.post("/platform-accounts")
def create_platform_account(body: PlatformAccountCreateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    platform = body.platform.strip().lower()
    existing = db.scalar(select(AdminPlatformAccount).where(AdminPlatformAccount.platform == platform))
    if existing is not None:
        raise AppError("CONFLICT", f"A platform account for {platform} already exists.", 409)
    username = body.username.strip()
    password = (body.password or "").strip()
    _ = body.notes  # accepted for API shape; AdminPlatformAccount has no notes column yet
    row = AdminPlatformAccount(
        platform=platform,
        username=username,
        username_ciphertext=encrypt_secret(username) if username else "",
        password_ciphertext=encrypt_secret(password) if password else "",
        is_active=body.is_active,
    )
    db.add(row)
    audit_action(db, admin, "portal.platform_account_create", target_label=platform, username=username)
    db.commit()
    db.refresh(row)
    return ok(_platform_account_out(row))


@router.patch("/platform-accounts/{account_id}")
def update_platform_account(
    account_id: uuid.UUID,
    body: PlatformAccountUpdateIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = db.get(AdminPlatformAccount, account_id)
    if row is None:
        raise AppError("NOT_FOUND", "Platform account not found.", 404)
    if body.platform is not None:
        platform = body.platform.strip().lower()
        clash = db.scalar(
            select(AdminPlatformAccount).where(
                AdminPlatformAccount.platform == platform,
                AdminPlatformAccount.id != row.id,
            )
        )
        if clash is not None:
            raise AppError("CONFLICT", f"A platform account for {platform} already exists.", 409)
        row.platform = platform
    if body.username is not None:
        username = body.username.strip()
        row.username = username
        row.username_ciphertext = encrypt_secret(username) if username else ""
    if body.password is not None and body.password.strip():
        row.password_ciphertext = encrypt_secret(body.password.strip())
    if body.is_active is not None:
        row.is_active = body.is_active
    _ = body.notes  # accepted for API shape; no notes column yet
    audit_action(db, admin, "portal.platform_account_update", target_label=row.platform)
    db.commit()
    db.refresh(row)
    return ok(_platform_account_out(row))


@router.post("/platform-accounts/{account_id}/deactivate")
def deactivate_platform_account(
    account_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = db.get(AdminPlatformAccount, account_id)
    if row is None:
        raise AppError("NOT_FOUND", "Platform account not found.", 404)
    row.is_active = False
    audit_action(db, admin, "portal.platform_account_deactivate", target_label=row.platform)
    db.commit()
    db.refresh(row)
    return ok(_platform_account_out(row))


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
