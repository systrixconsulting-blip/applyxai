"""Resolve Campus OS SaaS tier, modules, and caps for an institute."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.campus_modules import (
    CAMPUS_SAAS_CODES,
    MODULES_BY_TIER,
    TIER_FREE,
    TIER_RANK,
    caps_for_tier,
    is_campus_saas_plan,
    modules_dict,
    tier_from_plan_code,
)
from backend.app.core.database import get_db
from backend.app.core.errors import AppError
from backend.app.core.plans import PLAN_LIMITS
from backend.app.models import Institute, Plan, Subscription, SubscriptionStatus
from backend.app.services import billing_service


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _entitled_saas_subscription(db: Session, institute_id: uuid.UUID) -> Subscription | None:
    """Active campus SaaS subscription, if any. Student-package subs are ignored."""
    rows = db.scalars(
        select(Subscription)
        .where(
            Subscription.institute_id == institute_id,
            Subscription.status.in_(billing_service.ENTITLED),
        )
        .order_by(Subscription.created_at.desc())
    ).all()
    now = _now()
    for sub in rows:
        plan = sub.plan or db.get(Plan, sub.plan_id)
        if plan is None or not is_campus_saas_plan(plan.code):
            continue
        end = _aware(sub.current_period_end)
        if end is not None and end <= now:
            continue
        return sub
    return None


def apply_due_downgrades(db: Session, institute: Institute) -> Subscription | None:
    """If a SaaS sub ended with pending_plan_code, activate the lower tier (data kept)."""
    pending_rows = db.scalars(
        select(Subscription)
        .where(
            Subscription.institute_id == institute.id,
            Subscription.status.in_(billing_service.ENDED),
        )
        .order_by(Subscription.current_period_end.desc().nullslast(), Subscription.created_at.desc())
    ).all()
    for old in pending_rows:
        code = (getattr(old, "pending_plan_code", None) or "").strip()
        if not code or code not in CAMPUS_SAAS_CODES:
            continue
        if _entitled_saas_subscription(db, institute.id) is not None:
            return None
        if code == "campus_free":
            old.pending_plan_code = ""
            db.flush()
            return None
        from backend.app.services import institute_service
        # Years, not months — grant_plan uses months; pass 12 for yearly.
        sub = institute_service.grant_plan(db, institute, code, months=12)
        old.pending_plan_code = ""
        db.flush()
        return sub
    return None


def tier_for(db: Session, institute: Institute | None) -> str:
    if institute is None:
        return TIER_FREE
    apply_due_downgrades(db, institute)
    sub = _entitled_saas_subscription(db, institute.id)
    if sub is None:
        return TIER_FREE
    plan = sub.plan or db.get(Plan, sub.plan_id)
    if plan is None:
        return TIER_FREE
    limits = {**(PLAN_LIMITS.get(plan.code) or {}), **(plan.limits or {})}
    tier = str(limits.get("campus_tier") or tier_from_plan_code(plan.code) or TIER_FREE)
    return tier if tier in MODULES_BY_TIER else TIER_FREE


def modules_for(db: Session, institute: Institute | None) -> set[str]:
    return set(MODULES_BY_TIER[tier_for(db, institute)])


def caps_for(db: Session, institute: Institute | None) -> dict:
    tier = tier_for(db, institute)
    sub = _entitled_saas_subscription(db, institute.id) if institute else None
    base = caps_for_tier(tier)
    if sub is not None:
        plan = sub.plan or db.get(Plan, sub.plan_id)
        if plan is not None:
            limits = {**(PLAN_LIMITS.get(plan.code) or {}), **(plan.limits or {})}
            for key in base:
                if key in limits and limits[key] is not None:
                    try:
                        base[key] = int(limits[key])
                    except (TypeError, ValueError):
                        pass
    return base


def has_module(db: Session, institute: Institute | None, module: str) -> bool:
    return module in modules_for(db, institute)


def assert_module(db: Session, institute: Institute, module: str) -> None:
    if not has_module(db, institute, module):
        raise AppError(
            "MODULE_REQUIRED",
            f"This feature requires a Campus plan that includes '{module}'. Upgrade under Billing.",
            403,
        )


def assert_cap(db: Session, institute: Institute, cap_key: str, current_count: int) -> None:
    caps = caps_for(db, institute)
    limit = int(caps.get(cap_key) or 0)
    if limit <= 0 and current_count >= 0 and cap_key.endswith("_max"):
        # Zero max means feature not included (except locations_max=1 on free).
        if limit == 0 and current_count >= 0 and cap_key not in ("locations_max",):
            raise AppError(
                "PLAN_LIMIT",
                "Your Campus plan does not include this feature. Upgrade under Billing.",
                403,
            )
    if limit > 0 and current_count >= limit:
        raise AppError(
            "PLAN_LIMIT",
            f"Campus plan limit reached for {cap_key.replace('_max', '').replace('_', ' ')} ({limit}). Upgrade under Billing.",
            403,
        )


def entitlements_payload(db: Session, institute: Institute | None) -> dict:
    tier = tier_for(db, institute)
    modules = modules_for(db, institute)
    sub = _entitled_saas_subscription(db, institute.id) if institute else None
    pending = ""
    period_end = None
    plan_code = "campus_free"
    cancel_at_period_end = False
    if sub is not None:
        plan = sub.plan or db.get(Plan, sub.plan_id)
        plan_code = plan.code if plan else "campus_free"
        pending = (getattr(sub, "pending_plan_code", None) or "") or ""
        period_end = billing_service._iso(sub.current_period_end)
        cancel_at_period_end = bool(sub.cancel_at_period_end)
    return {
        "institute_tier": tier,
        "institute_tier_rank": TIER_RANK.get(tier, 0),
        "institute_plan_code": plan_code,
        "institute_modules": modules_dict(modules),
        "institute_caps": caps_for(db, institute),
        "saas_period_end": period_end,
        "saas_cancel_at_period_end": cancel_at_period_end,
        "saas_pending_plan_code": pending or None,
    }


def schedule_downgrade(db: Session, institute: Institute, target_code: str) -> Subscription:
    """Schedule switch to a lower (or free) SaaS tier at current period end."""
    if target_code not in CAMPUS_SAAS_CODES:
        raise AppError("INVALID_PLAN", "Choose a Campus Free, Learning, Growth, or Commerce plan.", 422)
    current = _entitled_saas_subscription(db, institute.id)
    if current is None:
        if target_code == "campus_free":
            raise AppError("ALREADY_FREE", "This campus is already on Free.", 409)
        raise AppError("NO_SAAS_SUBSCRIPTION", "No active Campus plan to downgrade.", 404)
    plan = current.plan or db.get(Plan, current.plan_id)
    current_tier = tier_from_plan_code(plan.code if plan else "")
    target_tier = tier_from_plan_code(target_code)
    if TIER_RANK[target_tier] >= TIER_RANK[current_tier]:
        raise AppError("NOT_A_DOWNGRADE", "Pick a lower Campus tier to schedule a downgrade.", 422)
    current.pending_plan_code = target_code
    current.cancel_at_period_end = True
    db.flush()
    return current


def clear_scheduled_downgrade(db: Session, institute: Institute) -> Subscription | None:
    current = _entitled_saas_subscription(db, institute.id)
    if current is None:
        return None
    current.pending_plan_code = ""
    current.cancel_at_period_end = False
    db.flush()
    return current


def require_module(module: str):
    """FastAPI dependency factory: require institute member + module entitlement."""
    from backend.app.api.deps import require_institute_member

    def _dep(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
        _user, institute, _member = ctx
        assert_module(db, institute, module)
        return ctx

    return _dep
