"""Admin finance ledger MVP."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services import finance_ledger_service

router = APIRouter(prefix="/admin/finance", tags=["admin-finance"])


class LedgerPostIn(BaseModel):
    debit_account: str = Field(min_length=1, max_length=64)
    credit_account: str = Field(min_length=1, max_length=64)
    amount_cents: int = Field(gt=0)
    currency: str = "INR"
    memo: str = ""
    source_type: str = "manual"
    source_id: str = ""
    idempotency_key: str = Field(default="", max_length=120)
    notes: str = ""


@router.get("/ledger")
def list_ledger(
    limit: int = Query(100, ge=1, le=500),
    source_type: str | None = None,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    del user
    return ok({"items": finance_ledger_service.list_entries(db, limit=limit, source_type=source_type)})


@router.get("/ledger/{entry_id}")
def get_ledger_entry(entry_id: uuid.UUID, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    del user
    return ok(finance_ledger_service.get_entry(db, entry_id))


@router.post("/ledger")
def post_ledger(body: LedgerPostIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = finance_ledger_service.post_entry(
        db,
        debit_account=body.debit_account,
        credit_account=body.credit_account,
        amount_cents=body.amount_cents,
        currency=body.currency,
        memo=body.memo,
        source_type=body.source_type,
        source_id=body.source_id,
        idempotency_key=body.idempotency_key,
        actor=user,
        notes=body.notes,
    )
    db.commit()
    return ok(finance_ledger_service.entry_out(row))
