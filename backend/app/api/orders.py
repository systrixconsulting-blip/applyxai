"""Candidate catalogue order checkout (Phase 2) — ENABLE_MONETIZATION_CHECKOUT_V2."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services import order_service

router = APIRouter(prefix="/orders", tags=["orders"])


class CheckoutIn(BaseModel):
    product_id: uuid.UUID
    idempotency_key: str = Field(min_length=8, max_length=80)
    quantity: int = Field(default=1, ge=1, le=20)


@router.get("")
def list_my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": order_service.list_orders(db, user)})


@router.get("/{order_id}")
def get_my_order(order_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(order_service.get_order(db, user, order_id))


@router.post("/checkout")
def checkout_order(body: CheckoutIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = order_service.checkout(
        db,
        user,
        product_id=body.product_id,
        idempotency_key=body.idempotency_key,
        quantity=body.quantity,
    )
    db.commit()
    return ok(result)
