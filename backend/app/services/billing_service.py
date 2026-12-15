"""
Plans, subscriptions, and payments.

A subscription's status only ever comes from the payment provider: from its API after a
signature-checked checkout, or after a signature-checked webhook. Never from the browser.
Switching plans starts the new subscription at once and cancels the old one immediately
(no refund for unused days); the Billing page says so before payment.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response
from backend.app.core.plans import FREE_PLAN, OBSOLETE_PLAN_CODES, PLAN_LIMIT_KEYS, PLAN_LIMITS
from backend.app.models import BillingEvent, Payment, Plan, Subscription, SubscriptionStatus, User
from backend.app.services import notification_service, usage_service
from backend.app.services.payments.base import PaymentProvider, RemotePayment, RemoteSubscription

logger = logging.getLogger("applyxai.billing")

ENTITLED = (SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING)
ENDED = (SubscriptionStatus.CANCELLED, SubscriptionStatus.EXPIRED)
RECENT_PAYMENTS = 24
PENDING_SHOWN_FOR = timedelta(hours=1)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return _aware(dt).isoformat() if dt else None


# ----------------------------------------------------------------------------- plans
def seed_plans(db: Session) -> int:
    """Upsert the default catalogue into `plans`. Returns rows added or updated. The caller commits.

    Existing rows keep admin edits (price, name, sort_order, is_active, and limit overrides).
    Seed only creates missing plans, repairs kind/interval, and fills missing limit keys.
    """
    from backend.app.models.enums import PlanKind

    changed = 0
    existing = {p.code: p for p in db.scalars(select(Plan)).all()}
    for order, (code, plan) in enumerate(PLAN_LIMITS.items()):
        kind = PlanKind.INSTITUTE if plan.get("kind") == "institute" else PlanKind.PERSONAL
        limits = {k: v for k, v in plan.items() if k in PLAN_LIMIT_KEYS}
        interval = str(plan.get("interval") or "month")
        # free stays available as a legacy entitlement; unlimited is admin-grant only.
        active = True
        row = existing.get(code)
        if row is None:
            db.add(Plan(
                code=code, name=plan["name"], kind=kind, price_cents=plan["price_cents"], currency="INR",
                interval=interval, limits=limits, sort_order=order, is_active=active,
            ))
            changed += 1
            continue
        dirty = False
        # Preserve admin name / price / sort_order / is_active — list+update both call seed.
        if row.kind != kind:
            row.kind = kind
            dirty = True
        if (row.interval or "month") != interval:
            row.interval = interval
            # Force re-sync to Razorpay when billing period changes.
            if row.provider_plan_id:
                row.provider_plan_id = ""
            dirty = True
        current_limits = dict(row.limits or {})
        missing = {k: v for k, v in limits.items() if k not in current_limits}
        # Keep Campus OS structural markers aligned with the catalogue when absent.
        if plan.get("campus_saas"):
            if not current_limits.get("campus_saas"):
                missing["campus_saas"] = True
            if not current_limits.get("campus_tier") and plan.get("campus_tier"):
                missing["campus_tier"] = plan["campus_tier"]
            if not current_limits.get("modules") and plan.get("modules"):
                missing["modules"] = list(plan["modules"])
        if missing:
            current_limits.update(missing)
            row.limits = current_limits
            dirty = True
        if dirty:
            changed += 1
    for code in OBSOLETE_PLAN_CODES:
        row = existing.get(code)
        if row is None:
            continue
        dirty = False
        if row.is_active:
            row.is_active = False
            dirty = True
        if int(row.sort_order or 0) < 1000:
            row.sort_order = 1000
            dirty = True
        if dirty:
            changed += 1
    if changed:
        db.flush()
    return changed


def get_plan(db: Session, code: str) -> Plan:
    seed_plans(db)
    plan = db.scalar(select(Plan).where(Plan.code == code, Plan.is_active.is_(True)))
    if plan is None:
        raise AppError("PLAN_NOT_FOUND", "That plan doesn't exist.", 404)
    return plan


def sync_provider_plans(db: Session, provider: PaymentProvider) -> list[tuple[str, str]]:
    """Create every paid plan at the provider that doesn't have a provider ID yet. The caller commits."""
    seed_plans(db)
    created = []
    for plan in db.scalars(select(Plan).where(Plan.price_cents > 0, Plan.provider_plan_id == "")).all():
        plan.provider_plan_id = provider.create_plan(plan)
        db.flush()
        created.append((plan.code, plan.provider_plan_id))
    return created


def plan_out(plan: Plan) -> dict:
    return {"code": plan.code, "name": plan.name, "price_cents": plan.price_cents,
            "currency": plan.currency, "interval": plan.interval}


def charge_cents(plan: Plan, db: Session | None = None) -> int:
    """What a new subscriber pays: personal plans as listed; campus plans are price × minimum students.

    When platform GST is enabled with tax-exclusive pricing, GST is added on top of the
    plan base (see gst_service.apply_exclusive_gst). Pass `db` when available so the same
    session's GST settings are used; otherwise a short-lived session is opened.
    """
    from backend.app.models.enums import PlanKind
    from backend.app.services import gst_service

    merged = {**(PLAN_LIMITS.get(plan.code) or {}), **(plan.limits or {})}
    # Campus OS SaaS tiers are flat yearly — never multiply by seats.
    if merged.get("campus_saas") or merged.get("campus_tier"):
        base = int(plan.price_cents)
    else:
        seats = int(merged.get("seats") or 1)
        kind = getattr(plan, "kind", None)
        institute = kind == PlanKind.INSTITUTE or getattr(kind, "value", kind) == "institute"
        if not institute:
            institute = PLAN_LIMITS.get(plan.code, {}).get("kind") == "institute"
        base = int(plan.price_cents) * seats if institute and seats > 0 else int(plan.price_cents)

    if db is not None:
        return int(gst_service.apply_exclusive_gst(db, base)["total_cents"])

    from backend.app.core.database import SessionLocal

    session = SessionLocal()
    try:
        return int(gst_service.apply_exclusive_gst(session, base)["total_cents"])
    finally:
        session.close()


# ----------------------------------------------------------------------------- reading
def sub_out(sub: Subscription | None) -> dict | None:
    if sub is None:
        return None
    return {
        "id": str(sub.id), "plan": plan_out(sub.plan), "status": sub.status.value, "provider": sub.provider,
        "current_period_start": _iso(sub.current_period_start), "current_period_end": _iso(sub.current_period_end),
        "cancel_at_period_end": sub.cancel_at_period_end, "created_at": _iso(sub.created_at),
    }


def payment_out(p: Payment) -> dict:
    return {"id": str(p.id), "amount_cents": p.amount_cents, "currency": p.currency, "status": p.status,
            "method": p.method, "description": p.description, "paid_at": _iso(p.paid_at or p.created_at),
            "refunded_cents": p.refunded_cents or 0}


def list_user_payments(db: Session, user_id: uuid.UUID, params: PageParams, *, status: str | None = None) -> dict:
    stmt = select(Payment).where(Payment.user_id == user_id).order_by(Payment.created_at.desc(), Payment.id)
    if status:
        stmt = stmt.where(Payment.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.scalars(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    return page_response([payment_out(p) for p in rows], total, params)


def _entitled(sub: Subscription, now: datetime) -> bool:
    end = _aware(sub.current_period_end)
    return sub.status in ENTITLED and (end is None or end > now)


def current_subscription(db: Session, user_id: uuid.UUID) -> Subscription | None:
    """The paid subscription the user is entitled to right now, if any."""
    now = _now()
    subs = db.scalars(select(Subscription).where(
        Subscription.user_id == user_id, Subscription.institute_id.is_(None), Subscription.status.in_(ENTITLED),
    ).order_by(Subscription.created_at.desc())).all()
    return next((s for s in subs if _entitled(s, now)), None)


def _pending(db: Session, user_id: uuid.UUID) -> Subscription | None:
    """A checkout started in the last hour that the provider hasn't activated yet."""
    return db.scalar(select(Subscription).where(Subscription.user_id == user_id,
                                                Subscription.institute_id.is_(None),
                                                Subscription.status == SubscriptionStatus.PENDING,
                                                Subscription.created_at > _now() - PENDING_SHOWN_FOR)
                     .order_by(Subscription.created_at.desc()).limit(1))


def _managed_campus(db: Session, user: User):
    from backend.app.services import institute_service

    return institute_service.managed_institute_for_user(db, user.id)


def require_personal_billing(db: Session, user: User) -> None:
    campus = _managed_campus(db, user)
    if campus is not None:
        raise AppError(
            "BILLING_MANAGED_BY_INSTITUTE",
            f"Your plan is managed by {campus.name}. Personal billing starts if they release you from campus.",
            409,
        )


def overview(db: Session, user: User, provider: PaymentProvider) -> dict:
    from backend.app.services.platform_settings_service import get_effective_payments

    payments = db.scalars(select(Payment).where(Payment.user_id == user.id)
                          .order_by(Payment.created_at.desc()).limit(RECENT_PAYMENTS)).all()
    eff = get_effective_payments(db)
    campus = _managed_campus(db, user)
    out = {
        "provider": provider.name,
        "subscription": sub_out(current_subscription(db, user.id)),
        "pending": sub_out(_pending(db, user.id)),
        "usage": usage_service.usage_summary(db, user.id),
        "payments": [payment_out(p) for p in payments],
        "managed_by_institute": campus is not None,
        "institute_name": campus.name if campus is not None else None,
    }
    # Real providers when configured; null provider can still checkout locally with PAYMENT_DEV_INSTANT_CHECKOUT.
    out["checkout_available"] = campus is None and (
        eff.configured or (provider.name == "null" and settings.PAYMENT_DEV_INSTANT_CHECKOUT)
    )
    out["dev_instant_checkout"] = bool(provider.name == "null" and settings.PAYMENT_DEV_INSTANT_CHECKOUT)
    if provider.name == "razorpay":
        out["razorpay_mode"] = eff.razorpay_mode
        out["checkout_live"] = eff.razorpay_mode == "live"
    else:
        out["razorpay_mode"] = None
        out["checkout_live"] = False
    return out


# ----------------------------------------------------------------------------- state changes
def _end_others(db: Session, provider: PaymentProvider, keep: Subscription) -> None:
    """A newly active subscription replaces any other paid one at once."""
    scope = [Subscription.institute_id == keep.institute_id] if keep.institute_id else [
        Subscription.user_id == keep.user_id, Subscription.institute_id.is_(None),
    ]
    others = db.scalars(select(Subscription).where(*scope, Subscription.id != keep.id,
                                                   Subscription.status.in_(ENTITLED + (SubscriptionStatus.PAST_DUE,))
                                                   )).all()
    for old in others:
        if old.provider_subscription_id and old.provider == provider.name:
            provider.cancel_subscription(old.provider_subscription_id, at_period_end=False)
        old.status = SubscriptionStatus.CANCELLED
        old.current_period_end = _now()


def apply_remote(db: Session, provider: PaymentProvider, sub: Subscription, remote: RemoteSubscription) -> None:
    """Bring `sub` in line with what the provider reports, with the side effects of each change."""
    before = sub.status
    if before in ENDED and remote.status not in ENDED:
        logger.info("Ignoring %s for ended subscription %s", remote.raw_status, sub.id)
        return
    sub.status = remote.status
    if remote.current_start:
        sub.current_period_start = remote.current_start
    if remote.current_end:
        sub.current_period_end = remote.current_end
    if remote.customer_id:
        sub.provider_customer_id = remote.customer_id[:255]
    if remote.id and (remote.id.startswith("sub_") or remote.id.startswith("cs_")):
        sub.provider_subscription_id = remote.id[:255]
    db.flush()
    if sub.status == before:
        return
    name = sub.plan.name
    if sub.status in ENTITLED:
        _end_others(db, provider, sub)
        if sub.institute_id:
            from backend.app.services import institute_service
            institute_service.ensure_seats_for_subscription(db, sub)
        limit = usage_service.plan_limits(db, sub.user_id)["applications_per_month"]
        notification_service.notify_event(
            db, sub.user_id, "plan_active", link="/billing",
            variables={
                "plan_name": name,
                "message": f"You can now send up to {limit:,} applications a month.",
            },
        )
    elif sub.status == SubscriptionStatus.PAST_DUE and before in ENTITLED:
        notification_service.notify_event(
            db, sub.user_id, "payment_failed", link="/billing",
            variables={
                "plan_name": name,
                "message": (
                    f"We couldn't renew your {name} plan. Check your payment method with your bank "
                    "or card provider; you're on the Free plan until a payment succeeds."
                ),
            },
        )
    elif sub.status in ENDED and before in ENTITLED + (SubscriptionStatus.PAST_DUE,):
        if sub.institute_id:
            from backend.app.models import Institute
            from backend.app.services import campus_entitlements_service
            institute = db.get(Institute, sub.institute_id)
            if institute is not None:
                campus_entitlements_service.apply_due_downgrades(db, institute)
            notification_service.notify_event(
                db, sub.user_id, "plan_ended", link="/institute/billing",
                variables={
                    "plan_name": name,
                    "message": "Campus paid features are locked; all data is kept. Renew under Billing anytime.",
                },
            )
        else:
            notification_service.notify_event(
                db, sub.user_id, "plan_ended", link="/billing",
                variables={"plan_name": name, "message": "You're on the Free plan now. You can subscribe again at any time."},
            )


def record_payment(db: Session, provider: PaymentProvider, user_id: uuid.UUID, sub: Subscription | None,
                   remote: RemotePayment) -> Payment:
    """Insert or update a payment by its provider ID (safe to repeat). The caller commits."""
    for _ in range(2):
        payment = db.scalar(select(Payment).where(Payment.provider_payment_id == remote.id))
        if payment is not None:
            break
        try:
            with db.begin_nested():
                payment = Payment(user_id=user_id, subscription_id=sub.id if sub else None, provider=provider.name,
                                  provider_payment_id=remote.id[:255])
                db.add(payment)
            break
        except IntegrityError:
            continue
    if payment.user_id != user_id:
        raise AppError("PAYMENT_MISMATCH", "That payment belongs to another account.", 409)
    payment.amount_cents, payment.currency = remote.amount_cents, remote.currency
    payment.status, payment.method = remote.status, remote.method
    payment.description = remote.description or (f"{sub.plan.name} plan" if sub else "")
    payment.paid_at = remote.created_at or payment.paid_at
    db.flush()
    if sub is not None and sub.institute_id:
        from backend.app.services import partner_service
        partner_service.maybe_accrue_commission(db, payment, sub)
    try:
        from backend.app.services import gst_service
        gst_service.issue_for_payment(db, payment)
    except Exception:
        logger.exception("GST invoice issue failed for payment %s", payment.id)
    try:
        from backend.app.services import finance_ledger_service
        finance_ledger_service.post_subscription_payment(db, payment)
    except Exception:
        logger.exception("Finance ledger post failed for payment %s", payment.id)
    try:
        from backend.app.services import candidate_referral_service
        candidate_referral_service.mark_converted(db, user_id)
    except Exception:
        logger.exception("Candidate referral conversion failed for user %s", user_id)
    return payment


# ----------------------------------------------------------------------------- user actions
def checkout(db: Session, user: User, provider: PaymentProvider, plan_code: str,
             institute_id: uuid.UUID | None = None) -> dict:
    from backend.app.models.enums import PlanKind
    from backend.app.core.plans import is_public_checkout_plan

    plan = get_plan(db, plan_code)
    if not is_public_checkout_plan(plan.code):
        raise AppError("PLAN_NOT_AVAILABLE", "That plan is not available for self-service checkout.", 400)
    wanted = PlanKind.INSTITUTE if institute_id else PlanKind.PERSONAL
    if getattr(plan, "kind", PlanKind.PERSONAL) != wanted:
        raise AppError("WRONG_PLAN_KIND", "That plan is not available for this workspace.", 400)
    if plan.price_cents <= 0 or plan.code == FREE_PLAN:
        raise AppError("FREE_PLAN", "The Free plan doesn't need a subscription. Cancel your paid plan to go back to it.", 400)
    if institute_id:
        from backend.app.services import institute_service
        current = institute_service.current_subscription(db, institute_id)
    else:
        require_personal_billing(db, user)
        current = current_subscription(db, user.id)
    if current is not None and current.plan_id == plan.id:
        raise AppError("ALREADY_SUBSCRIBED", f"You're already on the {plan.name} plan.", 409)
    if provider.name == "null" and not settings.PAYMENT_DEV_INSTANT_CHECKOUT:
        raise AppError(
            "CHECKOUT_DISABLED",
            "Razorpay checkout is not enabled. An admin must open Settings → Payments, choose Razorpay, "
            "save test or live API keys, then Sync plans to Razorpay.",
            503,
        )
    if provider.name == "razorpay" and not (plan.provider_plan_id or "").strip():
        raise AppError(
            "PLAN_NOT_AVAILABLE",
            f"The {plan.name} plan is not linked to Razorpay yet. An admin must run Sync plans to Razorpay in Settings → Payments.",
            503,
        )
    replaces = sub_out(current)
    # Earlier unfinished checkouts stay pending: if one is paid after all, it still activates.
    remote = provider.create_subscription(plan, user)
    sub = Subscription(user_id=user.id, institute_id=institute_id, plan_id=plan.id, plan=plan,
                       status=SubscriptionStatus.PENDING, provider=provider.name,
                       provider_subscription_id=remote.id[:255],
                       provider_customer_id=remote.customer_id[:255])
    db.add(sub)
    db.flush()
    apply_remote(db, provider, sub, remote)
    return {"subscription": sub_out(sub), "checkout": provider.checkout_options(remote.id, plan, user),
            "replaces": replaces}


def _own_subscription(db: Session, user_id: uuid.UUID, provider_subscription_id: str) -> Subscription:
    sub = db.scalar(select(Subscription).where(Subscription.user_id == user_id,
                                               Subscription.provider_subscription_id == provider_subscription_id))
    if sub is None and provider_subscription_id:
        # Stripe confirm may return sub_... while the pending row still has cs_...
        pending = db.scalars(
            select(Subscription).where(
                Subscription.user_id == user_id,
                Subscription.provider == "stripe",
                Subscription.status == SubscriptionStatus.PENDING,
            ).order_by(Subscription.created_at.desc())
        ).all()
        sub = pending[0] if len(pending) == 1 else None
    if sub is None:
        raise AppError("NOT_FOUND", "Subscription not found", 404)
    return sub


def confirm_checkout(db: Session, user: User, provider: PaymentProvider, *,
                     payment_id: str, subscription_id: str, signature: str,
                     institute_id: uuid.UUID | None = None) -> dict:
    if institute_id is None:
        require_personal_billing(db, user)
    confirmed = provider.verify_checkout(payment_id, subscription_id, signature)
    sub = _own_subscription(db, user.id, confirmed.subscription_id)
    if institute_id is not None and sub.institute_id != institute_id:
        raise AppError("NOT_FOUND", "Subscription not found", 404)
    apply_remote(db, provider, sub, provider.fetch_subscription(confirmed.subscription_id))
    record_payment(db, provider, user.id, sub, provider.fetch_payment(confirmed.payment_id))
    return {"subscription": sub_out(sub)}


def process_expired_campus_saas(db: Session) -> int:
    """Mark overdue campus SaaS subs ended and apply scheduled downgrades (data retained)."""
    from backend.app.core.campus_modules import is_campus_saas_plan
    from backend.app.models import Institute, Plan
    from backend.app.services import campus_entitlements_service

    now = _now()
    count = 0
    rows = db.scalars(
        select(Subscription).where(
            Subscription.institute_id.is_not(None),
            Subscription.status.in_(ENTITLED),
            Subscription.current_period_end.is_not(None),
            Subscription.current_period_end <= now,
        ).limit(200)
    ).all()
    for sub in rows:
        plan = sub.plan or db.get(Plan, sub.plan_id)
        if plan is None or not is_campus_saas_plan(plan.code):
            continue
        before = sub.status
        sub.status = SubscriptionStatus.EXPIRED
        db.flush()
        institute = db.get(Institute, sub.institute_id)
        if institute is not None:
            campus_entitlements_service.apply_due_downgrades(db, institute)
        if before in ENTITLED:
            notification_service.notify_event(
                db, sub.user_id, "plan_ended", link="/institute/billing",
                variables={
                    "plan_name": plan.name,
                    "message": "Campus paid year ended. Data kept; Free features remain until you renew.",
                },
            )
        count += 1
    return count


def cancel(db: Session, user: User, provider: PaymentProvider) -> dict:
    require_personal_billing(db, user)
    sub = current_subscription(db, user.id)
    if sub is None:
        raise AppError("NO_SUBSCRIPTION", "You're on the Free plan; there's nothing to cancel.", 404)
    if sub.provider != provider.name:
        # A complimentary plan from an admin: nothing is charged, and it ends by itself.
        raise AppError("COMPLIMENTARY_PLAN", "This plan was given to you by ApplyXAI and ends by itself. "
                       "You won't be charged.", 409)
    if not sub.cancel_at_period_end:
        remote = provider.cancel_subscription(sub.provider_subscription_id or "", at_period_end=True)
        sub.cancel_at_period_end = True
        apply_remote(db, provider, sub, remote)
        until = sub.current_period_end
        period = _aware(until).strftime("%d %b %Y") if until else "the end of this billing period"
        notification_service.notify_event(
            db,
            user.id,
            "plan_cancelled",
            link="/billing",
            variables={
                "plan_name": sub.plan.name,
                "message": f"It stays active until {period}. You won't be charged again.",
            },
        )
    return {"subscription": sub_out(sub)}


# ----------------------------------------------------------------------------- webhooks
def handle_webhook(db: Session, provider: PaymentProvider, headers: dict[str, str], body: bytes) -> dict:
    """
    Verify, deduplicate, then re-read the subscription from the provider (webhooks can arrive
    out of order, so their payload only says *that* something changed). The caller commits; on
    any error nothing is committed and the provider retries.
    """
    event = provider.parse_webhook(headers, body)
    event_id = event.id[:255]
    seen = select(BillingEvent.id).where(BillingEvent.provider == provider.name, BillingEvent.event_id == event_id)
    if db.scalar(seen) is not None:
        return {"duplicate": True}

    # The event is recorded last, so a failure above leaves it unrecorded for the provider's retry.
    # Two deliveries racing here are harmless: applying is idempotent and the insert is unique.
    record = BillingEvent(provider=provider.name, event_id=event_id, event_type=event.type)
    sub = None
    if event.subscription_id:
        sub = db.scalar(select(Subscription).where(Subscription.provider == provider.name,
                                                   Subscription.provider_subscription_id == event.subscription_id))
    if sub is not None:
        record.user_id, record.subscription_id = sub.user_id, sub.id
        apply_remote(db, provider, sub, provider.fetch_subscription(event.subscription_id))
        if event.payment is not None:
            record_payment(db, provider, sub.user_id, sub, event.payment)
    else:
        logger.info("Webhook %s (%s) matches no subscription; recorded only", event_id, event.type)
    catalogue_matched = False
    if event.order_id:
        from backend.app.services.support_service import fulfill_order
        from backend.app.services import institute_service, order_service
        from backend.app.models.orders import Order
        import uuid as _uuid

        payment_id = event.payment.id if event.payment is not None else ""
        # Catalogue orders v2 (purpose=catalogue_order) — mark paid via order_service.
        try:
            catalogue_id = _uuid.UUID(str(event.order_id))
        except ValueError:
            catalogue_id = None
        if catalogue_id is not None:
            catalogue_order = db.get(Order, catalogue_id)
            if catalogue_order is not None:
                order_service.mark_paid(db, catalogue_order, provider_ref=payment_id or event.order_id)
                record.user_id = catalogue_order.user_id
                catalogue_matched = True
        if not catalogue_matched:
            if not fulfill_order(db, event.order_id):
                institute_service.fulfill_student_order(db, event.order_id, payment_id=payment_id)
    db.add(record)
    db.flush()
    return {"duplicate": False, "matched": sub is not None or catalogue_matched}
