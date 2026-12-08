from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.plans import PLAN_LIMITS, is_public_checkout_plan
from backend.app.models import Plan, PlanKind

router = APIRouter(tags=["plans"])


def _limits(code: str, overrides: dict | None) -> dict:
    defaults = PLAN_LIMITS.get(code, {})
    merged = {**defaults, **(overrides or {})}
    from backend.app.core.plans import (
        APPLICATIONS_UNLIMITED, GST_PERCENT, ADVANCE_PERCENT, LIVE_INTERVIEWS_UNLIMITED,
        MOCK_INTERVIEWS_UNLIMITED, RESUMES_UNLIMITED,
    )
    from backend.app.services.usage_service import resume_limit_of

    resumes = resume_limit_of(merged)
    apps = int(merged.get("applications_per_month") or 0)
    mocks = int(merged.get("mock_interviews_per_month") or 0)
    live = int(merged.get("live_interviews") or LIVE_INTERVIEWS_UNLIMITED)
    return {
        "applications_per_month": apps,
        "applications_unlimited": apps >= APPLICATIONS_UNLIMITED,
        "mock_interviews_per_month": mocks,
        "mock_interviews_unlimited": mocks >= MOCK_INTERVIEWS_UNLIMITED,
        "resumes": resumes,
        "resumes_unlimited": resumes >= RESUMES_UNLIMITED,
        "live_interviews": live,
        "live_interviews_unlimited": live >= LIVE_INTERVIEWS_UNLIMITED,
        "gst_percent": int(merged.get("gst_percent") or GST_PERCENT),
        "advance_percent": int(merged.get("advance_percent") or ADVANCE_PERCENT),
    }


@router.get("/plans", summary="Public plan catalogue (pricing page)")
def list_plans(db: Session = Depends(get_db)):
    rows = db.scalars(select(Plan).where(Plan.is_active.is_(True), Plan.kind == PlanKind.PERSONAL)
                      .order_by(Plan.sort_order, Plan.price_cents)).all()
    if rows:
        plans = [
            {"code": p.code, "name": p.name, "price_cents": p.price_cents, "currency": p.currency,
             "interval": p.interval, "limits": _limits(p.code, p.limits)}
            for p in rows
            if is_public_checkout_plan(p.code)
        ]
    else:
        # Until the plans table is seeded, serve the defaults from the single catalogue.
        plans = [
            {"code": code, "name": p["name"], "price_cents": p["price_cents"], "currency": "INR",
             "interval": "month", "limits": _limits(code, None)}
            for code, p in PLAN_LIMITS.items()
            if p.get("kind", "personal") == "personal" and is_public_checkout_plan(code)
        ]
    return ok({"plans": plans})
