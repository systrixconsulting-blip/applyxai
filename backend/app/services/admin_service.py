"""
Admin-only reads across all users, and the few changes an admin can make. Every change is
recorded in `admin_actions`. Admins never see resume files, application answers, or anything
the payment provider holds (cards, UPI IDs).
"""

import logging
import threading
import uuid
from datetime import datetime, time, timedelta, timezone
from time import monotonic

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, paginate, page_response
from backend.app.core.plans import FREE_PLAN, PLAN_LIMITS
from backend.app.core.security import hash_password
from backend.app.models import (
    AdminAction, AgentDevice, Application, ApplicationPreferences, ApplicationStatus, AuthToken, AutomationJob,
    AutomationLog, AutomationStatus, CompanyAiReview, CompanyDirectoryProfile, Job, TokenPurpose,
    LiveInterviewOrder, LiveInterviewSession, LiveInterviewToken, MockInterviewFeedbackJob, MockInterviewSession,
    Payment, Plan, Resume, SearchConfig, StaffMember, Subscription, SubscriptionStatus, User, UserProfile, UsageCounter,
)
from backend.app.models.enums import ACTIVE_AUTOMATION_STATUSES, MockInterviewSessionStatus, PlanKind
from backend.app.services.mock_interview_feedback_jobs import JOB_FAILED
from backend.app.services import (
    agent_service, auth_service, automation_service, billing_service, dashboard_service, email_service,
    live_interview_service, notification_service, usage_service,
)
from backend.app.services.payments.base import PaymentProvider

logger = logging.getLogger("applyxai.admin")

ADMIN_PROVIDER = "admin"
MAX_GRANT_MONTHS = 24
MIN_PAID_PRICE = 100          # Razorpay's minimum charge is 1.00 in the currency's main unit
_LAST_COMPANY_AI_AUTO = 0.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


def _like(term: str) -> str:
    return "%" + term.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _audit(db: Session, admin: User, action: str, target: User | None = None, target_label: str = "",
           institute_id: uuid.UUID | None = None, **details) -> None:
    db.add(AdminAction(admin_id=admin.id, admin_email=admin.email, action=action,
                       target_user_id=target.id if target else None,
                       target=(target.email if target else target_label)[:320],
                       institute_id=institute_id, details=details))
    db.flush()


def _entitled_filter(now: datetime):
    return (Subscription.status.in_(billing_service.ENTITLED),
            or_(Subscription.current_period_end.is_(None), Subscription.current_period_end > now))


def _get_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND", "User not found", 404)
    return user


# ----------------------------------------------------------------------------- analytics
def analytics(db: Session, now: datetime | None = None) -> dict:
    now = now or _now()
    count = lambda *where: db.scalar(select(func.count()).select_from(User).where(*where))  # noqa: E731
    users = {
        "total": count(), "active": count(User.is_active.is_(True)), "verified": count(User.is_verified.is_(True)),
        "admins": count(User.is_admin.is_(True)),
        "new_7d": count(User.created_at >= now - timedelta(days=7)),
        "new_30d": count(User.created_at >= now - timedelta(days=30)),
        "active_30d": count(User.last_login_at >= now - timedelta(days=30)),
    }

    entitled = _entitled_filter(now)
    subs_with_plan = lambda *cols: select(*cols).select_from(Subscription).join(Plan, Plan.id == Subscription.plan_id)  # noqa: E731
    by_plan = db.execute(subs_with_plan(Plan.code, Plan.name, func.count(Subscription.id)).where(*entitled)
                         .group_by(Plan.code, Plan.name).order_by(Plan.code)).all()
    mrr: dict[str, int] = {}
    for currency, total in db.execute(subs_with_plan(Plan.currency, func.sum(Plan.price_cents))
                                      .where(*entitled, Subscription.provider != ADMIN_PROVIDER,
                                             Subscription.cancel_at_period_end.is_(False))
                                      .group_by(Plan.currency)):
        mrr[currency] = int(total or 0)
    revenue: dict[str, int] = {}
    for currency, total in db.execute(select(Payment.currency, func.sum(Payment.amount_cents - Payment.refunded_cents))
                                      .where(Payment.status == "captured",
                                             Payment.created_at >= now - timedelta(days=30))
                                      .group_by(Payment.currency)):
        revenue[currency] = int(total or 0)
    past_due = db.scalar(select(func.count()).select_from(Subscription)
                         .where(Subscription.status == SubscriptionStatus.PAST_DUE))

    period_start, _ = usage_service.period_bounds(usage_service.current_period(now))
    by_status = {s.value: 0 for s in ApplicationStatus}
    for status, n in db.execute(select(Application.status, func.count())
                                .where(Application.updated_at >= period_start).group_by(Application.status)):
        by_status[status.value] = n
    today = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    chart_start = today - timedelta(days=dashboard_service.CHART_DAYS - 1)
    daily = dashboard_service.daily_series(db, chart_start)
    signups = {
        (chart_start + timedelta(days=i)).date().isoformat(): 0
        for i in range(dashboard_service.CHART_DAYS)
    }
    for (created_at,) in db.execute(select(User.created_at).where(User.created_at >= chart_start)):
        day = created_at.date().isoformat()
        if day in signups:
            signups[day] += 1
    revenue_daily = {
        (chart_start + timedelta(days=i)).date().isoformat(): 0
        for i in range(dashboard_service.CHART_DAYS)
    }
    for paid_at, amount in db.execute(
        select(Payment.paid_at, Payment.amount_cents - Payment.refunded_cents).where(
            Payment.status.in_(("captured", "paid", "succeeded")),
            Payment.paid_at >= chart_start,
        )
    ):
        if paid_at is None:
            continue
        day = paid_at.date().isoformat()
        if day in revenue_daily:
            revenue_daily[day] += int(amount or 0)

    runs_by_status = {s.value: 0 for s in AutomationStatus}
    for status, n in db.execute(select(AutomationJob.status, func.count())
                                .where(AutomationJob.created_at >= now - timedelta(hours=24))
                                .group_by(AutomationJob.status)):
        runs_by_status[status.value] = n
    active_runs = db.scalar(select(func.count()).select_from(AutomationJob)
                            .where(AutomationJob.status.in_(ACTIVE_AUTOMATION_STATUSES)))
    devices = db.scalars(select(AgentDevice).where(AgentDevice.token_hash.is_not(None),
                                                   AgentDevice.revoked_at.is_(None))).all()

    mi_by_status = {s.value: 0 for s in MockInterviewSessionStatus}
    for status, n in db.execute(
        select(MockInterviewSession.status, func.count()).group_by(MockInterviewSession.status)
    ):
        mi_by_status[status.value] = n
    mi_this_month = db.scalar(
        select(func.count())
        .select_from(MockInterviewSession)
        .where(MockInterviewSession.created_at >= period_start)
    ) or 0
    mi_failed_jobs_24h = db.scalar(
        select(func.count())
        .select_from(MockInterviewFeedbackJob)
        .where(
            MockInterviewFeedbackJob.status == JOB_FAILED,
            MockInterviewFeedbackJob.created_at >= now - timedelta(hours=24),
        )
    ) or 0
    mi_daily = {
        (chart_start + timedelta(days=i)).date().isoformat(): 0
        for i in range(dashboard_service.CHART_DAYS)
    }
    for (created_at,) in db.execute(
        select(MockInterviewSession.created_at).where(MockInterviewSession.created_at >= chart_start)
    ):
        if created_at is None:
            continue
        day = created_at.date().isoformat()
        if day in mi_daily:
            mi_daily[day] += 1
    scores: list[float] = []
    for (fb,) in db.execute(
        select(MockInterviewSession.feedback).where(
            MockInterviewSession.status == MockInterviewSessionStatus.COMPLETED,
            MockInterviewSession.feedback.is_not(None),
        )
    ):
        if isinstance(fb, dict):
            raw = fb.get("overall_score")
            if isinstance(raw, (int, float)):
                scores.append(float(raw))
    li_by_status: dict[str, int] = {"active": 0, "completed": 0}
    for status, n in db.execute(select(LiveInterviewSession.status, func.count()).group_by(LiveInterviewSession.status)):
        li_by_status[str(status)] = n
    li_this_month = db.scalar(
        select(func.count())
        .select_from(LiveInterviewSession)
        .where(LiveInterviewSession.created_at >= period_start)
    ) or 0

    return {
        "users": users,
        "subscriptions": {"by_plan": [{"code": c, "name": n, "count": k} for c, n, k in by_plan],
                          "mrr_cents": mrr, "past_due": past_due},
        "revenue_30d_cents": revenue,
        "applications": {"this_month_by_status": by_status, "daily": [{"date": d, **v} for d, v in daily.items()]},
        "signups_daily": [{"date": d, "applied": n, "failed": 0} for d, n in signups.items()],
        "revenue_daily": [{"date": d, "applied": n, "failed": 0} for d, n in revenue_daily.items()],
        "automation": {"active_runs": active_runs, "last_24h_by_status": runs_by_status,
                       "devices": len(devices), "devices_online": sum(agent_service.is_online(d, now) for d in devices)},
        "mock_interviews": {
            "total_sessions": sum(mi_by_status.values()),
            "this_month": mi_this_month,
            "by_status": mi_by_status,
            "failed_feedback_jobs_24h": mi_failed_jobs_24h,
            "average_score": round(sum(scores) / len(scores), 1) if scores else None,
            "scored_sessions": len(scores),
            "daily": [{"date": d, "applied": n, "failed": 0} for d, n in mi_daily.items()],
        },
        "live_interviews": {
            "total_sessions": sum(li_by_status.values()),
            "this_month": li_this_month,
            "by_status": li_by_status,
        },
    }


# ----------------------------------------------------------------------------- users
def _user_row(db: Session, user: User, applications: int, staff_role: str | None = None) -> dict:
    limits = usage_service.plan_limits(db, user.id)
    return {
        "id": str(user.id), "email": user.email, "first_name": user.first_name, "last_name": user.last_name,
        "is_active": user.is_active, "is_verified": user.is_verified, "is_admin": user.is_admin,
        "created_at": _iso(user.created_at), "last_login_at": _iso(user.last_login_at),
        "plan": limits["plan"], "plan_name": limits["name"], "applications_this_month": applications,
        "staff_role": staff_role,
    }


def list_users(db: Session, params: PageParams, *, q: str | None = None, status: str | None = None,
               plan: str | None = None, kind: str | None = None) -> dict:
    """kind="team" lists admins and internal staff; kind="candidates" lists everyone else; None lists all."""
    stmt = select(User).order_by(User.created_at.desc(), User.id)
    if kind in ("team", "candidates"):
        from backend.app.models import InstituteMember, Partner

        team = or_(User.is_admin.is_(True), User.id.in_(select(StaffMember.user_id)))
        if kind == "team":
            stmt = stmt.where(team)
        else:
            # Candidates only: institute staff and partner accounts have their own panels.
            other_roles = or_(
                team,
                User.id.in_(select(InstituteMember.user_id)),
                User.id.in_(select(Partner.user_id)),
            )
            stmt = stmt.where(~other_roles)
    if q and q.strip():
        term = _like(q)
        stmt = stmt.where(or_(func.lower(User.email).like(term, escape="\\"),
                              func.lower(User.first_name + " " + User.last_name).like(term, escape="\\")))
    if status == "active":
        stmt = stmt.where(User.is_active.is_(True))
    elif status == "disabled":
        stmt = stmt.where(User.is_active.is_(False))
    elif status == "admin":
        stmt = stmt.where(User.is_admin.is_(True))
    elif status == "unverified":
        stmt = stmt.where(User.is_verified.is_(False))
    if plan:
        paying = select(Subscription.user_id).join(Subscription.plan).where(*_entitled_filter(_now()))
        if plan == FREE_PLAN:
            stmt = stmt.where(User.id.not_in(paying))
        else:
            stmt = stmt.where(User.id.in_(paying.where(Plan.code == plan)))
    users, total = paginate(db, stmt, params)
    period = usage_service.current_period()
    used = dict(db.execute(select(UsageCounter.user_id, UsageCounter.applications)
                           .where(UsageCounter.period == period, UsageCounter.user_id.in_([u.id for u in users]))).all())
    roles = {uid: role.value for uid, role in db.execute(
        select(StaffMember.user_id, StaffMember.role).where(StaffMember.user_id.in_([u.id for u in users])))}
    return page_response([_user_row(db, u, used.get(u.id, 0), roles.get(u.id)) for u in users], total, params)


def user_detail(db: Session, user_id: uuid.UUID) -> dict:
    user = _get_user(db, user_id)
    staff_role = db.scalar(select(StaffMember.role).where(StaffMember.user_id == user.id))
    usage = usage_service.usage_summary(db, user.id)
    subs = db.scalars(select(Subscription).where(Subscription.user_id == user.id)
                      .order_by(Subscription.created_at.desc()).limit(20)).all()
    runs = db.scalars(select(AutomationJob).where(AutomationJob.user_id == user.id)
                      .order_by(AutomationJob.created_at.desc()).limit(10)).all()
    devices = db.scalars(select(AgentDevice).where(AgentDevice.user_id == user.id, AgentDevice.token_hash.is_not(None),
                                                   AgentDevice.revoked_at.is_(None))).all()
    payments = db.scalars(select(Payment).where(Payment.user_id == user.id)
                          .order_by(Payment.created_at.desc()).limit(20)).all()
    by_status = {s.value: 0 for s in ApplicationStatus}
    for status, n in db.execute(select(Application.status, func.count()).where(Application.user_id == user.id)
                                .group_by(Application.status)):
        by_status[status.value] = n
    resumes = db.scalar(select(func.count()).select_from(Resume).where(Resume.user_id == user.id))
    return {
        "user": _user_row(db, user, usage["applications"]["used"], staff_role.value if staff_role else None),
        "usage": usage,
        "subscription": billing_service.sub_out(billing_service.current_subscription(db, user.id)),
        "subscriptions": [billing_service.sub_out(s) for s in subs],
        "payments": [billing_service.payment_out(p) for p in payments],
        "runs": [automation_service.run_out(r) for r in runs],
        "devices": [agent_service.device_out(d) for d in devices],
        "applications_by_status": by_status,
        "resumes": resumes,
        "candidate": _candidate(db, user, by_status),
    }


def _candidate(db: Session, user: User, by_status: dict[str, int]) -> dict:
    """Profile, search, resumes (names only), recent applications, and interviews for one candidate."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
    resumes = db.scalars(select(Resume).where(Resume.user_id == user.id)
                         .order_by(Resume.is_default.desc(), Resume.created_at.desc()).limit(50)).all()
    recent = db.execute(
        select(Application, Job).join(Job, Job.id == Application.job_id)
        .where(Application.user_id == user.id)
        .order_by(func.coalesce(Application.applied_at, Application.created_at).desc()).limit(25)
    ).all()
    since = _now() - timedelta(days=29)
    daily: dict[str, dict[str, int]] = {}
    for applied_at, status in db.execute(
        select(func.coalesce(Application.applied_at, Application.created_at), Application.status)
        .where(Application.user_id == user.id,
               func.coalesce(Application.applied_at, Application.created_at) >= since,
               Application.status.in_([ApplicationStatus.APPLIED, ApplicationStatus.FAILED]))
    ):
        day = applied_at.date().isoformat()
        bucket = daily.setdefault(day, {"applied": 0, "failed": 0})
        bucket["applied" if status == ApplicationStatus.APPLIED else "failed"] += 1
    days = [(since + timedelta(days=i)).date().isoformat() for i in range(30)]

    mocks = db.scalars(select(MockInterviewSession).where(MockInterviewSession.user_id == user.id)
                       .order_by(MockInterviewSession.created_at.desc()).limit(25)).all()
    mock_total = db.scalar(select(func.count()).select_from(MockInterviewSession)
                           .where(MockInterviewSession.user_id == user.id)) or 0
    lives = db.execute(
        select(LiveInterviewSession, LiveInterviewToken)
        .join(LiveInterviewToken, LiveInterviewToken.id == LiveInterviewSession.token_id)
        .where(LiveInterviewSession.user_id == user.id)
        .order_by(LiveInterviewSession.created_at.desc()).limit(50)
    ).all()
    tokens = {status: n for status, n in db.execute(
        select(LiveInterviewToken.status, func.count()).where(LiveInterviewToken.user_id == user.id)
        .group_by(LiveInterviewToken.status))}
    paid = db.execute(
        select(LiveInterviewOrder.currency, func.coalesce(func.sum(LiveInterviewOrder.amount_cents), 0))
        .where(LiveInterviewOrder.user_id == user.id, LiveInterviewOrder.status == "paid")
        .group_by(LiveInterviewOrder.currency)
    ).all()

    applied = by_status.get(ApplicationStatus.APPLIED.value, 0)
    failed = by_status.get(ApplicationStatus.FAILED.value, 0)
    mock_scores = [_score(m.feedback) for m in mocks]
    live_scores = [_score(s.feedback) for s, _ in lives]
    return {
        "profile": {
            "phone": profile.phone if profile else "",
            "headline": profile.headline if profile else "",
            "summary": profile.summary if profile else "",
            "current_title": profile.current_title if profile else "",
            "current_company": profile.current_company if profile else "",
            "experience_years": profile.experience_years if profile else None,
            "skills": list(profile.skills or []) if profile else [],
            "preferred_roles": list(profile.preferred_roles or []) if profile else [],
            "preferred_locations": list(profile.preferred_locations or []) if profile else [],
            "education": list(profile.education or []) if profile else [],
            "work_history": list(profile.work_history or []) if profile else [],
        },
        "search": None if search is None else {
            "keywords": list(search.keywords or []),
            "location": search.location,
            "easy_apply_only": search.easy_apply_only,
            "experience_level": list(search.experience_level or []),
            "job_type": list(search.job_type or []),
            "on_site": list(search.on_site or []),
            "date_posted": search.date_posted,
            "salary_min": search.salary_min,
            "salary_max": search.salary_max,
        },
        "resume_list": [{
            "id": str(r.id), "name": r.name, "file_type": r.file_type, "file_size": r.file_size,
            "is_default": r.is_default, "tailored": r.application_id is not None, "created_at": _iso(r.created_at),
        } for r in resumes],
        "stats": {
            "applications_total": sum(by_status.values()),
            "applied_total": applied,
            "success_rate": round(applied * 100 / (applied + failed)) if applied + failed else None,
            "mock_interviews_total": mock_total,
            "mock_average_score": _average(mock_scores),
            "live_interviews_total": len(lives),
            "live_average_score": _average(live_scores),
        },
        "applications_daily": [{"date": d, **daily.get(d, {"applied": 0, "failed": 0})} for d in days],
        "recent_applications": [{
            "id": str(app.id), "status": app.status.value, "title": job.title, "company": job.company,
            "location": job.location, "job_url": job.job_url, "failure_reason": app.failure_reason,
            "applied_at": _iso(app.applied_at), "created_at": _iso(app.created_at),
        } for app, job in recent],
        "mock_interviews": [{
            "id": str(m.id), "status": m.status.value,
            "job_title": str((m.context_snapshot or {}).get("job_title") or ""),
            "company": str((m.context_snapshot or {}).get("company") or ""),
            "interview_types": list(m.interview_types or []), "turn_count": m.turn_count,
            "overall_score": score, "created_at": _iso(m.created_at),
        } for m, score in zip(mocks, mock_scores)],
        "live_interviews": [{
            "id": str(s.id), "status": s.status, "job_title": s.job_title, "company": s.company,
            "token": t.code, "token_status": t.status, "overall_score": score,
            "lines": len(s.transcript or []), "started_at": _iso(s.started_at), "ended_at": _iso(s.ended_at),
        } for (s, t), score in zip(lives, live_scores)],
        "live_tokens": {
            "unused": tokens.get("unused", 0), "reserved": tokens.get("reserved", 0), "used": tokens.get("used", 0),
            "paid": [{"currency": c, "amount_cents": int(a)} for c, a in paid],
        },
        "journey": _journey(db, user, profile, search),
    }


def _journey(db: Session, user: User, profile: UserProfile | None, search: SearchConfig | None) -> dict:
    """Each setup step after registration with when it happened, and the first step still open."""
    def first(column, *where):
        return db.scalar(select(func.min(column)).where(*where))

    uid = user.id
    verified_at = first(AuthToken.used_at, AuthToken.user_id == uid, AuthToken.purpose == TokenPurpose.VERIFY_EMAIL) \
        if user.is_verified else None
    signed_in_at = first(AuthToken.created_at, AuthToken.user_id == uid, AuthToken.purpose == TokenPurpose.REFRESH) \
        or user.last_login_at
    profile_filled = profile is not None and bool(
        profile.headline or profile.summary or profile.skills or profile.work_history or profile.current_title)
    answers = db.scalar(select(ApplicationPreferences).where(ApplicationPreferences.user_id == uid))
    steps = [
        ("registered", "Registered", True, user.created_at, False),
        ("email_verified", "Verified email", user.is_verified, verified_at, False),
        ("signed_in", "First sign-in", signed_in_at is not None, signed_in_at, False),
        ("resume", "Uploaded a resume", None, first(Resume.created_at, Resume.user_id == uid), False),
        ("profile", "Filled in profile", profile_filled, profile.updated_at if profile_filled else None, False),
        ("job_preferences", "Saved job preferences", search is not None, search.created_at if search else None, False),
        ("application_answers", "Saved application answers", answers is not None,
         answers.created_at if answers else None, True),
        ("desktop_agent", "Connected the desktop agent", None, first(AgentDevice.paired_at, AgentDevice.user_id == uid), False),
        ("first_run", "Started automation", None, first(AutomationJob.created_at, AutomationJob.user_id == uid), False),
        ("first_application", "First job applied", None,
         first(Application.applied_at, Application.user_id == uid, Application.status == ApplicationStatus.APPLIED), False),
    ]
    out = [{"key": key, "label": label, "done": bool(at) if done is None else done, "at": _iso(at), "optional": optional}
           for key, label, done, at, optional in steps]
    stopped = next((s for s in out if not s["done"] and not s["optional"]), None)
    actions = {
        "email_verified": "Verify email", "signed_in": "Sign in for the first time", "resume": "Upload a resume",
        "profile": "Fill in profile", "job_preferences": "Save job preferences",
        "desktop_agent": "Connect the desktop agent", "first_run": "Start automation", "first_application": "Apply to a first job",
    }
    latest = [t for t in (
        user.last_login_at,
        db.scalar(select(func.max(Application.updated_at)).where(Application.user_id == uid)),
        db.scalar(select(func.max(AutomationJob.updated_at)).where(AutomationJob.user_id == uid)),
        db.scalar(select(func.max(AgentDevice.last_seen_at)).where(AgentDevice.user_id == uid)),
        db.scalar(select(func.max(Resume.created_at)).where(Resume.user_id == uid)),
        db.scalar(select(func.max(MockInterviewSession.updated_at)).where(MockInterviewSession.user_id == uid)),
        db.scalar(select(func.max(LiveInterviewSession.updated_at)).where(LiveInterviewSession.user_id == uid)),
        profile.updated_at if profile else None,
        search.updated_at if search else None,
        *(at for _, _, _, at, _ in steps),
    ) if t]
    last = max((t if t.tzinfo else t.replace(tzinfo=timezone.utc) for t in latest), default=None)
    return {
        "steps": out,
        "stopped_at": stopped["key"] if stopped else None,
        "stopped_label": actions.get(stopped["key"], stopped["label"]) if stopped else None,
        "stopped_step": out.index(stopped) + 1 if stopped else None,
        "completed": sum(1 for s in out if s["done"]),
        "total": len(out),
        "last_activity_at": _iso(last),
    }


def _score(feedback) -> int | None:
    value = feedback.get("overall_score") if isinstance(feedback, dict) else None
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _average(scores: list[int | None]) -> int | None:
    known = [s for s in scores if s is not None]
    return round(sum(known) / len(known)) if known else None


def user_live_interview(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> dict:
    user = _get_user(db, user_id)
    return {"user": {"id": str(user.id), "email": user.email, "name": f"{user.first_name} {user.last_name}".strip()},
            "session": live_interview_service.get_session(db, user.id, session_id)}


def create_user(
    db: Session,
    admin: User,
    *,
    email: str,
    password: str,
    first_name: str = "",
    last_name: str = "",
    is_admin: bool = False,
    is_verified: bool = True,
) -> dict:
    email = auth_service.normalize_email(email)
    if password.lower() == email:
        raise AppError("WEAK_PASSWORD", "Password must not be the email address.", 422)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise AppError("EMAIL_TAKEN", "That email already has an account.", 409)
    user = User(
        email=email,
        password_hash=hash_password(password),
        first_name=first_name[:100],
        last_name=last_name[:100],
        is_admin=is_admin,
        is_verified=is_verified,
        is_active=True,
    )
    db.add(user)
    db.flush()
    _audit(db, admin, "user.create", user, is_admin=is_admin, is_verified=is_verified)
    db.flush()
    return user_detail(db, user.id)


def update_user(
    db: Session,
    admin: User,
    user_id: uuid.UUID,
    *,
    email: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    is_active: bool | None = None,
    is_admin: bool | None = None,
    is_verified: bool | None = None,
) -> dict:
    user = _get_user(db, user_id)
    if user.id == admin.id and (is_active is False or is_admin is False):
        raise AppError("CANNOT_CHANGE_SELF", "You can't disable your own account or remove your own admin access.", 400)
    changes = {}
    if email is not None:
        email_norm = auth_service.normalize_email(email)
        if email_norm != user.email:
            if db.scalar(select(User.id).where(User.email == email_norm, User.id != user.id)) is not None:
                raise AppError("EMAIL_TAKEN", "That email already has an account.", 409)
            changes["email"] = [user.email, email_norm]
            user.email = email_norm
    if first_name is not None and first_name != user.first_name:
        changes["first_name"] = [user.first_name, first_name]
        user.first_name = first_name[:100]
    if last_name is not None and last_name != user.last_name:
        changes["last_name"] = [user.last_name, last_name]
        user.last_name = last_name[:100]
    if is_verified is not None and is_verified != user.is_verified:
        changes["is_verified"] = [user.is_verified, is_verified]
        user.is_verified = is_verified
    if is_admin is not None and is_admin != user.is_admin:
        changes["is_admin"] = [user.is_admin, is_admin]
        user.is_admin = is_admin
    if is_active is not None and is_active != user.is_active:
        changes["is_active"] = [user.is_active, is_active]
        user.is_active = is_active
        if not is_active:
            auth_service.revoke_all_sessions(db, user.id)        # also disconnects their computers
            active = automation_service.active_run(db, user.id)
            if active is not None and active.control != automation_service.CONTROL_STOP:
                automation_service.stop_run(db, user.id, active.id, reason=automation_service.STOP_ADMIN)
    if changes:
        _audit(db, admin, "user.update", user, **changes)
    db.flush()
    return user_detail(db, user.id)


def set_user_password(db: Session, admin: User, user_id: uuid.UUID, password: str) -> dict:
    user = _get_user(db, user_id)
    email = user.email
    if password.lower() == email:
        raise AppError("WEAK_PASSWORD", "Password must not be the email address.", 422)
    user.password_hash = hash_password(password)
    auth_service.revoke_all_sessions(db, user.id)
    _audit(db, admin, "user.password", user)
    db.flush()
    return user_detail(db, user.id)


def delete_user(db: Session, admin: User, user_id: uuid.UUID) -> None:
    user = _get_user(db, user_id)
    if user.id == admin.id:
        raise AppError("CANNOT_DELETE_SELF", "You can't delete your own account.", 400)
    if user.is_admin:
        admins = db.scalar(select(func.count()).select_from(User).where(User.is_admin.is_(True))) or 0
        if admins <= 1:
            raise AppError("LAST_ADMIN", "At least one admin account must remain.", 400)
    _audit(db, admin, "user.delete", user)
    db.delete(user)
    db.flush()


def grant_plan(db: Session, admin: User, user_id: uuid.UUID, plan_code: str, months: int, note: str = "") -> dict:
    """A complimentary plan, with no payment. Replaces an earlier grant; refused while the user pays."""
    user = _get_user(db, user_id)
    plan = billing_service.get_plan(db, plan_code)
    if plan.code == FREE_PLAN:
        raise AppError("FREE_PLAN", "Everyone has the Free plan already. Revoke the grant instead.", 400)
    if not 1 <= months <= MAX_GRANT_MONTHS:
        raise AppError("INVALID_MONTHS", f"Choose between 1 and {MAX_GRANT_MONTHS} months.", 422)
    current = billing_service.current_subscription(db, user.id)
    if current is not None and current.provider != ADMIN_PROVIDER:
        raise AppError("HAS_SUBSCRIPTION", "This user pays for a plan. Their paid plan has to end first.", 409)
    now = _now()
    for old in db.scalars(select(Subscription).where(Subscription.user_id == user.id,
                                                     Subscription.provider == ADMIN_PROVIDER,
                                                     Subscription.status.in_(billing_service.ENTITLED))).all():
        old.status, old.current_period_end = SubscriptionStatus.CANCELLED, now
    end = now + timedelta(days=30 * months)
    db.add(Subscription(user_id=user.id, plan_id=plan.id, status=SubscriptionStatus.ACTIVE, provider=ADMIN_PROVIDER,
                        current_period_start=now, current_period_end=end, cancel_at_period_end=True))
    until = end.strftime("%d %b %Y")
    notification_service.notify_event(
        db, user.id, "plan_granted", link="/billing",
        variables={"plan_name": plan.name, "message": f"It's on us until {until}. No payment is needed."},
    )
    _audit(db, admin, "plan.grant", user, plan=plan.code, months=months, until=end.isoformat(), note=note[:500])
    db.flush()
    return user_detail(db, user.id)


def revoke_grant(db: Session, admin: User, user_id: uuid.UUID) -> dict:
    user = _get_user(db, user_id)
    grants = db.scalars(select(Subscription).where(Subscription.user_id == user.id,
                                                   Subscription.provider == ADMIN_PROVIDER,
                                                   Subscription.status.in_(billing_service.ENTITLED))).all()
    if not grants:
        raise AppError("NO_GRANT", "This user has no complimentary plan.", 404)
    now = _now()
    for sub in grants:
        sub.status, sub.current_period_end = SubscriptionStatus.CANCELLED, now
    _audit(db, admin, "plan.revoke", user, plans=[s.plan.code for s in grants])
    db.flush()
    return user_detail(db, user.id)


# ----------------------------------------------------------------------------- lists
def list_payments(db: Session, params: PageParams, *, status: str | None = None, q: str | None = None) -> dict:
    stmt = (select(Payment, User.email).join(User, User.id == Payment.user_id)
            .order_by(Payment.created_at.desc(), Payment.id))
    if status:
        stmt = stmt.where(Payment.status == status)
    if q and q.strip():
        term = _like(q)
        stmt = stmt.where(func.lower(User.email).like(term, escape="\\"))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = [{**billing_service.payment_out(p), "user_id": str(p.user_id), "user_email": email, "provider": p.provider}
             for p, email in rows]
    return page_response(items, total, params)


def list_subscriptions(db: Session, params: PageParams, *, status: str | None = None, plan: str | None = None) -> dict:
    stmt = (select(Subscription, User.email).join(User, User.id == Subscription.user_id).join(Subscription.plan)
            .order_by(Subscription.created_at.desc(), Subscription.id))
    if status:
        stmt = stmt.where(Subscription.status == SubscriptionStatus(status))
    if plan:
        stmt = stmt.where(Plan.code == plan)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = [{**billing_service.sub_out(s), "user_id": str(s.user_id), "user_email": email} for s, email in rows]
    return page_response(items, total, params)


def list_runs(db: Session, params: PageParams, *, status: str | None = None) -> dict:
    stmt = (select(AutomationJob, User.email, AgentDevice.name).join(User, User.id == AutomationJob.user_id)
            .outerjoin(AgentDevice, AgentDevice.id == AutomationJob.device_id)
            .order_by(AutomationJob.created_at.desc(), AutomationJob.id))
    if status == "active":
        stmt = stmt.where(AutomationJob.status.in_(ACTIVE_AUTOMATION_STATUSES))
    elif status:
        stmt = stmt.where(AutomationJob.status == AutomationStatus(status))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = [{**automation_service.run_out(r), "user_id": str(r.user_id), "user_email": email, "device": device or ""}
             for r, email, device in rows]
    return page_response(items, total, params)


def stop_run(db: Session, admin: User, run_id: uuid.UUID) -> dict:
    run = db.get(AutomationJob, run_id)
    if run is None:
        raise AppError("NOT_FOUND", "Run not found", 404)
    run = automation_service.stop_run(db, run.user_id, run.id, reason=automation_service.STOP_ADMIN)
    owner = db.get(User, run.user_id)
    _audit(db, admin, "run.stop", owner, run_id=str(run.id))
    db.flush()
    return automation_service.run_out(run)


def list_applications(db: Session, params: PageParams, *, status: str | None = None, q: str | None = None) -> dict:
    stmt = (select(Application, Job, User.email).join(Job, Job.id == Application.job_id)
            .join(User, User.id == Application.user_id).order_by(Application.updated_at.desc(), Application.id))
    if status:
        stmt = stmt.where(Application.status == ApplicationStatus(status))
    if q and q.strip():
        term = _like(q)
        stmt = stmt.where(or_(func.lower(Job.title).like(term, escape="\\"), func.lower(Job.company).like(term, escape="\\"),
                              func.lower(User.email).like(term, escape="\\")))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = [{"id": str(a.id), "status": a.status.value, "applied_at": _iso(a.applied_at),
              "updated_at": _iso(a.updated_at), "failure_reason": a.failure_reason[:500],
              "user_id": str(a.user_id), "user_email": email,
              "job": {"title": j.title, "company": j.company, "location": j.location, "job_url": j.job_url}}
             for a, j, email in rows]
    return page_response(items, total, params)


_COMPANY_SORT_FIELDS = frozenset({"last_seen", "company", "jobs", "applied", "users", "search_filters"})


def _sort_company_items(items: list[dict], sort: str | None) -> None:
    raw = (sort or "-last_seen").strip()
    reverse = raw.startswith("-")
    field = raw.lstrip("-")
    if field not in _COMPANY_SORT_FIELDS:
        field = "last_seen"
        reverse = True

    def _key(item: dict):
        val = item.get(field)
        if field == "company":
            return (val or "").lower()
        if field == "last_seen":
            return val or ""
        return int(val or 0)

    items.sort(key=_key, reverse=reverse)


def list_companies(
    db: Session,
    params: PageParams,
    *,
    q: str | None = None,
    sort: str | None = None,
    filter: str | None = None,
    status: str | None = None,
) -> dict:
    """Every company in the directory, plus employers from jobs/search filters."""
    from backend.app.models import JobSource
    from backend.app.services import (
        company_ai_service, company_directory_service, company_logo_service, company_names,
    )
    from backend.app.services.job_discovery import (
        company_key as _ai_key,
        company_source_verified,
        source_kind,
    )

    company_key_expr = func.lower(func.trim(Job.company))
    boards = company_names.board_names(db)
    # Capture before the JobSource loop — that loop used to reuse the name `status`
    # and overwrite this query param (so pending/approved tabs never filtered).
    approval = (status or "").strip().lower()

    # co-* career sources → verified / linked status keyed by company name variants
    source_status: dict[str, str] = {}
    for row in db.scalars(
        select(JobSource).where(
            or_(JobSource.key.like("co-%"), func.lower(JobSource.name).like("% careers")),
        )
    ):
        if source_kind(row) != "company_career":
            continue
        settings = row.settings or {}
        names = [
            _company_name_from_job_source(row.name or ""),
            str(settings.get("company_name") or "").strip(),
        ]
        src_status = "verified" if company_source_verified(row) else "linked"
        for raw in names:
            if not raw:
                continue
            for candidate in {raw.strip().lower(), (_ai_key(raw) or "").strip()}:
                if not candidate:
                    continue
                if source_status.get(candidate) == "verified":
                    continue
                source_status[candidate] = src_status

    # Job activity is a small set compared with the directory — aggregate once.
    job_stats: dict[str, dict] = {}
    for key, name, jobs, applied, last_seen in db.execute(
        select(
            company_key_expr,
            func.max(Job.company),
            func.count(func.distinct(Job.id)),
            func.coalesce(func.sum(case((Application.status == ApplicationStatus.APPLIED, 1), else_=0)), 0),
            func.max(func.coalesce(Application.updated_at, Job.discovered_at)),
        )
        .select_from(Job)
        .outerjoin(Application, Application.job_id == Job.id)
        .where(func.trim(Job.company) != "")
        .group_by(company_key_expr)
    ):
        if not key or not company_names.is_employer(name, boards):
            continue
        job_stats[key] = {
            "company": (name or "").strip(),
            "jobs": int(jobs or 0),
            "applied": int(applied or 0),
            "last_seen": last_seen,
            "people": {},
            "filter_users": set(),
        }

    for key, user_id, email in db.execute(
        select(company_key_expr, User.id, User.email)
        .select_from(Job)
        .join(Application, Application.job_id == Job.id)
        .join(User, User.id == Application.user_id)
        .where(func.trim(Job.company) != "")
        .distinct()
    ):
        entry = job_stats.get(key)
        if entry is not None:
            entry["people"][str(user_id)] = email

    for user_id, companies, updated_at, email in db.execute(
        select(SearchConfig.user_id, SearchConfig.companies, SearchConfig.updated_at, User.email)
        .join(User, User.id == SearchConfig.user_id)
    ):
        if not isinstance(companies, list):
            continue
        for raw in companies:
            name = str(raw).strip()
            if not name:
                continue
            key = name.lower()
            entry = job_stats.get(key)
            if entry is None:
                entry = {
                    "company": name,
                    "jobs": 0,
                    "applied": 0,
                    "last_seen": updated_at,
                    "people": {},
                    "filter_users": set(),
                }
                job_stats[key] = entry
            entry["filter_users"].add(str(user_id))
            entry["people"][str(user_id)] = email
            if updated_at and (entry["last_seen"] is None or updated_at > entry["last_seen"]):
                entry["last_seen"] = updated_at

    reviews = {
        r.company_key: r for r in db.scalars(select(CompanyAiReview)) if company_ai_service.is_fresh(r)
    }

    # Single pass over the directory (primary catalogue after job-source sync).
    by_key: dict[str, dict] = {}
    directory: dict[str, CompanyDirectoryProfile] = {}
    for profile in db.scalars(select(CompanyDirectoryProfile)):
        dir_key = profile.company_key
        if not dir_key:
            continue
        directory[dir_key] = profile
        ai_name = _ai_key(profile.company_name).strip()
        if ai_name:
            directory[ai_name] = profile
        # Directory rows are curated employers — skip the expensive is_employer scan.
        stats = job_stats.pop(dir_key, None)
        if stats is None and ai_name:
            stats = job_stats.pop(ai_name, None)
        if stats is None:
            stats = {
                "company": (profile.company_name or "").strip(),
                "jobs": 0,
                "applied": 0,
                "last_seen": profile.created_at,
                "people": {},
                "filter_users": set(),
            }
        else:
            stats["company"] = (profile.company_name or stats["company"] or "").strip()
            if profile.created_at and (
                stats["last_seen"] is None or profile.created_at > stats["last_seen"]
            ):
                # Prefer activity timestamps already on stats; keep created_at only when empty.
                pass
        by_key[dir_key] = stats

    # Employers that appear on jobs/search filters but are not yet in the directory.
    for key, stats in job_stats.items():
        if key not in by_key and company_names.is_employer(stats["company"], boards):
            by_key[key] = stats

    needle = (q or "").strip().lower()
    scope = (filter or "").strip().lower()
    items: list[dict] = []
    for key, entry in by_key.items():
        emails = sorted(set(entry["people"].values()))
        company = entry["company"]
        if needle and needle not in company.lower() and not any(needle in email.lower() for email in emails):
            continue
        ai_key = _ai_key(company).strip()
        review = reviews.get(ai_key) if ai_key else reviews.get(key)
        if scope == "applied" and not entry["applied"]:
            continue
        if scope == "search" and not entry["filter_users"]:
            continue
        if scope == "jobs" and not entry["jobs"]:
            continue
        if scope in {"ai_genuine", "ai_doubt", "ai_scam"}:
            if review is None or review.verdict != scope[3:]:
                continue
        elif scope == "ai_unchecked" and review is not None:
            continue
        profile = directory.get(key) or (directory.get(ai_key) if ai_key else None)
        domains = (review.official_domains or []) if review is not None else []
        verified_status = source_status.get(key) or (source_status.get(ai_key) if ai_key else None)
        website = (profile.website if profile else "") or (f"https://{domains[0]}" if domains else "")
        logo_url = (profile.logo_url if profile else "") or ""
        if not logo_url and website:
            logo_url = company_logo_service.logo_url_for_website(website)
        if not logo_url and domains:
            logo_url = company_logo_service.logo_url_for_domain(domains[0])
        items.append({
            "ai": None if review is None else {
                "verdict": review.verdict, "confidence": review.confidence, "company_type": review.company_type,
                "summary": review.summary,
            },
            "website": website,
            "location": (profile.location if profile else "") or "",
            "logo_url": logo_url,
            "company": company,
            "users": len(entry["people"]),
            "user_emails": emails[:8],
            "jobs": entry["jobs"],
            "applied": entry["applied"],
            "search_filters": len(entry["filter_users"]),
            "last_seen": _iso(entry["last_seen"]),
            "verified_source": verified_status == "verified",
            "has_job_source": verified_status is not None,
        })

    def _has_http_website(row: dict) -> bool:
        site = str(row.get("website") or "").strip().lower()
        return site.startswith("http://") or site.startswith("https://")

    # Pending companies without a website are not actionable — drop them from the list.
    # Approved (verified career source) rows stay even if the website field is empty.
    items = [row for row in items if row["verified_source"] or _has_http_website(row)]

    approved_n = sum(1 for row in items if row["verified_source"])
    pending_n = len(items) - approved_n
    if approval == "approved":
        items = [row for row in items if row["verified_source"]]
    elif approval == "pending":
        items = [row for row in items if not row["verified_source"]]

    _sort_company_items(items, sort)
    # Queue AI checks after building the page so listing stays fast.
    start = (params.page - 1) * params.page_size
    page_items = items[start:start + params.page_size]
    unchecked_names = [row["company"] for row in page_items if row["ai"] is None][:40]
    if unchecked_names:
        try:
            global _LAST_COMPANY_AI_AUTO
            now = monotonic()
            if now - _LAST_COMPANY_AI_AUTO >= 45:
                _LAST_COMPANY_AI_AUTO = now
                company_ai_service.schedule_ai_checks(unchecked_names)
        except Exception:
            logger.exception("Auto-queue of company AI checks failed")
    payload = page_response(page_items, len(items), params)
    payload["counts"] = {
        "all": approved_n + pending_n,
        "approved": approved_n,
        "pending": pending_n,
    }
    return payload


def company_detail(db: Session, name: str) -> dict:
    """Overview, jobs with applied counts, posting contacts, and web-sourced directory data."""
    from automation.company_contacts import contact_key, extract_published_contacts, merge_contacts
    from backend.app.services import company_directory_service

    key = name.strip().lower()
    if not key:
        raise AppError("NOT_FOUND", "Company not found", 404)

    profile = company_directory_service.get_profile(db, name)
    if company_directory_service.clear_stale_firecrawl_error(profile):
        db.commit()

    jobs: dict[str, dict] = {}
    published: dict[str, dict] = {}
    display = (profile.company_name if profile and profile.company_name else name.strip())
    locations: set[str] = set()
    last_seen = None
    filter_users: set[str] = set()
    applicants: set[str] = set()
    status_breakdown: dict[str, int] = {s.value: 0 for s in ApplicationStatus}

    def touch(when) -> None:
        nonlocal last_seen
        if when and (last_seen is None or when > last_seen):
            last_seen = when

    application_items: list[dict] = []
    candidate_map: dict[str, dict] = {}

    rows = db.execute(
        select(Job, Application, User.email)
        .join(Application, Application.job_id == Job.id)
        .join(User, User.id == Application.user_id)
        .where(func.lower(func.trim(Job.company)) == key)
        .order_by(Application.updated_at.desc(), Application.id)
    ).all()
    for job, application, user_email in rows:
        display = (job.company or display).strip() or display
        touch(application.updated_at)
        uid = str(application.user_id)
        applicants.add(uid)
        status_breakdown[application.status.value] = status_breakdown.get(application.status.value, 0) + 1
        application_items.append({
            "id": str(application.id),
            "status": application.status.value,
            "applied_at": _iso(application.applied_at),
            "updated_at": _iso(application.updated_at),
            "failure_reason": (application.failure_reason or "")[:500],
            "user_id": uid,
            "user_email": user_email,
            "job": {
                "id": str(job.id),
                "title": job.title,
                "location": job.location,
                "job_url": job.job_url,
                "platform": job.platform or "linkedin",
            },
        })
        cand = candidate_map.get(uid)
        if cand is None:
            cand = {
                "user_id": uid,
                "user_email": user_email,
                "applications": 0,
                "applied": 0,
                "in_search_filter": False,
                "last_seen": None,
            }
            candidate_map[uid] = cand
        cand["applications"] += 1
        if application.status == ApplicationStatus.APPLIED:
            cand["applied"] += 1
        if application.updated_at and (cand["last_seen"] is None or application.updated_at > cand["last_seen"]):
            cand["last_seen"] = application.updated_at
        if job.location.strip():
            locations.add(job.location.strip())
        bucket = jobs.get(str(job.id))
        if bucket is None:
            bucket = {
                "id": str(job.id),
                "title": job.title,
                "location": job.location,
                "job_url": job.job_url,
                "platform": job.platform or "linkedin",
                "discovered_at": job.discovered_at,
                "applied": 0,
                "discovered": 0,
                "users": set(),
                "last_seen": application.updated_at,
            }
            jobs[str(job.id)] = bucket
            for row in merge_contacts(
                list(job.published_contacts or []),
                extract_published_contacts(job.description or ""),
            ):
                ident = contact_key(row)
                if not ident:
                    continue
                entry = published.get(ident)
                if entry is None:
                    entry = {**row, "jobs": []}
                    published[ident] = entry
                if not any(item["title"] == job.title for item in entry["jobs"]):
                    entry["jobs"].append({"title": job.title, "job_url": job.job_url})
        bucket["users"].add(str(application.user_id))
        touch_job = application.updated_at
        if touch_job and (bucket["last_seen"] is None or touch_job > bucket["last_seen"]):
            bucket["last_seen"] = touch_job
        if application.status == ApplicationStatus.APPLIED:
            bucket["applied"] += 1
        else:
            bucket["discovered"] += 1

    # Jobs a search turned up for this company, even when nobody has applied to them.
    for job in db.scalars(
        select(Job)
        .where(func.lower(func.trim(Job.company)) == key)
        .order_by(Job.discovered_at.desc())
        .limit(500)
    ):
        if str(job.id) in jobs:
            continue
        display = (job.company or display).strip() or display
        touch(job.discovered_at)
        if job.location.strip():
            locations.add(job.location.strip())
        jobs[str(job.id)] = {
            "id": str(job.id),
            "title": job.title,
            "location": job.location,
            "job_url": job.job_url,
            "platform": job.platform or "linkedin",
            "discovered_at": job.discovered_at,
            "applied": 0,
            "discovered": 0,
            "users": set(),
            "last_seen": job.discovered_at,
        }
        for row in merge_contacts(
            list(job.published_contacts or []),
            extract_published_contacts(job.description or ""),
        ):
            ident = contact_key(row)
            if not ident:
                continue
            entry = published.get(ident)
            if entry is None:
                entry = {**row, "jobs": []}
                published[ident] = entry
            if not any(item["title"] == job.title for item in entry["jobs"]):
                entry["jobs"].append({"title": job.title, "job_url": job.job_url})

    for user_id, companies, updated_at in db.execute(
        select(SearchConfig.user_id, SearchConfig.companies, SearchConfig.updated_at)
    ):
        if not isinstance(companies, list):
            continue
        if not any(str(raw).strip().lower() == key for raw in companies):
            continue
        filter_users.add(str(user_id))
        touch(updated_at)

    for uid in filter_users:
        cand = candidate_map.get(uid)
        if cand is None:
            try:
                user_uuid = uuid.UUID(uid)
            except (ValueError, TypeError):
                continue
            email = db.scalar(select(User.email).where(User.id == user_uuid))
            cand = {
                "user_id": uid,
                "user_email": email or "",
                "applications": 0,
                "applied": 0,
                "in_search_filter": True,
                "last_seen": None,
            }
            candidate_map[uid] = cand
        else:
            cand["in_search_filter"] = True

    applications_total = len(application_items)
    application_items = application_items[:200]

    candidate_items = []
    for cand in candidate_map.values():
        candidate_items.append({
            **cand,
            "last_seen": _iso(cand["last_seen"]),
        })
    candidate_items.sort(
        key=lambda row: (-row["applications"], -row["applied"], (row["user_email"] or "").lower()),
    )

    if not jobs and not filter_users and profile is None:
        raise AppError("NOT_FOUND", "Company not found", 404)

    applied = sum(job["applied"] for job in jobs.values())
    job_items = [{
        "id": job["id"],
        "title": job["title"],
        "location": job["location"],
        "job_url": job["job_url"],
        "platform": job["platform"],
        "discovered_at": _iso(job["discovered_at"]),
        "applied": job["applied"],
        "other": job["discovered"],
        "users": len(job["users"]),
        "last_seen": _iso(job["last_seen"]),
    } for job in jobs.values()]
    job_items.sort(key=lambda item: (-item["applied"], -item["users"], item["title"].lower()))

    def _emails_for(user_ids: set[str]) -> list[str]:
        if not user_ids:
            return []
        ids = []
        for raw in user_ids:
            try:
                ids.append(uuid.UUID(raw))
            except (ValueError, TypeError):
                continue
        if not ids:
            return []
        rows = db.execute(select(User.email).where(User.id.in_(ids)).order_by(User.email)).all()
        return [email for (email,) in rows if email]

    applicant_emails = _emails_for(applicants)
    search_filter_emails = _emails_for(filter_users)

    posting_contacts = [{
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "role": row["role"],
        "link": row["link"],
        "jobs": row["jobs"],
        "origin": "posting",
        "sources": [],
    } for row in published.values()]

    if profile is None:
        profile = company_directory_service.get_profile(db, display)
    directory_rows = company_directory_service.directory_contacts_for_api(profile)
    for row in directory_rows:
        row["origin"] = "web"

    merged_contacts: dict[str, dict] = {}
    contact_order: list[str] = []
    for row in posting_contacts + directory_rows:
        key = contact_key(row)
        if not key:
            continue
        existing = merged_contacts.get(key)
        if existing is None:
            merged_contacts[key] = dict(row)
            contact_order.append(key)
            continue
        for field in ("name", "email", "phone", "role", "link"):
            if not existing.get(field) and row.get(field):
                existing[field] = row[field]
        if row.get("origin") == "web" and existing.get("origin") != "web":
            existing["origin"] = "both"
        for job in row.get("jobs") or []:
            if job not in existing["jobs"]:
                existing["jobs"].append(job)
        for src in row.get("sources") or []:
            if src not in existing["sources"]:
                existing["sources"].append(src)

    contact_items = [merged_contacts[k] for k in contact_order]
    contact_items.sort(key=lambda item: (-int(bool(item["email"] or item["phone"])), item["name"].lower() or item["email"]))

    external_links = list(profile.job_links or []) if profile else []
    known_urls = {j["job_url"] for j in job_items if j.get("job_url")}
    for link in external_links:
        link["known_in_app"] = link.get("url") in known_urls

    posting_only = sum(1 for c in contact_items if c.get("origin") == "posting")
    web_only = sum(1 for c in contact_items if c.get("origin") == "web")
    both_origins = sum(1 for c in contact_items if c.get("origin") == "both")

    from backend.app.models.portal import CompanyTrust, EmployerPortal
    from backend.app.services import company_ai_service, company_logo_service, portal_service
    from backend.app.services.job_discovery import company_key as trust_key

    ai_key = company_ai_service.company_key(display)
    ai_row = company_ai_service.fresh_reviews(db, [ai_key]).get(ai_key) if ai_key else None
    ai_view = company_ai_service.view(ai_row)
    logo_url = (profile.logo_url if profile else "") or ""
    if not logo_url and profile and profile.website:
        logo_url = company_logo_service.logo_url_for_website(profile.website)
    if not logo_url and ai_view and (ai_view.get("official_domains") or []):
        logo_url = company_logo_service.logo_url_for_domain(ai_view["official_domains"][0])

    directory_location = (profile.location if profile else "") or ""
    ckey = trust_key(display).strip()
    trust_row = db.scalar(select(CompanyTrust).where(CompanyTrust.company_key == ckey)) if ckey else None
    trust_view = None
    if trust_row is not None:
        trust_view = {
            "id": str(trust_row.id),
            "company_key": trust_row.company_key,
            "company_name": trust_row.company_name,
            "company_domain": trust_row.company_domain,
            "verdict": trust_row.verdict,
            "trust_score": trust_row.trust_score,
            "red_flags": trust_row.red_flags or [],
            "positive_signals": trust_row.positive_signals or [],
            "summary": trust_row.summary or "",
            "checked_at": _iso(trust_row.checked_at),
            "expires_at": _iso(trust_row.expires_at),
        }
    portal_rows = (
        db.scalars(
            select(EmployerPortal)
            .where(EmployerPortal.company_key == ckey)
            .order_by(EmployerPortal.created_at.desc())
            .limit(50)
        ).all()
        if ckey
        else []
    )
    portals_view = [portal_service.public_portal(row) for row in portal_rows]

    from backend.app.services import company_intelligence, job_discovery as discovery_service

    job_source_row = discovery_service.find_job_source_for_company(db, display)
    job_source_view = discovery_service.public_source(job_source_row) if job_source_row is not None else None

    return {
        "company": display,
        "users": len(applicants),
        "jobs": len(job_items),
        "applied": applied,
        "search_filters": len(filter_users),
        "locations": sorted(locations),
        "location": directory_location,
        "last_seen": _iso(last_seen),
        "applicant_emails": applicant_emails,
        "search_filter_emails": search_filter_emails,
        "status_breakdown": status_breakdown,
        "applications": application_items,
        "applications_total": applications_total,
        "candidates": candidate_items,
        "job_list": job_items,
        "contacts": contact_items,
        "contact_stats": {
            "total": len(contact_items),
            "from_postings": posting_only + both_origins,
            "from_web": web_only + both_origins,
        },
        "profiling": company_directory_service.profiling_snapshot(profile),
        "source_pages": list(profile.source_pages or []) if profile else [],
        "external_job_links": external_links,
        "website": (profile.website if profile else "") or "",
        "industry": (profile.industry if profile else "") or "",
        "about": (profile.about if profile else "") or "",
        "logo_url": logo_url,
        "intelligence": (
            company_intelligence.intelligence_for_api(getattr(profile, "intelligence", None))
            if profile is not None
            else None
        ),
        "ai": ai_view,
        "trust": trust_view,
        "portals": portals_view,
        "job_source": job_source_view,
    }


def run_company_ai_checks(
    db: Session,
    *,
    limit: int = 12,
    force: bool = False,
    q: str | None = None,
    filter: str | None = None,
) -> dict:
    """Ask the AI about unchecked companies (or re-check when force=True).

    Uses a catalogue job when available; otherwise reviews the directory profile.
    Remaining unchecked names are queued in the background so every company gets checked.
    """
    from backend.app.services import company_ai_service, job_verification_service
    from backend.app.services.job_discovery import company_key as ai_company_key

    limit = max(1, min(int(limit or 12), 48))
    if not company_ai_service.ready(db):
        raise AppError("AI_DISABLED", "Platform AI is not enabled for company checks.", 503)

    scope = (filter or "").strip().lower() or ("" if force else "ai_unchecked")
    listed = list_companies(
        db,
        PageParams(page=1, page_size=max(limit * 20, 200)),
        q=q,
        sort="-jobs",
        filter=scope or None,
    )
    names: list[str] = []
    for row in listed["items"]:
        if force or row.get("ai") is None:
            names.append(row["company"])
        if len(names) >= max(limit * 10, 100):
            break

    reviewed = 0
    jobs_updated = 0
    now_names: list[str] = []
    deferred: list[str] = []
    for i, name in enumerate(names):
        if i < limit:
            now_names.append(name)
        else:
            deferred.append(name)

    for name in now_names:
        key = ai_company_key(name).strip()
        if not key:
            continue
        job = db.scalar(
            select(Job)
            .where(Job.canonical_job_id.is_(None), func.lower(func.trim(Job.company)) == name.strip().lower())
            .order_by(Job.discovered_at.desc())
            .limit(1)
        )
        try:
            if job is not None and company_ai_service.reviewable(job):
                _reviews, fresh = company_ai_service.review_companies(db, [job], max_new=1, force=force)
                if fresh:
                    reviewed += len(fresh)
                    jobs_updated += job_verification_service.apply_company_reviews(db, fresh)
            else:
                had = bool(company_ai_service.fresh_reviews(db, [key]).get(key)) and not force
                row = company_ai_service.review_directory_company(db, name, force=force)
                if row is not None and not had:
                    reviewed += 1
        except AppError as exc:
            if exc.code == "AI_DISABLED":
                raise
            logger.info("AI check skipped for %s: %s", name, exc.code)
        except Exception:
            logger.exception("AI check failed for %s", name)

    queued = company_ai_service.schedule_ai_checks(deferred, force=force) if deferred else 0
    # Also drain the rest of the unchecked directory when the admin runs a full pass.
    if not q and scope in ("", "ai_unchecked"):
        queued += company_ai_service.schedule_unchecked_directory(db, limit=2000)

    db.commit()
    pending = max(0, int(listed["total"]) - reviewed) if scope == "ai_unchecked" else 0
    parts = []
    if reviewed:
        parts.append(
            f"Checked {reviewed} compan{'y' if reviewed == 1 else 'ies'}"
            + (f"; updated {jobs_updated} related job verification(s)" if jobs_updated else "")
        )
    if queued:
        parts.append(f"queued {queued} more in the background")
    return {
        "reviewed": reviewed,
        "jobs_updated": jobs_updated,
        "candidates": len(now_names),
        "queued": queued,
        "pending": pending,
        "message": "; ".join(parts) + "." if parts else "Nothing new to check right now.",
    }


def run_company_ai_check_one(db: Session, name: str, *, force: bool = False) -> dict:
    """Run an AI legitimacy check for one company. Uses a catalogue job when available, else the directory profile."""
    from backend.app.services import company_ai_service, job_verification_service
    from backend.app.services.job_discovery import company_key as ai_company_key

    display = " ".join(str(name or "").split())
    if not display:
        raise AppError("VALIDATION_ERROR", "A company name is required.", 422)
    if not company_ai_service.ready(db):
        raise AppError("AI_DISABLED", "Platform AI is not enabled for company checks.", 503)

    key = ai_company_key(display).strip()
    had_fresh = bool(key and company_ai_service.fresh_reviews(db, [key]).get(key)) and not force
    job = db.scalar(
        select(Job)
        .where(Job.canonical_job_id.is_(None), func.lower(func.trim(Job.company)) == display.lower())
        .order_by(Job.discovered_at.desc())
        .limit(1)
    )
    reviewed = 0
    jobs_updated = 0
    if job is not None and company_ai_service.reviewable(job):
        _reviews, fresh = company_ai_service.review_companies(db, [job], max_new=1, force=force)
        reviewed = len(fresh)
        jobs_updated = job_verification_service.apply_company_reviews(db, fresh) if fresh else 0
        row = _reviews.get(key) if key else None
    else:
        row = company_ai_service.review_directory_company(db, display, force=force)
        reviewed = 0 if had_fresh else (1 if row is not None else 0)

    detail = company_detail(db, display)
    return {
        "reviewed": reviewed,
        "jobs_updated": jobs_updated,
        "company": display,
        "ai": company_ai_service.view(row) if row is not None else detail.get("ai"),
        "message": (
            f"Checked {display}."
            if reviewed
            else f"{display} already has a fresh AI review."
        ),
        "detail": detail,
    }


def _company_name_from_job_source(name: str) -> str:
    """Job-source career rows are stored as '<Company> careers' — strip that suffix for the directory."""
    text = " ".join(str(name or "").split())
    if text.lower().endswith(" careers"):
        return text[: -len(" careers")].strip()
    return text


def import_company_logos(db: Session, *, force: bool = False) -> dict:
    """Fill logo_url for every directory company that has a website or AI domain."""
    from backend.app.services import company_logo_service

    return company_logo_service.import_logos(db, force=force)


def import_companies_from_job_sources(db: Session) -> dict:
    """Add every employer career page from Job sources (co-* keys) into the company directory."""
    from backend.app.core.sqlite_retry import commit_with_retry
    from backend.app.models import JobSource
    from backend.app.services import company_directory_service, company_names

    boards = company_names.board_names(db)
    known = {p.company_key for p in db.scalars(select(CompanyDirectoryProfile))}
    created = 0
    updated = 0
    skipped = 0
    with_website = 0
    new_names: list[str] = []
    pending = 0
    batch_size = 50

    for source in db.scalars(select(JobSource).where(JobSource.key.like("co-%")).order_by(JobSource.name)):
        name = _company_name_from_job_source(source.name or "")
        if not company_names.is_employer(name, boards):
            skipped += 1
            continue
        key = company_directory_service.company_key(name)
        if not key:
            skipped += 1
            continue
        settings = dict(source.settings or {})
        website_raw = (
            str(settings.get("corporate_website") or "").strip()
            or str(source.authorized_url or "").strip()
        )
        website = company_directory_service.own_site_from_url(website_raw) or (
            website_raw[:512] if website_raw.startswith(("http://", "https://")) else ""
        )
        location = str(settings.get("target_cities") or "").strip()[:255]
        industry = str(settings.get("industry") or "").strip()[:255]
        about = f"Imported from job source {source.key}"
        existed = key in known
        profile = company_directory_service.record_details(
            db,
            name,
            website=website,
            location=location,
            industry=industry,
            about=about,
            schedule_followups=False,
        )
        if profile is None:
            skipped += 1
            continue
        career = str(source.authorized_url or website_raw or "").strip()
        if career.startswith(("http://", "https://")):
            links = list(profile.job_links or [])
            if not any(str(item.get("url") or "") == career for item in links if isinstance(item, dict)):
                links.append({"url": career[:1024], "title": "Careers"})
                profile.job_links = links[:50]
            pages = list(profile.source_pages or [])
            if not any(str(item.get("url") or "") == career for item in pages if isinstance(item, dict)):
                pages.append({"url": career[:1024], "title": "Careers"})
                profile.source_pages = pages[:30]
        known.add(key)
        if existed:
            updated += 1
        else:
            created += 1
            new_names.append(profile.company_name or name)
        if website:
            with_website += 1
        pending += 1
        if pending >= batch_size:
            commit_with_retry(db, attempts=20, base_delay=0.1)
            pending = 0
    if pending:
        commit_with_retry(db, attempts=20, base_delay=0.1)

    from backend.app.services import company_ai_service

    ai_queued = company_ai_service.schedule_ai_checks(new_names) if new_names else 0
    return {
        "found": created + updated,
        "created": created,
        "updated": updated,
        "already_listed": updated,
        "skipped": skipped,
        "with_website": with_website,
        "ai_queued": ai_queued,
        "enrich_queued": 0,
        "source": "job_sources",
    }


def import_companies_from_jobs(db: Session, *, include_job_sources: bool = True) -> dict:
    """Sync the company directory from catalogue jobs and (by default) career-page job sources."""
    from collections import Counter

    from backend.app.services import company_directory_service, company_names

    boards = company_names.board_names(db)
    known = {p.company_key for p in db.scalars(select(CompanyDirectoryProfile))}
    grouped: dict[str, dict] = {}
    for company, location, website in db.execute(
        select(Job.company, Job.location, Job.employer_website).where(
            Job.canonical_job_id.is_(None), func.trim(Job.company) != ""
        )
    ):
        name = " ".join(str(company or "").split())
        if not company_names.is_employer(name, boards):
            continue
        entry = grouped.setdefault(
            company_directory_service.company_key(name),
            {"name": name, "locations": Counter(), "websites": Counter()},
        )
        if str(location or "").strip():
            entry["locations"][str(location).strip()] += 1
        site = company_directory_service.own_site_from_url(website)
        if site:
            entry["websites"][site] += 1

    created = 0
    with_website = 0
    new_from_jobs: list[str] = []
    for key, entry in grouped.items():
        location = entry["locations"].most_common(1)[0][0] if entry["locations"] else ""
        website = entry["websites"].most_common(1)[0][0] if entry["websites"] else ""
        existed = key in known
        company_directory_service.record_details(
            db, entry["name"], website=website, location=location, schedule_followups=not include_job_sources,
        )
        if not existed:
            created += 1
            new_from_jobs.append(entry["name"])
            known.add(key)
        with_website += 1 if website else 0
    db.commit()

    sources_out = {
        "found": 0, "created": 0, "updated": 0, "already_listed": 0, "skipped": 0,
        "with_website": 0, "ai_queued": 0, "enrich_queued": 0,
    }
    if include_job_sources:
        sources_out = import_companies_from_job_sources(db)

    from backend.app.services import company_ai_service

    ai_queued = sources_out.get("ai_queued", 0)
    if new_from_jobs and not include_job_sources:
        ai_queued = company_ai_service.schedule_ai_checks(new_from_jobs)
    elif new_from_jobs:
        ai_queued += company_ai_service.schedule_ai_checks(new_from_jobs)

    from backend.app.services import company_logo_service

    logos = company_logo_service.import_logos(db, force=False)
    total_created = created + int(sources_out.get("created") or 0)
    total_found = len(grouped) + int(sources_out.get("found") or 0)
    return {
        "found": total_found,
        "created": total_created,
        "already_listed": (len(grouped) - created) + int(sources_out.get("already_listed") or 0),
        "with_website": with_website + int(sources_out.get("with_website") or 0),
        "logos_filled": logos.get("filled", 0),
        "ai_queued": ai_queued,
        "enrich_queued": int(sources_out.get("enrich_queued") or 0),
        "from_jobs": {"found": len(grouped), "created": created},
        "from_sources": sources_out,
        "message": (
            f"Synced {total_created} new companies "
            f"({created} from jobs, {sources_out.get('created', 0)} from job sources). "
            f"{(len(grouped) - created) + int(sources_out.get('already_listed') or 0)} already listed. "
            f"Logos filled: {logos.get('filled', 0)}."
        ),
    }


def enrich_company_directory(db: Session, name: str, *, website: str | None = None) -> dict:
    from backend.app.core.errors import AppError
    from backend.app.services import company_directory_service

    display = str(name or "").strip()
    if len(display) < 2:
        raise AppError("VALIDATION_ERROR", "Company name is required before profiling.", 422)
    profile = company_directory_service.get_or_create_profile(db, display)
    company_directory_service.clear_stale_firecrawl_error(profile)

    # Optional website from Save & start — apply before validation so edit→enrich can't race a missing site.
    incoming = str(website or "").strip()
    if incoming:
        if not incoming.lower().startswith(("http://", "https://")):
            raise AppError("VALIDATION_ERROR", "The website must start with http:// or https://.", 422)
        profile.website = incoming[:512]

    site = str(profile.website or "").strip()
    if not site.lower().startswith(("http://", "https://")):
        raise AppError(
            "WEBSITE_REQUIRED",
            "Add the company website (https://…) before running company profiling.",
            422,
        )
    # Ensure the key matches the name used for enrichment (avoids orphan rows after renames).
    want_key = company_directory_service.company_key(display)
    if want_key and profile.company_key != want_key:
        other = company_directory_service.get_profile(db, display)
        if other is not None and other.id != profile.id:
            if not str(profile.website or "").strip() and str(other.website or "").strip():
                profile.website = other.website
            db.delete(other)
            db.flush()
        profile.company_key = want_key
        profile.company_name = display[:255]
    db.commit()
    company_directory_service.schedule_enrichment(profile.company_name or display, force=True)
    return company_detail(db, profile.company_name or display)


def _enrich_companies_bulk_work(
    db: Session,
    *,
    q: str | None = None,
    filter: str | None = None,
    status: str | None = None,
    limit: int | None = None,
    force: bool = False,
) -> dict:
    """Scan the company list and enqueue public-web HR profiling (may take a while)."""
    from backend.app.services import company_directory_service

    cap = None if limit is None or int(limit) <= 0 else max(1, min(int(limit), 15000))
    names: list[str] = []
    total = 0
    page = 1
    page_size = 100
    while True:
        listed = list_companies(
            db,
            PageParams(page=page, page_size=page_size),
            q=q,
            sort="-jobs",
            filter=filter,
            status=status,
        )
        total = int(listed.get("total") or 0)
        for row in listed["items"]:
            name = (row.get("company") or "").strip()
            website = str(row.get("website") or "").strip().lower()
            if len(name) < 2:
                continue
            if not website.startswith(("http://", "https://")):
                continue
            names.append(name)
            if cap is not None and len(names) >= cap:
                break
        if cap is not None and len(names) >= cap:
            break
        if page * page_size >= total or not listed["items"]:
            break
        page += 1

    result = company_directory_service.schedule_enrichment_bulk(db, names, force=force)
    queued = result["queued"]
    skipped_ready = result["skipped_ready"]
    skipped_running = result["skipped_running"]
    skipped_no_website = int(result.get("skipped_no_website") or 0)
    db.flush()
    return {
        "queued": len(queued),
        "skipped_ready": skipped_ready,
        "skipped_running": skipped_running,
        "skipped_no_website": skipped_no_website,
        "candidates": total,
        "scanned": len(names),
        "companies": queued[:40],
        "background": True,
        "message": (
            f"Queued company profiling for {len(queued)} "
            f"compan{'y' if len(queued) == 1 else 'ies'} "
            f"({skipped_ready} already profiled, {skipped_running} already running"
            f"{f', {skipped_no_website} missing website' if skipped_no_website else ''})."
            if queued
            else (
                "Nothing to profile — every matching company is already profiled, running, or on cooldown."
                if names
                else "No companies with a website matched this filter."
            )
        ),
    }


def enrich_companies_bulk(
    db: Session,
    *,
    q: str | None = None,
    filter: str | None = None,
    status: str | None = None,
    limit: int | None = None,
    force: bool = False,
    background: bool = True,
) -> dict:
    """Queue public-web profiling for many companies that still need it.

    When background=True (default), returns immediately and runs the scan/queue
    on a daemon thread so the admin UI stays responsive.
    """
    from backend.app.services import company_directory_service

    if not background:
        return _enrich_companies_bulk_work(
            db, q=q, filter=filter, status=status, limit=limit, force=force,
        )

    company_directory_service.begin_bulk_progress(
        message="Queuing companies for background profiling…",
    )

    def _run() -> None:
        from backend.app.core.database import SessionLocal

        try:
            with SessionLocal() as thread_db:
                result = _enrich_companies_bulk_work(
                    thread_db,
                    q=q,
                    filter=filter,
                    status=status,
                    limit=limit,
                    force=force,
                )
                thread_db.commit()
                if not result.get("queued"):
                    company_directory_service._set_bulk_progress(
                        status="completed",
                        message=result.get("message") or "Nothing to profile.",
                        finished_at=company_directory_service._now().isoformat(),
                    )
        except Exception as exc:
            logger.exception("Background bulk company profiling failed")
            company_directory_service._set_bulk_progress(
                status="failed",
                message=f"Bulk profiling failed to start: {exc}",
                finished_at=company_directory_service._now().isoformat(),
            )

    threading.Thread(target=_run, name="company-enrich-bulk", daemon=True).start()
    return {
        "queued": 0,
        "skipped_ready": 0,
        "skipped_running": 0,
        "skipped_no_website": 0,
        "candidates": 0,
        "scanned": 0,
        "companies": [],
        "background": True,
        "status": "queuing",
        "message": "Bulk profiling started in the background. Progress updates on this page.",
    }


def company_profiling_progress(db: Session) -> dict:
    from backend.app.services import company_directory_service

    return company_directory_service.profiling_progress(db)


def _verified_company_keys(db: Session) -> set[str]:
    """Keys for employers that already have an admin-verified career job source."""
    from backend.app.models import JobSource
    from backend.app.services.job_discovery import (
        company_key as _ai_key,
        company_source_verified,
        source_kind,
    )

    keys: set[str] = set()
    for row in db.scalars(
        select(JobSource).where(
            or_(JobSource.key.like("co-%"), func.lower(JobSource.name).like("% careers")),
        )
    ):
        if source_kind(row) != "company_career" or not company_source_verified(row):
            continue
        settings = row.settings or {}
        names = [
            _company_name_from_job_source(row.name or ""),
            str(settings.get("company_name") or "").strip(),
        ]
        for raw in names:
            if not raw:
                continue
            for candidate in {raw.strip().lower(), (_ai_key(raw) or "").strip()}:
                if candidate:
                    keys.add(candidate)
    return keys


def _backfill_profile_website_from_jobs(db: Session, profile: CompanyDirectoryProfile) -> bool:
    """Fill a blank profile website from Job.employer_website when available."""
    from backend.app.services import company_directory_service

    if str(profile.website or "").strip().lower().startswith(("http://", "https://")):
        return False
    key = profile.company_key
    sites: dict[str, int] = {}
    for website in db.scalars(
        select(Job.employer_website).where(
            or_(
                Job.company_key == key,
                func.lower(func.trim(Job.company)) == key,
            )
        ).limit(200)
    ):
        own = company_directory_service.own_site_from_url(website or "")
        if own:
            sites[own] = sites.get(own, 0) + 1
    if not sites:
        return False
    best = max(sites.items(), key=lambda item: item[1])[0]
    profile.website = best[:512]
    return True


def maintain_pending_companies(
    db: Session,
    *,
    purge_incomplete: bool = True,
    enrich: bool = True,
    enrich_limit: int = 500,
    force_enrich: bool = False,
) -> dict:
    """Pending-tab maintenance: backfill sites, drop incomplete directory rows, queue scrapes.

    - Incomplete = missing/junk company name OR missing website (after job-website backfill).
    - Verified career sources are never purged.
    - Enrichment only runs for remaining pending profiles that have a website.
    """
    from backend.app.services import company_ai_service, company_directory_service

    cap = max(1, min(int(enrich_limit or 500), 2000))
    verified = _verified_company_keys(db)
    profiles = list(db.scalars(select(CompanyDirectoryProfile)).all())

    scanned = 0
    backfilled = 0
    purged = 0
    purge_samples: list[str] = []
    enrich_names: list[str] = []

    for profile in profiles:
        scanned += 1
        key = (profile.company_key or "").strip().lower()
        ai_key = ""
        try:
            from backend.app.services.job_discovery import company_key as _ai_key

            ai_key = (_ai_key(profile.company_name or "") or "").strip()
        except Exception:
            ai_key = ""
        if key in verified or (ai_key and ai_key in verified):
            continue

        if _backfill_profile_website_from_jobs(db, profile):
            backfilled += 1

        name = (profile.company_name or "").strip()
        website = str(profile.website or "").strip()
        has_site = website.lower().startswith(("http://", "https://"))
        # Reject blank, board names, and Maps/SERP listicle titles (e.g. "Best IT companies in …").
        try:
            from backend.app.services.company_maps_scrape_service import _is_plausible_company_name

            has_name = _is_plausible_company_name(name) and company_ai_service.plausible_employer(name)
        except Exception:
            has_name = company_ai_service.plausible_employer(name) if name else False

        if purge_incomplete and (not has_name or not has_site):
            label = name or key or "(blank)"
            db.delete(profile)
            purged += 1
            if len(purge_samples) < 25:
                purge_samples.append(label[:120])
            continue

        if enrich and has_name and has_site and len(enrich_names) < cap:
            enrich_names.append(name)

    db.flush()

    queued: list[str] = []
    skipped_ready = 0
    skipped_running = 0
    if enrich and enrich_names:
        result = company_directory_service.schedule_enrichment_bulk(db, enrich_names, force=force_enrich)
        queued = result.get("queued") or []
        skipped_ready = int(result.get("skipped_ready") or 0)
        skipped_running = int(result.get("skipped_running") or 0)
        db.flush()

    message_parts = []
    if purge_incomplete:
        message_parts.append(
            f"Removed {purged} incomplete pending compan{'y' if purged == 1 else 'ies'} (missing name or website)."
        )
    if backfilled:
        message_parts.append(f"Backfilled websites for {backfilled} from job listings.")
    if enrich:
        message_parts.append(
            f"Queued full scrape/profile for {len(queued)} "
            f"(skipped {skipped_ready} already profiled, {skipped_running} already running)."
        )
    if not message_parts:
        message_parts.append("Nothing to do.")

    return {
        "scanned": scanned,
        "backfilled_websites": backfilled,
        "purged": purged,
        "purged_samples": purge_samples,
        "enrich_candidates": len(enrich_names),
        "enrich_queued": len(queued),
        "enrich_skipped_ready": skipped_ready,
        "enrich_skipped_running": skipped_running,
        "enrich_companies": queued[:40],
        "message": " ".join(message_parts),
    }


def list_logs(db: Session, params: PageParams, *, levels: list[str] | None = None, q: str | None = None) -> dict:
    stmt = (select(AutomationLog, User.email).join(User, User.id == AutomationLog.user_id)
            .order_by(AutomationLog.ts.desc(), AutomationLog.id))
    if levels:
        stmt = stmt.where(AutomationLog.level.in_(levels))
    if q and q.strip():
        stmt = stmt.where(func.lower(AutomationLog.message).like(_like(q), escape="\\"))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = [{"ts": _iso(log.ts), "level": log.level, "event": log.event, "message": log.message,
              "run_id": str(log.automation_job_id), "user_id": str(log.user_id), "user_email": email}
             for log, email in rows]
    return page_response(items, total, params)


def list_audit(db: Session, params: PageParams) -> dict:
    rows, total = paginate(db, select(AdminAction).order_by(AdminAction.created_at.desc(), AdminAction.id), params)
    items = [{"id": str(a.id), "created_at": _iso(a.created_at), "admin_email": a.admin_email, "action": a.action,
              "target": a.target, "target_user_id": str(a.target_user_id) if a.target_user_id else None,
              "details": a.details} for a in rows]
    return page_response(items, total, params)


# ----------------------------------------------------------------------------- workers
def celery_workers() -> dict:
    """Ping the Celery workers through the broker. Never raises: Redis may simply not be running."""
    try:
        import redis
        # Fail fast: Celery's own connection retries take several seconds when Redis is down.
        redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1).ping()
        from backend.app.worker import celery_app
        with celery_app.connection_for_read() as conn:
            replies = celery_app.control.ping(timeout=1.0, connection=conn) or []
        return {"broker": "ok", "workers": sorted(name for reply in replies for name in reply)}
    except Exception as exc:              # broker down, misconfigured, or celery missing
        logger.info("Celery ping failed: %s", type(exc).__name__)
        return {"broker": "unreachable", "workers": []}


def workers(db: Session, now: datetime | None = None) -> dict:
    now = now or _now()
    rows = db.execute(select(AgentDevice, User.email).join(User, User.id == AgentDevice.user_id)
                      .where(AgentDevice.token_hash.is_not(None), AgentDevice.revoked_at.is_(None))
                      .order_by(AgentDevice.last_seen_at.desc())).all()
    busy = {d for (d,) in db.execute(select(AutomationJob.device_id).where(
        AutomationJob.status.in_(ACTIVE_AUTOMATION_STATUSES), AutomationJob.device_id.is_not(None)))}
    devices = [{**agent_service.device_out(d, now), "user_id": str(d.user_id), "user_email": email,
                "running": d.id in busy} for d, email in rows]
    from backend.app.core.config import settings as app_settings

    return {
        "celery": celery_workers(),
        "devices": devices,
        "playwright": {
            "runtime_enabled": bool(app_settings.PLAYWRIGHT_RUNTIME_ENABLED),
            "browser_workers_enabled": bool(app_settings.BROWSER_WORKERS_ENABLED),
            "cdp_endpoint_configured": bool((app_settings.BROWSER_CDP_ENDPOINT or "").strip()),
            "allow_live_external_actions": bool(app_settings.ALLOW_LIVE_EXTERNAL_ACTIONS),
            "job_signup_automation_enabled": bool(app_settings.JOB_SIGNUP_AUTOMATION_ENABLED),
            "destination_integrations_enabled": bool(app_settings.DESTINATION_INTEGRATIONS_ENABLED),
            "pool_max_contexts": int(app_settings.BROWSER_POOL_MAX_CONTEXTS),
        },
    }


# ----------------------------------------------------------------------------- email
def settings_overview(db: Session) -> dict:
    from backend.app.services import platform_settings_service as ps

    unverified = db.scalar(select(func.count()).select_from(User).where(User.is_verified.is_(False)))
    view = ps.build_admin_view(db)
    view["unverified_users"] = unverified
    return view


def audit_settings(db: Session, admin: User, action: str, details: dict) -> None:
    _audit(db, admin, action, target_label="platform", **details)


def email_overview(db: Session) -> dict:
    unverified = db.scalar(select(func.count()).select_from(User).where(User.is_verified.is_(False)))
    return {**email_service.email_settings(db), "unverified_users": unverified}


def send_test_template(db: Session, admin: User, sender: email_service.EmailSender, kind: str, to: str) -> dict:
    from backend.app.core.platform_defaults import DEFAULT_EMAIL_TEMPLATES

    settings_now = email_service.email_settings(db)
    if kind not in (DEFAULT_EMAIL_TEMPLATES.get("auth") or {}):
        raise AppError("VALIDATION_ERROR", f"Unknown auth template: {kind}", 422)
    email = email_service.auth_template_test_email(db, kind, to)
    try:
        getattr(sender, "deliver", sender.send)(email)
    except Exception as exc:
        logger.warning("Test template %s to %s failed: %s", kind, to, type(exc).__name__)
        _audit(db, admin, "email.test_template", target_label=to, kind=kind, delivered=False)
        message = str(exc).strip() or "No details from the mail server."
        return {"delivered": False, "mode": settings_now["mode"], "error": f"{type(exc).__name__}: {message}"[:300]}
    _audit(db, admin, "email.test_template", target_label=to, kind=kind, delivered=True)
    return {"delivered": True, "mode": settings_now["mode"], "error": ""}


def broadcast_notifications(
    db: Session,
    admin: User,
    *,
    title: str,
    body: str,
    link: str,
    user_ids: list[uuid.UUID],
) -> dict:
    if link and (not link.startswith("/") or link.startswith("//") or "\\" in link):
        raise AppError("VALIDATION_ERROR", "Link must be an in-app path like /billing.", 422)
    if len(user_ids) > 500:
        raise AppError("VALIDATION_ERROR", "At most 500 users per broadcast.", 422)
    sent = 0
    for uid in user_ids:
        user = db.get(User, uid)
        if user is None or not user.is_active:
            continue
        notification_service.notify_event(
            db,
            uid,
            "admin_broadcast",
            link=link,
            title=title,
            body=body,
            variables={"title": title, "body": body},
        )
        sent += 1
    _audit(db, admin, "notifications.broadcast", target_label="users", count=sent, title=title[:120])
    db.flush()
    return {"sent": sent}


def send_test_email(db: Session, admin: User, sender: email_service.EmailSender, to: str) -> dict:
    """Send right away (not in the background) so the admin sees whether delivery worked."""
    settings_now = email_service.email_settings(db)
    email = email_service.sample_email(to, db)
    try:
        getattr(sender, "deliver", sender.send)(email)
    except Exception as exc:              # SMTP refused, timed out, bad credentials, ...
        logger.warning("Test email to %s failed: %s", to, type(exc).__name__)
        _audit(db, admin, "email.test", target_label=to, delivered=False)
        message = str(exc).strip() or "No details from the mail server."
        return {"delivered": False, "mode": settings_now["mode"], "error": f"{type(exc).__name__}: {message}"[:300]}
    _audit(db, admin, "email.test", target_label=to, delivered=True)
    return {"delivered": True, "mode": settings_now["mode"], "error": ""}


def mark_verified(db: Session, admin: User, user_id: uuid.UUID) -> dict:
    user = _get_user(db, user_id)
    if user.is_verified:
        raise AppError("ALREADY_VERIFIED", "This email address is already verified.", 409)
    user.is_verified = True
    auth_service.invalidate_verification_tokens(db, user.id)
    _audit(db, admin, "user.verify", user)
    db.flush()
    return user_detail(db, user.id)


def resend_verification(db: Session, admin: User, user_id: uuid.UUID) -> tuple[dict, str]:
    """Returns the user detail and a fresh token; the caller emails it."""
    user = _get_user(db, user_id)
    if user.is_verified:
        raise AppError("ALREADY_VERIFIED", "This email address is already verified.", 409)
    if not user.is_active:
        raise AppError("ACCOUNT_DISABLED", "Enable the account before sending it a verification email.", 409)
    token = auth_service.issue_verification_token(db, user)
    _audit(db, admin, "user.resend_verification", user)
    db.flush()
    return user_detail(db, user.id), token


# ----------------------------------------------------------------------------- plans
def _plan_kind(plan: Plan) -> str:
    kind = getattr(plan, "kind", None)
    if kind is None:
        return PLAN_LIMITS.get(plan.code, {}).get("kind", PlanKind.PERSONAL.value)
    return kind.value if hasattr(kind, "value") else str(kind)


def _plan_admin_out(db: Session, plan: Plan, now: datetime) -> dict:
    defaults = PLAN_LIMITS.get(plan.code, {})
    limits = {**defaults, **(plan.limits or {})}
    kind = _plan_kind(plan)
    from backend.app.core.plans import (
        ADVANCE_PERCENT, APPLICATIONS_UNLIMITED, GST_PERCENT, LIVE_INTERVIEWS_UNLIMITED,
        MOCK_INTERVIEWS_UNLIMITED, RESUMES_UNLIMITED,
    )
    from backend.app.services.usage_service import resume_limit_of

    resumes = resume_limit_of(limits)
    apps = int(limits.get("applications_per_month") or 0)
    mocks = int(limits.get("mock_interviews_per_month") or 0)
    live = int(limits.get("live_interviews") or LIVE_INTERVIEWS_UNLIMITED)
    out_limits = {
        "applications_per_month": apps,
        "applications_unlimited": apps >= APPLICATIONS_UNLIMITED,
        "mock_interviews_per_month": mocks,
        "mock_interviews_unlimited": mocks >= MOCK_INTERVIEWS_UNLIMITED,
        "resumes": resumes,
        "resumes_unlimited": resumes >= RESUMES_UNLIMITED,
        "live_interviews": live,
        "live_interviews_unlimited": live >= LIVE_INTERVIEWS_UNLIMITED,
        "gst_percent": int(limits.get("gst_percent") or GST_PERCENT),
        "advance_percent": int(limits.get("advance_percent") or ADVANCE_PERCENT),
    }
    if kind == PlanKind.INSTITUTE.value:
        out_limits["seats"] = int(limits.get("seats") or 0)
        out_limits["white_label"] = bool(limits.get("white_label"))
        out_limits["white_label_setup_cents"] = int(limits.get("white_label_setup_cents") or 0)
        out_limits["campus_saas"] = bool(limits.get("campus_saas"))
        if limits.get("campus_tier"):
            out_limits["campus_tier"] = str(limits.get("campus_tier"))
        modules = limits.get("modules")
        if isinstance(modules, list):
            out_limits["modules"] = [str(m) for m in modules]
        for key in (
            "locations_max", "staff_seats_max", "courses_max", "tests_max",
            "certs_per_year_max", "blog_posts_max", "social_accounts_max",
            "ai_gens_per_month_max", "storage_mb_max",
        ):
            if key in limits and limits[key] is not None:
                try:
                    out_limits[key] = int(limits[key])
                except (TypeError, ValueError):
                    pass
    subscribers = db.scalar(select(func.count()).select_from(Subscription)
                            .where(Subscription.plan_id == plan.id, *_entitled_filter(now)))
    return {**billing_service.plan_out(plan), "kind": kind, "is_active": plan.is_active, "sort_order": plan.sort_order,
            "limits": out_limits, "provider_plan_id": plan.provider_plan_id, "subscribers": subscribers}


def list_plans(db: Session) -> list[dict]:
    billing_service.seed_plans(db)
    # Seed may touch ORM rows in this session (legacy catalogue sync). Expire so the
    # response always reflects committed DB values — admin price edits must not look reverted.
    db.expire_all()
    now = _now()
    return [_plan_admin_out(db, p, now) for p in db.scalars(select(Plan).order_by(Plan.sort_order, Plan.price_cents))]


def _validate_plan_pricing(code: str, price_cents: int, *, is_active: bool) -> None:
    if code == FREE_PLAN:
        if price_cents != 0:
            raise AppError("INVALID_PRICE", "The Free plan must stay free.", 422)
        if not is_active:
            raise AppError("CANNOT_DISABLE_FREE", "The Free plan can't be switched off; everyone falls back to it.", 422)
    elif price_cents > 0 and price_cents < MIN_PAID_PRICE:
        raise AppError("INVALID_PRICE", f"A paid plan must cost at least {MIN_PAID_PRICE / 100:.2f}.", 422)


def create_plan(db: Session, admin: User, provider: PaymentProvider, *, code: str, name: str, kind: str,
                price_cents: int, applications_per_month: int, mock_interviews_per_month: int, is_active: bool,
                sort_order: int, seats: int | None = None, resumes_per_month: int | None = None,
                white_label: bool | None = None, white_label_setup_cents: int | None = None, **_extra) -> dict:
    from backend.app.models.enums import PlanKind

    billing_service.seed_plans(db)
    code = code.strip().lower()
    if code == FREE_PLAN:
        raise AppError("RESERVED_CODE", "The code 'free' is reserved for the default plan.", 422)
    if db.scalar(select(Plan).where(Plan.code == code)):
        raise AppError("PLAN_EXISTS", "A plan with that code already exists.", 409)
    _validate_plan_pricing(code, price_cents, is_active=is_active)
    plan_kind = PlanKind.INSTITUTE if kind == PlanKind.INSTITUTE.value else PlanKind.PERSONAL

    from backend.app.core.plans import (
        ADVANCE_PERCENT, APPLICATIONS_UNLIMITED, GST_PERCENT, LIVE_INTERVIEWS_UNLIMITED,
        MOCK_INTERVIEWS_UNLIMITED, RESUMES_UNLIMITED,
    )

    resumes = resumes_per_month if resumes_per_month is not None else RESUMES_UNLIMITED
    limits = {
        "applications_per_month": applications_per_month if applications_per_month > 0 else APPLICATIONS_UNLIMITED,
        "mock_interviews_per_month": mock_interviews_per_month if mock_interviews_per_month > 0 else MOCK_INTERVIEWS_UNLIMITED,
        "resumes": resumes if resumes > 0 else RESUMES_UNLIMITED,
        "live_interviews": LIVE_INTERVIEWS_UNLIMITED,
        "gst_percent": GST_PERCENT,
        "advance_percent": ADVANCE_PERCENT,
    }
    if plan_kind == PlanKind.INSTITUTE:
        seat_count = int(seats if seats is not None else 1)
        if seat_count < 1:
            raise AppError("VALIDATION_ERROR", "Institute plans need at least one seat.", 422)
        limits["seats"] = seat_count
        limits["white_label"] = True if white_label is None else bool(white_label)
        limits["white_label_setup_cents"] = int(white_label_setup_cents or 0)
    plan = Plan(
        code=code,
        name=name.strip(),
        kind=plan_kind,
        price_cents=price_cents,
        currency="INR",
        interval="month",
        limits=limits,
        is_active=is_active,
        sort_order=sort_order,
    )
    db.add(plan)
    db.flush()
    if price_cents > 0 and provider.name != "null":
        plan.provider_plan_id = provider.create_plan(plan)
    db.flush()
    out = _plan_admin_out(db, plan, _now())
    _audit(db, admin, "plan.create", target_label=f"plan:{code}", code=code, kind=plan_kind.value, price_cents=price_cents)
    return out


def delete_plan(db: Session, admin: User, code: str) -> dict:
    billing_service.seed_plans(db)
    if code == FREE_PLAN:
        raise AppError("CANNOT_DELETE_FREE", "The Free plan can't be deleted.", 422)
    plan = db.scalar(select(Plan).where(Plan.code == code))
    if plan is None:
        raise AppError("PLAN_NOT_FOUND", "That plan doesn't exist.", 404)
    in_use = db.scalar(select(func.count()).select_from(Subscription).where(Subscription.plan_id == plan.id))
    if in_use:
        raise AppError(
            "PLAN_IN_USE",
            "This plan has subscription history. Hide it instead of deleting.",
            409,
        )
    db.delete(plan)
    db.flush()
    _audit(db, admin, "plan.delete", target_label=f"plan:{code}", code=code)
    return {"deleted": code}


_CAMPUS_CAP_KEYS = (
    "locations_max", "staff_seats_max", "courses_max", "tests_max",
    "certs_per_year_max", "blog_posts_max", "social_accounts_max",
    "ai_gens_per_month_max", "storage_mb_max",
)


def update_plan(db: Session, admin: User, provider: PaymentProvider, code: str, *, name: str, price_cents: int,
                applications_per_month: int, mock_interviews_per_month: int, is_active: bool, sort_order: int,
                seats: int | None = None, resumes_per_month: int | None = None,
                white_label: bool | None = None, white_label_setup_cents: int | None = None,
                locations_max: int | None = None, staff_seats_max: int | None = None,
                courses_max: int | None = None, tests_max: int | None = None,
                certs_per_year_max: int | None = None, blog_posts_max: int | None = None,
                social_accounts_max: int | None = None, ai_gens_per_month_max: int | None = None,
                storage_mb_max: int | None = None) -> dict:
    billing_service.seed_plans(db)
    db.expire_all()
    plan = db.scalar(select(Plan).where(Plan.code == code))
    if plan is None:
        raise AppError("PLAN_NOT_FOUND", "That plan doesn't exist.", 404)
    _validate_plan_pricing(code, price_cents, is_active=is_active)

    before = _plan_admin_out(db, plan, _now())
    price_changed = price_cents != plan.price_cents
    plan.name, plan.price_cents, plan.is_active, plan.sort_order = name.strip(), price_cents, is_active, sort_order

    from backend.app.core.plans import (
        ADVANCE_PERCENT, GST_PERCENT, LIVE_INTERVIEWS_UNLIMITED,
    )

    prev = dict(plan.limits or {})
    next_limits = {
        "applications_per_month": applications_per_month,
        "mock_interviews_per_month": mock_interviews_per_month,
        "resumes": resumes_per_month if resumes_per_month is not None else before["limits"]["resumes"],
        "live_interviews": int(prev.get("live_interviews") or LIVE_INTERVIEWS_UNLIMITED),
        "gst_percent": int(prev.get("gst_percent") or GST_PERCENT),
        "advance_percent": int(prev.get("advance_percent") or ADVANCE_PERCENT),
    }
    if _plan_kind(plan) == PlanKind.INSTITUTE.value:
        seeded = PLAN_LIMITS.get(code, {})
        is_saas = bool(prev.get("campus_saas") or seeded.get("campus_saas"))
        existing = prev.get("seats")
        if existing is None:
            existing = seeded.get("seats", 1)
        next_limits["seats"] = int(seats if seats is not None else existing)
        if not is_saas and next_limits["seats"] < 1:
            raise AppError("VALIDATION_ERROR", "Institute plans need at least one seat.", 422)
        next_limits["white_label"] = bool(prev.get("white_label", True)) if white_label is None else bool(white_label)
        setup_cents = white_label_setup_cents
        if setup_cents is None:
            setup_cents = prev.get("white_label_setup_cents") or 0
        next_limits["white_label_setup_cents"] = int(setup_cents)
        # Preserve Campus OS SaaS markers + modules; allow cap overrides from admin.
        if is_saas:
            next_limits["campus_saas"] = True
            next_limits["campus_tier"] = str(prev.get("campus_tier") or seeded.get("campus_tier") or "")
            modules = prev.get("modules") or seeded.get("modules")
            if isinstance(modules, list):
                next_limits["modules"] = list(modules)
            cap_overrides = {
                "locations_max": locations_max,
                "staff_seats_max": staff_seats_max,
                "courses_max": courses_max,
                "tests_max": tests_max,
                "certs_per_year_max": certs_per_year_max,
                "blog_posts_max": blog_posts_max,
                "social_accounts_max": social_accounts_max,
                "ai_gens_per_month_max": ai_gens_per_month_max,
                "storage_mb_max": storage_mb_max,
            }
            for key in _CAMPUS_CAP_KEYS:
                if cap_overrides.get(key) is not None:
                    next_limits[key] = int(cap_overrides[key])
                elif key in prev and prev[key] is not None:
                    next_limits[key] = int(prev[key])
                elif key in seeded and seeded[key] is not None:
                    next_limits[key] = int(seeded[key])
    plan.limits = next_limits
    if price_changed and code != FREE_PLAN and provider.name != "null":
        # Razorpay plans can't change price: new subscribers get a new plan; existing ones keep theirs.
        plan.provider_plan_id = provider.create_plan(plan)
    db.flush()
    after = _plan_admin_out(db, plan, _now())
    changed = {k: [before[k], after[k]] for k in ("name", "price_cents", "limits", "is_active", "sort_order",
                                                  "provider_plan_id") if before[k] != after[k]}
    if changed:
        _audit(db, admin, "plan.update", target_label=f"plan:{code}", **changed)
    return after
