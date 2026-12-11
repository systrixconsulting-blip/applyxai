"""Finance ledger MVP — idempotent double-entry postings for paid orders, payments, refunds, and manual adjustments."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.billing import Payment
from backend.app.models.finance_ledger import FinanceLedgerEntry
from backend.app.models.orders import Order
from backend.app.models import User

_CAPTURED = frozenset({"captured", "paid", "succeeded", "refunded"})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _entry_number() -> str:
    return f"JE-{_now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def entry_out(row: FinanceLedgerEntry) -> dict:
    return {
        "id": str(row.id),
        "entry_number": row.entry_number,
        "posted_at": row.posted_at.isoformat() if row.posted_at else None,
        "currency": row.currency,
        "debit_account": row.debit_account,
        "credit_account": row.credit_account,
        "amount_cents": row.amount_cents,
        "memo": row.memo,
        "source_type": row.source_type,
        "source_id": row.source_id,
        "notes": row.notes,
    }


def post_entry(
    db: Session,
    *,
    debit_account: str,
    credit_account: str,
    amount_cents: int,
    currency: str = "INR",
    memo: str = "",
    source_type: str = "",
    source_id: str = "",
    idempotency_key: str = "",
    actor: User | None = None,
    notes: str = "",
) -> FinanceLedgerEntry:
    if amount_cents <= 0:
        raise AppError("VALIDATION", "amount_cents must be positive.", 422)
    debit = (debit_account or "").strip()[:64]
    credit = (credit_account or "").strip()[:64]
    if not debit or not credit:
        raise AppError("VALIDATION", "debit_account and credit_account are required.", 422)
    if debit == credit:
        raise AppError("VALIDATION", "debit and credit accounts must differ.", 422)
    key = (idempotency_key or "").strip()[:120]
    if key:
        existing = db.scalar(select(FinanceLedgerEntry).where(FinanceLedgerEntry.idempotency_key == key))
        if existing is not None:
            return existing
    row = FinanceLedgerEntry(
        entry_number=_entry_number(),
        posted_at=_now(),
        currency=(currency or "INR")[:3],
        debit_account=debit,
        credit_account=credit,
        amount_cents=int(amount_cents),
        memo=(memo or "")[:500],
        source_type=(source_type or "")[:32],
        source_id=(source_id or "")[:64],
        idempotency_key=key,
        created_by_user_id=actor.id if actor else None,
        notes=notes or "",
    )
    db.add(row)
    db.flush()
    return row


def post_order_payment(db: Session, order: Order, *, actor: User | None = None) -> FinanceLedgerEntry | None:
    if order.total_cents <= 0:
        return None
    return post_entry(
        db,
        debit_account="cash",
        credit_account="revenue",
        amount_cents=order.total_cents,
        currency=order.currency,
        memo=f"Order {order.order_number}",
        source_type="order",
        source_id=str(order.id),
        idempotency_key=f"order-paid:{order.id}",
        actor=actor,
    )


def post_subscription_payment(db: Session, payment: Payment, *, actor: User | None = None) -> FinanceLedgerEntry | None:
    """Cash debit / revenue credit when a subscription payment is captured (idempotent)."""
    amount = int(payment.amount_cents or 0)
    if amount <= 0:
        return None
    status = (payment.status or "").lower()
    if status not in _CAPTURED:
        return None
    return post_entry(
        db,
        debit_account="cash",
        credit_account="revenue",
        amount_cents=amount,
        currency=payment.currency or "INR",
        memo=payment.description or f"Payment {payment.id}",
        source_type="payment",
        source_id=str(payment.id),
        idempotency_key=f"payment-captured:{payment.id}",
        actor=actor,
    )


def post_payment_refund(
    db: Session,
    payment: Payment,
    amount_cents: int,
    *,
    actor: User | None = None,
) -> FinanceLedgerEntry | None:
    """Reverse of payment capture: revenue debit / cash credit (idempotent per cumulative refunded)."""
    amount = int(amount_cents or 0)
    if amount <= 0:
        return None
    refunded_total = int(payment.refunded_cents or 0)
    return post_entry(
        db,
        debit_account="revenue",
        credit_account="cash",
        amount_cents=amount,
        currency=payment.currency or "INR",
        memo=f"Refund for {payment.description or payment.id}",
        source_type="refund",
        source_id=str(payment.id),
        idempotency_key=f"payment-refund:{payment.id}:{refunded_total}",
        actor=actor,
    )


def list_entries(db: Session, *, limit: int = 100, source_type: str | None = None) -> list[dict]:
    q = select(FinanceLedgerEntry).order_by(FinanceLedgerEntry.posted_at.desc()).limit(limit)
    if source_type:
        q = q.where(FinanceLedgerEntry.source_type == source_type)
    return [entry_out(r) for r in db.scalars(q).all()]


def get_entry(db: Session, entry_id: uuid.UUID) -> dict:
    row = db.get(FinanceLedgerEntry, entry_id)
    if row is None:
        raise AppError("NOT_FOUND", "Ledger entry not found.", 404)
    return entry_out(row)
