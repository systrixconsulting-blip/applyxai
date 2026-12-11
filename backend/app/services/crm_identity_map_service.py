"""OD-18 staged CRM identity map — propose / confirm / rollback only. No blind merge."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import User
from backend.app.models.crm_ops import CrmEntityLink

# Owner must set a signed policy version before confirm is allowed.
DEFAULT_POLICY_VERSION = "od18-draft-no-blind-merge-v1"
ALLOWED_TYPES = frozenset({"institute_lead", "company_directory", "partner", "institute"})


def link_out(row: CrmEntityLink) -> dict:
    return {
        "id": str(row.id),
        "left_entity_type": row.left_entity_type,
        "left_entity_id": row.left_entity_id,
        "right_entity_type": row.right_entity_type,
        "right_entity_id": row.right_entity_id,
        "status": row.status,
        "policy_version": row.policy_version,
        "notes": row.notes or "",
        "meta": row.meta or {},
        "created_by_user_id": str(row.created_by_user_id) if row.created_by_user_id else None,
        "confirmed_by_user_id": str(row.confirmed_by_user_id) if row.confirmed_by_user_id else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def propose_link(
    db: Session,
    *,
    actor: User,
    left_entity_type: str,
    left_entity_id: str,
    right_entity_type: str,
    right_entity_id: str,
    notes: str = "",
    policy_version: str = DEFAULT_POLICY_VERSION,
    meta: dict | None = None,
) -> CrmEntityLink:
    left_t = (left_entity_type or "").strip().lower()
    right_t = (right_entity_type or "").strip().lower()
    if left_t not in ALLOWED_TYPES or right_t not in ALLOWED_TYPES:
        raise AppError("VALIDATION_ERROR", "Unsupported entity type for CRM map.", 422)
    if left_t == right_t and left_entity_id == right_entity_id:
        raise AppError("VALIDATION_ERROR", "Cannot link an entity to itself.", 422)
    # Explicitly refuse name-based auto proposals from this API — caller must supply IDs.
    if not left_entity_id.strip() or not right_entity_id.strip():
        raise AppError("VALIDATION_ERROR", "Both entity IDs are required.", 422)

    row = CrmEntityLink(
        left_entity_type=left_t,
        left_entity_id=left_entity_id.strip()[:64],
        right_entity_type=right_t,
        right_entity_id=right_entity_id.strip()[:64],
        status="proposed",
        policy_version=(policy_version or DEFAULT_POLICY_VERSION)[:64],
        created_by_user_id=actor.id,
        notes=(notes or "")[:2000],
        meta=dict(meta or {}, no_blind_merge=True),
    )
    db.add(row)
    db.flush()
    return row


def confirm_link(
    db: Session,
    link_id: uuid.UUID,
    *,
    actor: User,
    expected_policy_version: str | None = None,
) -> CrmEntityLink:
    row = db.get(CrmEntityLink, link_id)
    if row is None:
        raise AppError("NOT_FOUND", "CRM link not found.", 404)
    if row.status != "proposed":
        raise AppError("INVALID_STATE", f"Link is {row.status}; only proposed links can be confirmed.", 409)
    # Confirm records the mapping only — it does NOT rewrite lead/company rows.
    if expected_policy_version and expected_policy_version != row.policy_version:
        raise AppError(
            "POLICY_VERSION_MISMATCH",
            "Confirm refused: policy version does not match the staged link.",
            409,
        )
    row.status = "confirmed"
    row.confirmed_by_user_id = actor.id
    db.flush()
    return row


def rollback_link(db: Session, link_id: uuid.UUID, *, actor: User) -> CrmEntityLink:
    row = db.get(CrmEntityLink, link_id)
    if row is None:
        raise AppError("NOT_FOUND", "CRM link not found.", 404)
    if row.status not in {"proposed", "confirmed"}:
        raise AppError("INVALID_STATE", f"Link is {row.status}; cannot roll back.", 409)
    row.status = "rolled_back"
    meta = dict(row.meta or {})
    meta["rolled_back_by"] = str(actor.id)
    row.meta = meta
    db.flush()
    return row


def list_links(db: Session, *, status: str | None = None, limit: int = 100) -> list[dict]:
    stmt = select(CrmEntityLink).order_by(CrmEntityLink.created_at.desc()).limit(min(max(limit, 1), 500))
    if status:
        stmt = stmt.where(CrmEntityLink.status == status)
    return [link_out(r) for r in db.scalars(stmt).all()]
