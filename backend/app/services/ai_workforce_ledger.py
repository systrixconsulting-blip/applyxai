"""Shared execution ledger — prevents duplicate portal registration and application submission across systems."""

from __future__ import annotations

import re
import uuid
from datetime import timedelta
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiSharedExecutionLedger
from backend.app.models.base import utcnow

ACTION_KINDS = frozenset({
    "portal_registration",
    "application_prepare",
    "application_submit",
    "outbound_email",
    "scheduled_run",
})

# completed remains blocking for true duplicates; claimed expires; needs_reconcile blocks retries.
ACTIVE_STATUSES = frozenset({"claimed", "completed", "needs_reconcile"})
DEFAULT_CLAIM_TTL_MINUTES = 30


def normalize_resource_key(action_kind: str, raw: str) -> str:
    """Normalize destinations so STANDARD and WORKFORCE cannot bypass via URL variants."""
    value = (raw or "").strip().lower()
    if not value:
        raise AppError("INVALID_LEDGER_RESOURCE", "resource_key is required.", 400)
    if action_kind == "portal_registration":
        if "://" in value:
            host = urlparse(value).hostname or value
            return host.removeprefix("www.")
        return re.sub(r"[^a-z0-9._-]+", "-", value)[:255]
    if action_kind == "application_submit":
        return value[:255]
    if action_kind == "outbound_email":
        return value[:255]
    return value[:255]


def find_active(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    action_kind: str,
    resource_key: str,
) -> AiSharedExecutionLedger | None:
    key = normalize_resource_key(action_kind, resource_key)
    rows = list(
        db.scalars(
            select(AiSharedExecutionLedger).where(
                AiSharedExecutionLedger.candidate_user_id == candidate_user_id,
                AiSharedExecutionLedger.action_kind == action_kind,
                AiSharedExecutionLedger.resource_key == key,
                AiSharedExecutionLedger.status.in_(sorted(ACTIVE_STATUSES)),
            ).order_by(AiSharedExecutionLedger.created_at.desc())
        ).all()
    )
    now = utcnow()
    for row in rows:
        if row.status == "claimed":
            exp = row.expires_at
            if exp is None and isinstance(row.evidence_json, dict) and row.evidence_json.get("expires_at"):
                try:
                    from datetime import datetime

                    exp = datetime.fromisoformat(str(row.evidence_json["expires_at"]).replace("Z", "+00:00"))
                except Exception:
                    exp = None
            if exp is not None and exp < now:
                row.status = "cancelled"
                detail = dict(row.evidence_json or {})
                detail["cancel_reason"] = "claim_expired"
                row.evidence_json = detail
                db.flush()
                continue
        return row
    return None


def claim(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    action_kind: str,
    resource_key: str,
    idempotency_key: str,
    owner_system: str,
    owner_ref: str = "",
    evidence: dict | None = None,
    ttl_minutes: int = DEFAULT_CLAIM_TTL_MINUTES,
) -> AiSharedExecutionLedger:
    if action_kind not in ACTION_KINDS:
        raise AppError("INVALID_LEDGER_ACTION", f"Unsupported action_kind: {action_kind}", 400)
    if owner_system not in {"STANDARD", "HYBRID", "WORKFORCE"}:
        raise AppError("INVALID_OWNER_SYSTEM", "owner_system must be STANDARD, HYBRID, or WORKFORCE.", 400)

    key = normalize_resource_key(action_kind, resource_key)
    existing = find_active(db, candidate_user_id=candidate_user_id, action_kind=action_kind, resource_key=key)
    if existing is not None:
        if existing.idempotency_key == idempotency_key and existing.owner_system == owner_system:
            return existing
        if existing.status == "needs_reconcile":
            raise AppError(
                "LEDGER_NEEDS_RECONCILE",
                "A prior consequential action needs reconciliation before retry.",
                409,
            )
        raise AppError(
            "DUPLICATE_EXTERNAL_ACTION",
            f"{action_kind} already claimed by {existing.owner_system} for this resource.",
            409,
        )

    expires_at = utcnow() + timedelta(minutes=max(1, int(ttl_minutes or DEFAULT_CLAIM_TTL_MINUTES)))
    payload = dict(evidence or {})
    payload.setdefault("expires_at", expires_at.isoformat())
    row = AiSharedExecutionLedger(
        candidate_user_id=candidate_user_id,
        action_kind=action_kind,
        resource_key=key,
        idempotency_key=idempotency_key,
        owner_system=owner_system,
        status="claimed",
        owner_ref=owner_ref[:255],
        evidence_json=payload,
        fencing_token=1,
        claimed_at=utcnow(),
        expires_at=expires_at,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError as exc:
        raise AppError(
            "DUPLICATE_EXTERNAL_ACTION",
            "Concurrent claim rejected by shared execution ledger.",
            409,
        ) from exc
    return row


def complete(
    db: Session,
    row: AiSharedExecutionLedger,
    *,
    fencing_token: int,
    evidence: dict | None = None,
) -> AiSharedExecutionLedger:
    if row.fencing_token != fencing_token:
        raise AppError("STALE_LEDGER_WRITER", "Stale ledger fencing token rejected.", 409)
    row.status = "completed"
    row.completed_at = utcnow()
    if evidence:
        merged = dict(row.evidence_json or {})
        merged.update(evidence)
        row.evidence_json = merged
    db.flush()
    return row


def mark_needs_reconcile(
    db: Session,
    row: AiSharedExecutionLedger,
    *,
    fencing_token: int,
    reason: str,
) -> AiSharedExecutionLedger:
    if row.fencing_token != fencing_token:
        raise AppError("STALE_LEDGER_WRITER", "Stale ledger fencing token rejected.", 409)
    row.status = "needs_reconcile"
    detail = dict(row.evidence_json or {})
    detail["reconcile_reason"] = reason
    row.evidence_json = detail
    db.flush()
    return row


def cancel(
    db: Session,
    row: AiSharedExecutionLedger,
    *,
    fencing_token: int,
    reason: str = "",
) -> AiSharedExecutionLedger:
    if row.fencing_token != fencing_token:
        raise AppError("STALE_LEDGER_WRITER", "Stale ledger fencing token rejected.", 409)
    if row.status == "completed":
        raise AppError("LEDGER_IMMUTABLE", "Completed ledger entries cannot be cancelled.", 409)
    row.status = "cancelled"
    detail = dict(row.evidence_json or {})
    detail["cancel_reason"] = reason
    row.evidence_json = detail
    db.flush()
    return row
