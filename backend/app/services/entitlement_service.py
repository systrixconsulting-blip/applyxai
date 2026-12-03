"""Server-side entitlements alongside plan-based usage limits."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Entitlement, EntitlementStatus, User


def grant_entitlement(
    db: Session,
    user: User,
    *,
    sku: str,
    product_id: uuid.UUID | None = None,
    source_type: str,
    source_id: str,
    limits: dict | None = None,
    ends_at: datetime | None = None,
) -> Entitlement:
    row = Entitlement(
        user_id=user.id,
        product_id=product_id,
        sku=sku,
        status=EntitlementStatus.ACTIVE,
        source_type=source_type,
        source_id=source_id,
        starts_at=datetime.now(timezone.utc),
        ends_at=ends_at,
        limits=limits or {},
    )
    db.add(row)
    db.flush()
    return row


def revoke_entitlement(db: Session, entitlement_id: uuid.UUID) -> Entitlement | None:
    row = db.get(Entitlement, entitlement_id)
    if row is None:
        return None
    row.status = EntitlementStatus.REVOKED
    return row


def active_entitlements(db: Session, user_id: uuid.UUID) -> list[Entitlement]:
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(Entitlement).where(
            Entitlement.user_id == user_id,
            Entitlement.status == EntitlementStatus.ACTIVE,
        )
    ).all()
    return [r for r in rows if r.ends_at is None or r.ends_at >= now]
