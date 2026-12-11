"""Catalogue order checkout v2 — gated by ENABLE_MONETIZATION_CHECKOUT_V2 (default OFF)."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import Product, ProductStatus, User
from backend.app.models.orders import FulfilmentJob, Order, OrderEvent, OrderItem
from backend.app.services import entitlement_service
from backend.app.services.payments import resolve_payment_provider
from backend.app.services.pricing_service import resolve_published_price


def _require_checkout_v2() -> None:
    if not settings.ENABLE_MONETIZATION_CHECKOUT_V2:
        raise AppError("NOT_AVAILABLE", "Order checkout is not enabled.", 404)
    if not settings.ENABLE_MONETIZATION_CATALOGUE:
        raise AppError("NOT_AVAILABLE", "Catalogue is not enabled.", 404)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _order_number() -> str:
    stamp = _now().strftime("%Y%m%d")
    return f"ORD-{stamp}-{secrets.token_hex(3).upper()}"


def _event(db: Session, order: Order, *, to_status: str, reason: str, actor: User | None = None) -> None:
    db.add(
        OrderEvent(
            order_id=order.id,
            from_status=order.status,
            to_status=to_status,
            reason=reason[:255],
            actor_user_id=actor.id if actor else None,
        )
    )
    order.status = to_status


def order_out(order: Order, items: list[OrderItem] | None = None) -> dict:
    return {
        "id": str(order.id),
        "order_number": order.order_number,
        "status": order.status,
        "currency": order.currency,
        "subtotal_cents": order.subtotal_cents,
        "tax_cents": order.tax_cents,
        "total_cents": order.total_cents,
        "provider": order.provider,
        "provider_ref": order.provider_ref,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": [
            {
                "id": str(i.id),
                "sku": i.sku,
                "name": i.name,
                "quantity": i.quantity,
                "unit_cents": i.unit_cents,
                "total_cents": i.total_cents,
                "fulfilment_type": i.fulfilment_type,
                "fulfilment_status": i.fulfilment_status,
            }
            for i in (items or [])
        ],
    }


def list_orders(db: Session, user: User, *, limit: int = 50) -> list[dict]:
    _require_checkout_v2()
    rows = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(limit)
    ).all()
    out = []
    for order in rows:
        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
        out.append(order_out(order, items))
    return out


def get_order(db: Session, user: User, order_id: uuid.UUID) -> dict:
    _require_checkout_v2()
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise AppError("NOT_FOUND", "Order not found.", 404)
    items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
    return order_out(order, items)


def checkout(
    db: Session,
    user: User,
    *,
    product_id: uuid.UUID,
    idempotency_key: str,
    quantity: int = 1,
) -> dict:
    """Create a pending order and start payment (or instant-fulfil in null/dev mode)."""
    _require_checkout_v2()
    key = (idempotency_key or "").strip()[:80]
    if not key:
        raise AppError("VALIDATION", "idempotency_key is required.", 422)
    qty = max(1, min(int(quantity or 1), 20))

    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == key))
    if existing is not None:
        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == existing.id)))
        return {"order": order_out(existing, items), "checkout": existing.detail.get("checkout"), "replayed": True}

    product = db.get(Product, product_id)
    if product is None or product.status != ProductStatus.ACTIVE:
        raise AppError("NOT_FOUND", "Product not available.", 404)
    price = resolve_published_price(db, product_id=product.id)
    if price is None:
        raise AppError("NO_PRICE", "No approved price for checkout.", 409)

    unit = int(price.amount_cents)
    subtotal = unit * qty
    from backend.app.services import gst_service

    gst_totals = gst_service.apply_exclusive_gst(db, subtotal)
    tax = int(gst_totals["tax_cents"])
    total = int(gst_totals["total_cents"])
    provider = resolve_payment_provider(db)

    order = Order(
        user_id=user.id,
        order_number=_order_number(),
        status="draft",
        currency=(price.currency or "INR")[:3],
        subtotal_cents=subtotal,
        tax_cents=tax,
        total_cents=total,
        idempotency_key=key,
        provider=provider.name,
        detail={},
    )
    db.add(order)
    db.flush()
    item = OrderItem(
        order_id=order.id,
        product_id=product.id,
        product_price_id=price.id,
        sku=product.sku,
        name=product.name,
        quantity=qty,
        unit_cents=unit,
        tax_cents=tax,
        total_cents=total,
        fulfilment_type=(product.fulfilment_type or "entitlement_activation")[:32] or "entitlement_activation",
        fulfilment_status="pending",
        snapshot={
            "sku": product.sku,
            "product_id": str(product.id),
            "price_id": str(price.id),
            "amount_cents": unit,
            "currency": price.currency,
        },
    )
    db.add(item)
    db.flush()
    _event(db, order, to_status="pending_payment", reason="Checkout started", actor=user)

    checkout_payload = None
    if provider.name == "null":
        if not settings.PAYMENT_DEV_INSTANT_CHECKOUT:
            raise AppError(
                "CHECKOUT_DISABLED",
                "Order checkout needs a payment provider, or PAYMENT_DEV_INSTANT_CHECKOUT for local fulfilment.",
                503,
            )
        mark_paid(db, order, provider_ref=f"dev_{secrets.token_hex(6)}", actor=user)
        checkout_payload = {"mode": "instant", "message": "Dev instant checkout — no payment provider."}
    else:
        try:
            link = provider.create_payment_link(
                amount_cents=total,
                currency=order.currency,
                description=f"{product.name} × {qty}",
                customer_name=f"{user.first_name} {user.last_name}".strip()[:120] or (user.email or "")[:120],
                customer_email=(user.email or "")[:255],
                order_id=str(order.id),
                purpose="catalogue_order",
            )
            order.provider_ref = (link.id or "")[:128]
            checkout_payload = {"mode": "payment_link", "id": link.id, "url": link.url, "status": link.status}
            if (link.status or "").lower() == "paid" or not link.url:
                # Null-like or already-paid link
                mark_paid(db, order, provider_ref=link.id, actor=user)
        except Exception as exc:
            _event(db, order, to_status="payment_failed", reason=str(exc)[:200], actor=user)
            raise AppError("CHECKOUT_FAILED", "Could not start payment for this order.", 502) from exc

    order.detail = {**(order.detail or {}), "checkout": checkout_payload}
    db.flush()
    items = [item]
    return {"order": order_out(order, items), "checkout": checkout_payload, "replayed": False}


def mark_paid(db: Session, order: Order, *, provider_ref: str = "", actor: User | None = None) -> Order:
    if order.status in {"paid", "fulfilling", "fulfilled"}:
        return order
    if provider_ref:
        order.provider_ref = provider_ref[:128]
    order.paid_at = _now()
    _event(db, order, to_status="paid", reason="Payment confirmed", actor=actor)
    _event(db, order, to_status="fulfilment_pending", reason="Enqueue fulfilment", actor=actor)
    # OD-17: durable outbox first, then process immediately (worker can retry pending rows).
    from backend.app.services import domain_outbox_service

    domain_outbox_service.enqueue(
        db,
        topic="order.fulfil",
        payload={"order_id": str(order.id)},
        idempotency_key=f"order.fulfil:{order.id}",
    )
    domain_outbox_service.process_pending(db, limit=5)
    return order


def fulfil_order(db: Session, order: Order, *, actor: User | None = None) -> Order:
    if order.status in {"fulfilled"}:
        return order
    _event(db, order, to_status="fulfilling", reason="Fulfilment started", actor=actor)
    items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)))
    user = db.get(User, order.user_id)
    if user is None:
        _event(db, order, to_status="fulfilment_failed", reason="User missing", actor=actor)
        return order

    all_ok = True
    for item in items:
        key = f"fulfil:{order.id}:{item.id}"
        job = db.scalar(select(FulfilmentJob).where(FulfilmentJob.idempotency_key == key))
        if job is None:
            job = FulfilmentJob(
                order_id=order.id,
                order_item_id=item.id,
                handler=item.fulfilment_type or "entitlement_activation",
                status="queued",
                idempotency_key=key,
            )
            db.add(job)
            db.flush()
        if job.status == "succeeded":
            item.fulfilment_status = "fulfilled"
            continue
        job.attempts = (job.attempts or 0) + 1
        job.status = "running"
        try:
            if job.handler in {"", "entitlement_activation"}:
                ent = entitlement_service.grant_entitlement(
                    db,
                    user,
                    sku=item.sku,
                    product_id=item.product_id,
                    source_type="order",
                    source_id=str(order.id),
                    limits={"quantity": item.quantity},
                )
                job.result = {"entitlement_id": str(ent.id)}
            elif job.handler in {"live_interview", "live_interview_credit"}:
                # Bridge catalogue SKU → live-interview entitlement bookkeeping (no third-party call).
                ent = entitlement_service.grant_entitlement(
                    db,
                    user,
                    sku=item.sku or "live_interview",
                    product_id=item.product_id,
                    source_type="order",
                    source_id=str(order.id),
                    limits={"quantity": item.quantity, "kind": "live_interview"},
                )
                job.result = {"entitlement_id": str(ent.id), "handler": "live_interview"}
            else:
                # Unknown handlers stay queued for ops — do not fail the order silently.
                job.status = "queued"
                job.error_message = f"Handler {job.handler} requires manual fulfilment."
                item.fulfilment_status = "pending"
                all_ok = False
                db.flush()
                continue
            job.status = "succeeded"
            item.fulfilment_status = "fulfilled"
        except Exception as exc:  # noqa: BLE001
            job.status = "failed"
            job.error_message = str(exc)[:500]
            item.fulfilment_status = "failed"
            all_ok = False
        db.flush()

    if all_ok:
        _event(db, order, to_status="fulfilled", reason="All line items fulfilled", actor=actor)
        try:
            from backend.app.services import finance_ledger_service

            finance_ledger_service.post_order_payment(db, order, actor=actor)
        except Exception:
            pass
    else:
        _event(db, order, to_status="fulfilment_failed", reason="One or more items failed", actor=actor)
    return order
