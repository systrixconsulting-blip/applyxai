"""OD-18 shared institute-outreach suppression across email and WhatsApp."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import InstituteLead, User
from backend.app.models.crm_ops import InstituteOutreachSuppression

_PHONE_DIGITS = re.compile(r"\D+")


def normalize_email(value: str) -> str:
    return (value or "").strip().lower()


def normalize_phone(value: str) -> str:
    digits = _PHONE_DIGITS.sub("", value or "")
    if len(digits) >= 10:
        return digits[-10:]
    return digits


def _lead_contacts(lead: InstituteLead) -> tuple[list[str], list[str]]:
    profile = lead.profile.payload if lead.profile and isinstance(lead.profile.payload, dict) else {}
    emails = [normalize_email(str(e)) for e in (profile.get("emails") or []) if normalize_email(str(e))]
    phones = [normalize_phone(str(p)) for p in (profile.get("phones") or []) if normalize_phone(str(p))]
    wa = normalize_phone(lead.whatsapp_phone or "")
    if wa and wa not in phones:
        phones.append(wa)
    return emails, phones


def is_suppressed(db: Session, lead: InstituteLead, channel: str = "all") -> InstituteOutreachSuppression | None:
    """Return an active suppression that blocks this lead for the given channel."""
    emails, phones = _lead_contacts(lead)
    clauses = []
    if lead.id is not None:
        clauses.append(InstituteOutreachSuppression.lead_id == lead.id)
    if emails:
        clauses.append(InstituteOutreachSuppression.email_normalized.in_(emails))
    if phones:
        clauses.append(InstituteOutreachSuppression.phone_normalized.in_(phones))
    if not clauses:
        return None
    rows = db.scalars(
        select(InstituteOutreachSuppression).where(
            InstituteOutreachSuppression.active.is_(True),
            or_(*clauses),
        )
    ).all()
    want = (channel or "all").lower()
    for row in rows:
        ch = (row.channels or "all").lower()
        if ch == "all" or want == "all" or ch == want:
            return row
    return None


def assert_not_suppressed(db: Session, lead: InstituteLead, channel: str = "all") -> None:
    hit = is_suppressed(db, lead, channel)
    if hit is not None:
        raise AppError(
            "OUTREACH_SUPPRESSED",
            "This contact has opted out of outreach (email and WhatsApp are both blocked).",
            409,
        )


def suppress(
    db: Session,
    lead: InstituteLead,
    *,
    actor: User | None,
    channels: str = "all",
    reason: str = "",
    source: str = "admin",
) -> InstituteOutreachSuppression:
    emails, phones = _lead_contacts(lead)
    existing = is_suppressed(db, lead, "all")
    if existing is not None and existing.active:
        existing.channels = "all"
        existing.reason = (reason or existing.reason)[:255]
        existing.source = (source or existing.source)[:64]
        if actor is not None:
            existing.created_by_user_id = actor.id
        db.flush()
        if lead.status != "suppressed":
            lead.status = "suppressed"
        return existing

    row = InstituteOutreachSuppression(
        lead_id=lead.id,
        email_normalized=(emails[0] if emails else "")[:255],
        phone_normalized=(phones[0] if phones else "")[:32],
        channels="all" if channels in {"", "all", "email+whatsapp"} else channels[:32],
        reason=(reason or "Admin suppression")[:255],
        source=(source or "admin")[:64],
        created_by_user_id=actor.id if actor is not None else None,
        active=True,
    )
    db.add(row)
    lead.status = "suppressed"
    db.flush()
    return row


def clear_suppression(db: Session, lead: InstituteLead) -> int:
    rows = db.scalars(
        select(InstituteOutreachSuppression).where(
            InstituteOutreachSuppression.active.is_(True),
            InstituteOutreachSuppression.lead_id == lead.id,
        )
    ).all()
    count = 0
    for row in rows:
        row.active = False
        count += 1
    if lead.status == "suppressed":
        lead.status = "discovered"
    db.flush()
    return count


def suppression_out(row: InstituteOutreachSuppression | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": str(row.id),
        "lead_id": str(row.lead_id) if row.lead_id else None,
        "email_normalized": row.email_normalized,
        "phone_normalized": row.phone_normalized,
        "channels": row.channels,
        "reason": row.reason,
        "source": row.source,
        "active": bool(row.active),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def lead_suppression_snapshot(db: Session, lead: InstituteLead) -> dict:
    hit = is_suppressed(db, lead, "all")
    return {
        "suppressed": hit is not None,
        "suppression": suppression_out(hit),
    }
