"""Admin operations: refunds, job removal, company edit/merge, entitlements, CSV exports."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.pagination import PageParams, page_params
from backend.app.models import User
from backend.app.services import admin_ops_service as ops
from backend.app.services.payments import PaymentProvider, get_payment_provider

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_platform_host), Depends(require_admin)])


class RefundIn(BaseModel):
    amount_cents: int | None = Field(default=None, ge=1)
    reason: str = Field(min_length=4, max_length=300)
    record_only: bool = False


class ReasonIn(BaseModel):
    reason: str = Field(default="", max_length=300)


class CompanyEditIn(BaseModel):
    company_name: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=512)
    location: str | None = Field(default=None, max_length=255)
    industry: str | None = Field(default=None, max_length=255)
    about: str | None = Field(default=None, max_length=2000)


class CompanyMergeIn(BaseModel):
    source: str = Field(min_length=1, max_length=255)
    target: str = Field(min_length=1, max_length=255)


class EntitlementGrantIn(BaseModel):
    user_id: uuid.UUID
    sku: str = Field(min_length=1, max_length=64)
    ends_at: datetime | None = None
    note: str = Field(default="", max_length=300)


def _csv(name: str, text: str) -> Response:
    return Response(text, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/payments/{payment_id}/refund", summary="Refund part or all of a payment, or record one made at the provider")
def refund_payment(payment_id: uuid.UUID, body: RefundIn, admin: User = Depends(require_admin), db: Session = Depends(get_db),
                   provider: PaymentProvider = Depends(get_payment_provider)):
    result = ops.refund_payment(db, admin, payment_id, amount_cents=body.amount_cents, reason=body.reason,
                                record_only=body.record_only, provider=provider)
    db.commit()
    return ok(result)


@router.post("/jobs/{job_id}/remove", summary="Take a job off every candidate's list")
def remove_job(job_id: uuid.UUID, body: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    result = ops.set_job_listing(db, admin, job_id, removed=True, reason=body.reason)
    db.commit()
    return ok(result)


@router.post("/jobs/{job_id}/restore", summary="Put a removed job back")
def restore_job(job_id: uuid.UUID, body: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    result = ops.set_job_listing(db, admin, job_id, removed=False, reason=body.reason)
    db.commit()
    return ok(result)


@router.get("/export/jobs", summary="Download the jobs catalogue as CSV")
def export_jobs(q: str | None = Query(None, max_length=200), source: str | None = Query(None, max_length=64),
                listing: str = Query("listed"), db: Session = Depends(get_db)):
    return _csv("jobs.csv", ops.export_jobs(db, q=q, source=source or None, listing=listing))


@router.put("/companies/detail", summary="Edit a company's name, website, location, industry and about")
def edit_company(body: CompanyEditIn, name: str = Query(min_length=1, max_length=255), admin: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    result = ops.update_company(db, admin, name, **body.model_dump())
    db.commit()
    return ok(result)


@router.post("/companies/merge", summary="Merge one company spelling into another")
def merge_companies(body: CompanyMergeIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    result = ops.merge_companies(db, admin, body.source, body.target)
    db.commit()
    return ok(result)


@router.get("/export/outreach/leads", summary="Download outreach leads as CSV")
def export_outreach_leads(status: str | None = Query(None, max_length=32), db: Session = Depends(get_db)):
    return _csv("outreach-leads.csv", ops.export_outreach_leads(db, status=status or None))


@router.get("/export/outreach/sends", summary="Download sent outreach messages as CSV")
def export_outreach_sends(db: Session = Depends(get_db)):
    return _csv("outreach-sends.csv", ops.export_outreach_sends(db))


@router.get("/export/companies", summary="Download the companies list as CSV")
def export_companies(q: str | None = Query(None, max_length=200), company_filter: str | None = Query(None, alias="filter", max_length=16),
                     db: Session = Depends(get_db)):
    from backend.app.services import admin_service

    rows, page = [], 1
    while page <= 100:
        data = admin_service.list_companies(db, PageParams(page, 100), q=q, filter=company_filter)
        rows.extend(data["items"])
        if len(rows) >= data["total"] or not data["items"]:
            break
        page += 1
    text = ops.csv_text(
        ["company", "website", "location", "jobs", "applied", "users", "search_filters", "ai_verdict", "last_seen"],
        [[r["company"], r["website"], r["location"], r["jobs"], r["applied"], r["users"], r["search_filters"],
          (r["ai"] or {}).get("verdict", ""), r["last_seen"]] for r in rows],
    )
    return _csv("companies.csv", text)


@router.get("/entitlements", summary="Entitlements granted to users")
def list_entitlements(status: str | None = Query(None, max_length=16), q: str | None = Query(None, max_length=200),
                      params: PageParams = Depends(page_params), db: Session = Depends(get_db)):
    return ok(ops.list_entitlements(db, params, status=status or None, q=q))


@router.post("/entitlements", summary="Grant a product entitlement to a user")
def grant_entitlement(body: EntitlementGrantIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    result = ops.grant_entitlement(db, admin, body.user_id, sku=body.sku, ends_at=body.ends_at, note=body.note)
    db.commit()
    return ok(result)


@router.post("/entitlements/{entitlement_id}/revoke", summary="Revoke an entitlement now")
def revoke_entitlement(entitlement_id: uuid.UUID, body: ReasonIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    result = ops.revoke_entitlement(db, admin, entitlement_id, note=body.reason)
    db.commit()
    return ok(result)
