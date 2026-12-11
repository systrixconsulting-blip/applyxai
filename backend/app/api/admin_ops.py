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
    about: str | None = Field(default=None, max_length=5000)
    logo_url: str | None = Field(default=None, max_length=1024)
    intelligence: dict | None = None


class CompanyMergeIn(BaseModel):
    source: str = Field(min_length=1, max_length=255)
    target: str = Field(min_length=1, max_length=255)


class CompanyDeleteIn(BaseModel):
    confirm_name: str = Field(min_length=1, max_length=255)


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


@router.put("/companies/detail", summary="Edit complete company profile and web intelligence")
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


@router.post("/companies/delete", summary="Delete company profile, job source, and all sourced jobs")
def delete_company(
    body: CompanyDeleteIn,
    name: str = Query(min_length=1, max_length=255),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    result = ops.delete_company(db, admin, name, confirm_name=body.confirm_name)
    db.commit()
    return ok(result)


@router.get("/export/outreach/leads", summary="Download outreach leads as CSV")
def export_outreach_leads(status: str | None = Query(None, max_length=32), db: Session = Depends(get_db)):
    return _csv("outreach-leads.csv", ops.export_outreach_leads(db, status=status or None))


@router.get("/export/outreach/sends", summary="Download sent outreach messages as CSV")
def export_outreach_sends(db: Session = Depends(get_db)):
    return _csv("outreach-sends.csv", ops.export_outreach_sends(db))


@router.get("/export/companies", summary="Download the companies list as CSV")
def export_companies(
    q: str | None = Query(None, max_length=200),
    company_filter: str | None = Query(None, alias="filter", max_length=16),
    status: str | None = Query(None, max_length=16, description="pending | approved"),
    db: Session = Depends(get_db),
):
    from backend.app.services import admin_service

    rows, page = [], 1
    while page <= 100:
        data = admin_service.list_companies(db, PageParams(page, 100), q=q, filter=company_filter, status=status)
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


class WorkforceSuspendIn(BaseModel):
    suspended: bool = True
    reason: str = Field(min_length=3, max_length=2000)


@router.get("/workforce/control", summary="Global AI workforce control plane")
def workforce_control(db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services.ai_workforce_registry import workforce_flag_snapshot

    row = mode_svc.get_control_plane(db)
    return ok(
        {
            "emergency_suspended": bool(row.emergency_suspended),
            "suspend_reason": row.suspend_reason,
            "suspended_at": row.suspended_at.isoformat() if row.suspended_at else None,
            "flags": workforce_flag_snapshot(),
            "provider": provider.provider_runtime_snapshot(db),
            "usage": provider.month_usage_summary(db),
        }
    )


@router.post("/workforce/emergency-suspend", summary="Emergency suspend or resume the AI workforce globally")
def workforce_emergency_suspend(body: WorkforceSuspendIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_mode as mode_svc

    row = mode_svc.set_emergency_suspension(
        db, suspended=body.suspended, reason=body.reason, actor_user_id=admin.id,
    )
    db.commit()
    return ok(
        {
            "emergency_suspended": bool(row.emergency_suspended),
            "suspend_reason": row.suspend_reason,
            "suspended_at": row.suspended_at.isoformat() if row.suspended_at else None,
        }
    )


@router.get("/workforce/registry", summary="Eleven-worker registry for administrators")
def workforce_registry(db: Session = Depends(get_db)):
    from backend.app.core import config as config_module
    from backend.app.services import ai_workforce_registry as registry

    if not config_module.settings.ENABLE_AI_WORKFORCE:
        return ok({"items": [], "count": 0, "flags": registry.workforce_flag_snapshot(), "enabled": False})
    items = registry.list_workers(db)
    return ok({"items": items, "count": len(items), "flags": registry.workforce_flag_snapshot(), "enabled": True})


@router.get("/workforce/monitor", summary="Workforce task and mode distribution monitor")
def workforce_monitor(db: Session = Depends(get_db)):
    from sqlalchemy import func, select

    from backend.app.models.ai_workforce import (
        AiCandidateServiceConfig,
        AiSharedExecutionLedger,
        AiTask,
        AiWorkflow,
    )
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services.ai_workforce_registry import workforce_flag_snapshot

    modes = dict(
        db.execute(
            select(AiCandidateServiceConfig.operating_mode, func.count())
            .group_by(AiCandidateServiceConfig.operating_mode)
        ).all()
    )
    task_statuses = dict(db.execute(select(AiTask.status, func.count()).group_by(AiTask.status)).all())
    workflows = int(db.scalar(select(func.count()).select_from(AiWorkflow)) or 0)
    ledger_open = int(
        db.scalar(
            select(func.count()).select_from(AiSharedExecutionLedger).where(
                AiSharedExecutionLedger.status.in_(["claimed", "needs_reconcile"])
            )
        )
        or 0
    )
    control = mode_svc.get_control_plane(db)
    recent_failed = db.scalars(
        select(AiTask).where(AiTask.status == "FAILED").order_by(AiTask.updated_at.desc()).limit(20)
    ).all()
    return ok(
        {
            "mode_distribution": modes,
            "task_statuses": task_statuses,
            "workflow_count": workflows,
            "open_ledger_claims": ledger_open,
            "emergency_suspended": bool(control.emergency_suspended),
            "flags": workforce_flag_snapshot(),
            "provider": provider.provider_runtime_snapshot(db),
            "usage": provider.month_usage_summary(db),
            "failed_tasks": [
                {
                    "id": str(t.id),
                    "task_type": t.task_type,
                    "error_code": t.error_code,
                    "candidate_user_id": str(t.candidate_user_id),
                }
                for t in recent_failed
            ],
        }
    )


@router.get("/workforce/portals", summary="Portal capability matrix")
def workforce_portals():
    from backend.app.services import ai_workforce_account as account

    return ok(account.portal_capability_matrix())


@router.get("/workforce/usage", summary="Workforce AI usage and budget summary")
def workforce_usage(db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_provider as provider

    return ok(
        {
            "provider": provider.provider_runtime_snapshot(db),
            "usage": provider.month_usage_summary(db),
        }
    )


class WorkforceProviderTestIn(BaseModel):
    authorize_billable: bool = False


@router.post("/workforce/provider-test", summary="Controlled workforce provider connection test")
def workforce_provider_test(body: WorkforceProviderTestIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Non-billable by default (MOCK/TEST). Billable LIVE requires live flag + budget + explicit authorize_billable."""
    from backend.app.core import config as config_module
    from backend.app.core.errors import AppError
    from backend.app.services import ai_workforce_provider as provider

    if not config_module.settings.ENABLE_AI_WORKFORCE:
        raise AppError("WORKFORCE_DISABLED", "Enable ENABLE_AI_WORKFORCE before provider tests.", 409)

    snap = provider.provider_runtime_snapshot(db)
    mode = provider.resolve_mode()

    if body.authorize_billable:
        if mode != provider.ProviderMode.LIVE:
            raise AppError(
                "BILLABLE_TEST_BLOCKED",
                "Billable provider test requires LIVE mode (live flag + global budget > 0 + workforce AI).",
                409,
            )
        resp = provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[
                    {"role": "system", "content": "Reply with a short JSON object confirming connectivity."},
                    {"role": "user", "content": "Admin workforce connectivity check. Reply with verified_only true."},
                ],
                response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
                estimated_cost_usd=0.02,
            ),
        )
        db.commit()
        return ok(
            {
                "billable": True,
                "mode": resp.mode.value,
                "provider": resp.provider,
                "model": resp.model,
                "cost_usd": resp.cost_usd,
                "prompt_tokens": resp.prompt_tokens,
                "completion_tokens": resp.completion_tokens,
                "snapshot": snap,
            }
        )

    # Non-billable ping: force fixture path semantics without spending.
    if mode == provider.ProviderMode.LIVE:
        # Do not spend unless authorize_billable — report readiness only.
        return ok(
            {
                "billable": False,
                "mode": "LIVE_READY_NOT_EXECUTED",
                "message": "LIVE is resolved but billable test was not authorized. Pass authorize_billable=true to spend budget.",
                "snapshot": snap,
            }
        )

    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": "Admin non-billable workforce provider ping."}],
            response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
            estimated_cost_usd=0.0,
        ),
    )
    db.commit()
    return ok(
        {
            "billable": False,
            "mode": resp.mode.value,
            "provider": resp.provider,
            "model": resp.model,
            "cost_usd": resp.cost_usd,
            "snapshot": snap,
        }
    )
