"""Global employer portal registry — capture is pending-only, approval is human-only."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import EmployerPortal
from backend.app.services.job_discovery import BLOCKED_HOST_SUFFIXES, company_key, host_blocked, normalize_url


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().strip(".")


def detect_ats(url: str) -> tuple[str, str, str]:
    """Return (ats_type, ats_tenant, account_policy_hint)."""
    host = _host(url)
    path = (urlparse(url).path or "").lower()
    if host.endswith("boards.greenhouse.io"):
        tenant = path.lstrip("/").split("/")[0] if "/" in path.lstrip("/") else ""
        return ("greenhouse", tenant[:255], "none")
    if host.endswith("jobs.lever.co"):
        tenant = path.lstrip("/").split("/")[0] if "/" in path.lstrip("/") else ""
        return ("lever", tenant[:255], "none")
    if host.endswith("myworkdayjobs.com"):
        parts = path.lstrip("/").split("/")
        tenant = parts[1] if len(parts) > 1 else ""
        return ("workday", tenant[:255], "required")
    if host.startswith("jobs.") or host.startswith("careers.") or host == "careers.example.com":
        return ("custom", "", "unknown")
    if host.startswith("apply."):
        return ("ashby", "", "none")
    return ("custom", "", "unknown")


def _is_aggregator(host: str) -> bool:
    aggregators = {"indeed.com", "glassdoor.com", "ziprecruiter.com", "monster.com", "shine.com", "foundit.in", "timesjobs.com", "naukri.com"}
    return any(host == a or host.endswith("." + a) for a in aggregators)


def capture_portal(db, *, application_url: str = "", employer_website: str = "", company_name: str = "", discovered_via: str = "ingest") -> EmployerPortal | None:
    """Upsert a global portal as discovered/pending. Never approves or enables."""
    url = normalize_url(application_url or employer_website or "")
    if not url:
        # fall back to employer website raw host check
        raw = (application_url or employer_website or "").strip()
        if not raw or host_blocked(raw) or not _host(raw):
            return None
        url = raw
    host = _host(url)
    if not host or host_blocked(url):
        return None
    if _is_aggregator(host):
        return None
    # rejecting SSRF-ish hosts quietly
    if host in {"127.0.0.1", "localhost"} or host.startswith("192.168.") or host.startswith("10.") or host.startswith("172.16."):
        return None
    ats_type, ats_tenant, policy = detect_ats(url)
    ckey = company_key(company_name) if company_name else ""
    existing = db.scalar(select(EmployerPortal).where(EmployerPortal.host == host, EmployerPortal.ats_type == ats_type, EmployerPortal.ats_tenant == ats_tenant))
    if existing is not None:
        if company_name and not existing.company_name:
            existing.company_name = company_name[:255]
        if ckey and not existing.company_key:
            existing.company_key = ckey
        if policy in ("none", "required") and existing.account_policy == "unknown":
            existing.account_policy = policy
        return existing
    row = EmployerPortal(
        host=host, company_key=ckey, company_name=(company_name or "")[:255],
        ats_type=ats_type, ats_tenant=ats_tenant, career_url=url[:1024],
        account_policy=policy, status="discovered", permission_status="pending_review",
        enabled=False, discovered_via=(discovered_via or "ingest")[:64], first_seen_at=_now(),
    )
    db.add(row)
    db.flush()
    return row


def assert_portal_usable(portal: EmployerPortal | None) -> EmployerPortal:
    if portal is None:
        raise AppError("PORTAL_NOT_APPROVED", "Employer portal is not approved yet.", 409)
    if portal.status in {"rejected", "suspended", "manual_only"}:
        raise AppError("PORTAL_NOT_APPROVED", f"Employer portal is {portal.status}.", 409)
    if portal.permission_status not in {"approved", "operator_recorded"}:
        raise AppError("PORTAL_NOT_APPROVED", "Employer portal is not approved yet.", 409)
    if not portal.enabled:
        raise AppError("PORTAL_NOT_APPROVED", "Employer portal is not enabled yet.", 409)
    if portal.review_due_at is not None and portal.review_due_at <= _now():
        raise AppError("APPROVAL_EXPIRED", "Employer portal approval has expired.", 409)
    return portal


def approve_portal(db, portal_id: uuid.UUID, admin_id: uuid.UUID, *, permission_basis: str, terms_reference: str, review_due_at: datetime, account_policy: str | None = None) -> EmployerPortal:
    row = db.get(EmployerPortal, portal_id)
    if row is None:
        raise AppError("NOT_FOUND", "Portal not found", 404)
    if review_due_at <= _now():
        raise AppError("APPROVAL_EXPIRED", "Review date must be in the future.", 422)
    if not permission_basis.strip() or len(permission_basis.strip()) < 8:
        raise AppError("VALIDATION_ERROR", "Permission basis is required.", 422)
    row.permission_status = "operator_recorded"
    row.status = "approved"
    row.permission_basis = permission_basis.strip()[:500]
    row.terms_reference = (terms_reference or "").strip()[:500]
    row.approved_by_user_id = admin_id
    row.approved_at = _now()
    row.review_due_at = review_due_at
    row.suspension_reason = ""
    row.enabled = True
    if account_policy in {"none", "optional", "required", "sso_only", "unknown"}:
        row.account_policy = account_policy
    return row


def reject_portal(db, portal_id: uuid.UUID, reason: str) -> EmployerPortal:
    row = db.get(EmployerPortal, portal_id)
    if row is None:
        raise AppError("NOT_FOUND", "Portal not found", 404)
    row.status = "rejected"
    row.permission_status = "rejected"
    row.enabled = False
    row.suspension_reason = (reason or "rejected").strip()[:255]
    return row


def mark_manual_only(db, portal_id: uuid.UUID, reason: str = "") -> EmployerPortal:
    row = db.get(EmployerPortal, portal_id)
    if row is None:
        raise AppError("NOT_FOUND", "Portal not found", 404)
    row.status = "manual_only"
    row.enabled = False
    row.account_policy = "sso_only"
    row.suspension_reason = (reason or "manual only")[:255]
    return row


def suspend_portal(db, portal_id: uuid.UUID, reason: str) -> EmployerPortal:
    row = db.get(EmployerPortal, portal_id)
    if row is None:
        raise AppError("NOT_FOUND", "Portal not found", 404)
    row.status = "suspended"
    row.enabled = False
    row.suspension_reason = (reason or "suspended").strip()[:255]
    return row


def list_pending(db, *, limit: int = 100) -> list[dict]:
    rows = db.scalars(select(EmployerPortal).where(EmployerPortal.status.in_(("discovered", "pending_review"))).order_by(EmployerPortal.first_seen_at.asc()).limit(limit)).all()
    return [public_portal(r) for r in rows]


def list_portals(db, *, limit: int = 100) -> list[dict]:
    rows = db.scalars(select(EmployerPortal).order_by(EmployerPortal.created_at.desc()).limit(limit)).all()
    return [public_portal(r) for r in rows]


def public_portal(row: EmployerPortal) -> dict:
    return {
        "id": str(row.id), "host": row.host, "company_key": row.company_key, "company_name": row.company_name,
        "ats_type": row.ats_type, "ats_tenant": row.ats_tenant, "career_url": row.career_url,
        "account_policy": row.account_policy, "status": row.status, "permission_status": row.permission_status,
        "enabled": row.enabled, "approved_by_user_id": str(row.approved_by_user_id) if row.approved_by_user_id else None,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "review_due_at": row.review_due_at.isoformat() if row.review_due_at else None,
        "suspension_reason": row.suspension_reason, "needs_email_verification": row.needs_email_verification,
        "captcha_seen": row.captcha_seen, "known_fields": row.known_fields or [],
        "success_count": row.success_count, "fail_count": row.fail_count,
        "discovered_via": row.discovered_via,
        "first_seen_at": row.first_seen_at.isoformat() if row.first_seen_at else None,
        "last_checked_at": row.last_checked_at.isoformat() if row.last_checked_at else None,
    }
