"""OD-17 transactional outbox — durable enqueue + process for post-commit domain work."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.crm_ops import DomainOutbox

logger = logging.getLogger("applyxai.domain_outbox")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def enqueue(
    db: Session,
    *,
    topic: str,
    payload: dict,
    idempotency_key: str,
) -> DomainOutbox:
    existing = db.scalar(select(DomainOutbox).where(DomainOutbox.idempotency_key == idempotency_key[:160]))
    if existing is not None:
        return existing
    row = DomainOutbox(
        topic=topic[:64],
        payload=payload or {},
        status="pending",
        idempotency_key=idempotency_key[:160],
        available_at=_now(),
    )
    db.add(row)
    db.flush()
    return row


def process_pending(db: Session, *, limit: int = 20) -> dict:
    """Process pending outbox rows. Safe to call inline after enqueue or from a worker."""
    rows = db.scalars(
        select(DomainOutbox)
        .where(DomainOutbox.status == "pending")
        .order_by(DomainOutbox.created_at.asc())
        .limit(min(max(limit, 1), 100))
    ).all()
    succeeded = 0
    failed = 0
    for row in rows:
        row.status = "processing"
        row.attempts = int(row.attempts or 0) + 1
        db.flush()
        try:
            _dispatch(db, row)
            row.status = "succeeded"
            row.processed_at = _now()
            row.last_error = ""
            succeeded += 1
        except Exception as exc:  # noqa: BLE001
            logger.exception("Outbox %s (%s) failed", row.id, row.topic)
            row.status = "failed" if row.attempts >= 5 else "pending"
            row.last_error = str(exc)[:500]
            row.available_at = _now()
            failed += 1
        db.flush()
    return {"processed": len(rows), "succeeded": succeeded, "failed": failed}


def _dispatch(db: Session, row: DomainOutbox) -> None:
    if row.topic == "order.fulfil":
        from backend.app.models.orders import Order
        from backend.app.services import order_service

        order_id = uuid.UUID(str((row.payload or {}).get("order_id") or ""))
        order = db.get(Order, order_id)
        if order is None:
            raise RuntimeError(f"Order {order_id} missing for outbox fulfilment")
        order_service.fulfil_order(db, order, actor=None)
        return
    raise RuntimeError(f"Unknown outbox topic: {row.topic}")
