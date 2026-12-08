"""Dedicated job-only Gmail custody — app password, transient verification read, placement handover."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from backend.app.core.errors import AppError
from backend.app.models import JobSiteLogin
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret

GMAIL_SITE_KEY = "dedicated_gmail"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def gmail_row(db, candidate_user_id: uuid.UUID) -> JobSiteLogin | None:
    return db.scalar(select(JobSiteLogin).where(JobSiteLogin.user_id == candidate_user_id, JobSiteLogin.site_key == GMAIL_SITE_KEY))


def store_gmail(db, candidate_user_id: uuid.UUID, address: str, app_password: str) -> JobSiteLogin:
    if not app_password or len(app_password) < 8:
        raise AppError("CREDENTIAL_INVALID", "App password must be at least 8 characters.", 422)
    addr = (address or "").strip().lower()
    if "@" not in addr or not addr.endswith("@gmail.com"):
        raise AppError("VALIDATION_ERROR", "Dedicated Gmail address is required.", 422)
    row = gmail_row(db, candidate_user_id)
    ct = encrypt_secret(app_password)
    if row is None:
        row = JobSiteLogin(user_id=candidate_user_id, site_key=GMAIL_SITE_KEY, site_name="Dedicated Gmail", username=addr, password_ciphertext=ct)
        db.add(row)
    else:
        row.username = addr
        row.password_ciphertext = ct
    db.flush()
    return row


def status(db, candidate_user_id: uuid.UUID) -> dict:
    row = gmail_row(db, candidate_user_id)
    return {"configured": bool(row and row.password_ciphertext), "address": row.username if row else "", "site_key": GMAIL_SITE_KEY}


def app_password_for_worker(db, candidate_user_id: uuid.UUID) -> str:
    """Worker-only read. Audited by caller. Never returned over API."""
    row = gmail_row(db, candidate_user_id)
    if row is None or not row.password_ciphertext:
        raise AppError("CREDENTIAL_NOT_FOUND", "Dedicated Gmail is not configured.", 409)
    return decrypt_secret(row.password_ciphertext)


def transient_verification_read(db, candidate_user_id: uuid.UUID, *, fetch_fn) -> str:
    """Read verification code transiently. The code is returned to the caller and never stored.

    fetch_fn(app_password, username) -> code | None. Must be provided by the mail poller.
    The ciphertext and code are never logged.
    """
    password = app_password_for_worker(db, candidate_user_id)
    try:
        code = fetch_fn(password) if password else None
    finally:
        password = ""  # type: ignore
    if not code:
        raise AppError("MAIL_NOT_FOUND", "No verification mail found.", 404)
    return str(code)[:32]


def handover(db, candidate_user_id: uuid.UUID, *, actor_user_id: uuid.UUID) -> dict:
    """Placement handover: reveal once + revoke old credential, customer rotates Google-side."""
    row = gmail_row(db, candidate_user_id)
    if row is None:
        raise AppError("NOT_FOUND", "No dedicated Gmail configured.", 404)
    old_ct = row.password_ciphertext
    # candidate must rotate Google password + issue new app password after reveal
    row.password_ciphertext = encrypt_secret("revoked-handover")
    db.flush()
    # audit is left to caller (AdminAction / BrowserExecutionEvent). Return token of old credential expiry
    return {"handed_over": True, "address": row.username, "revoked_at": _now().isoformat(), "note": "Rotate Google password and issue a new app password."}


def revoke(db, candidate_user_id: uuid.UUID) -> dict:
    row = gmail_row(db, candidate_user_id)
    if row is not None:
        row.password_ciphertext = encrypt_secret("revoked")
        db.flush()
    return {"revoked": True}
