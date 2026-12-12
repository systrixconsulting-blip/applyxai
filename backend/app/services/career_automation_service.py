"""Server-side career automation orchestrator (no desktop apply).

Triggered when an Internal Agent verifies a job brief. Advances durable steps via Celery tick:
search → match/apply queue → signup/mail/browser apply → OTP/captcha waits.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from backend.app.core.errors import AppError
from backend.app.models.career_automation import CareerWorkflow, CareerWorkflowStep
from backend.app.models.job_brief import JobBrief
from backend.app.models.job_site_signup import JobSiteSignupJob
from backend.app.models.user import User

logger = logging.getLogger("applyxai.career_automation")

ACTIVE = frozenset({"queued", "running", "waiting_sms_otp", "waiting_email_otp", "waiting_captcha_human", "paused"})
TERMINAL = frozenset({"done", "failed", "cancelled", "needs_agent"})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_day(now: datetime | None = None) -> str:
    now = now or _now()
    return now.astimezone(timezone.utc).strftime("%Y-%m-%d")


def ensure_daily_apply_window(wf: CareerWorkflow, *, now: datetime | None = None) -> None:
    """Reset applied_count once per UTC day so the daily cap can refill."""
    day = _utc_day(now)
    meta = dict(wf.meta or {})
    if meta.get("apply_day") == day:
        return
    wf.applied_count = 0
    meta["apply_day"] = day
    wf.meta = meta
    flag_modified(wf, "meta")


def _eligible_for_daily_cycle(db: Session, wf: CareerWorkflow) -> bool:
    from backend.app.services import job_brief_service

    if wf.paused:
        return False
    if job_brief_service.candidate_hired(db, wf.candidate_user_id):
        return False
    brief = db.get(JobBrief, wf.brief_id) if wf.brief_id else job_brief_service.get_brief(db, wf.candidate_user_id)
    if brief is None:
        return False
    if brief.agent_paused or brief.status != "verified" or brief.verified_version != brief.version:
        return False
    from backend.app.services import availability_service

    if availability_service.is_away(db, wf.candidate_user_id):
        return False
    return bool(job_brief_service.auto_apply_active(brief, db) or brief.role_titles)


def workflow_out(wf: CareerWorkflow, steps: list[CareerWorkflowStep] | None = None) -> dict:
    return {
        "id": str(wf.id),
        "candidate_user_id": str(wf.candidate_user_id),
        "brief_id": str(wf.brief_id) if wf.brief_id else None,
        "status": wf.status,
        "daily_cap": wf.daily_cap,
        "applied_count": wf.applied_count,
        "paused": bool(wf.paused),
        "last_error": wf.last_error or "",
        "created_at": wf.created_at.isoformat() if wf.created_at else None,
        "updated_at": wf.updated_at.isoformat() if wf.updated_at else None,
        "steps": [
            {
                "id": str(s.id),
                "kind": s.kind,
                "status": s.status,
                "seq": s.seq,
                "job_id": str(s.job_id) if s.job_id else None,
                "error": s.error or "",
                "signup_job_id": str(s.signup_job_id) if s.signup_job_id else None,
                "preparation_id": str(s.preparation_id) if s.preparation_id else None,
                "execution_request_id": str(s.execution_request_id) if s.execution_request_id else None,
            }
            for s in (steps or [])
        ],
    }


def active_workflow(db: Session, candidate_id: uuid.UUID) -> CareerWorkflow | None:
    return db.scalar(
        select(CareerWorkflow)
        .where(
            CareerWorkflow.candidate_user_id == candidate_id,
            CareerWorkflow.status.in_(tuple(ACTIVE)),
        )
        .order_by(CareerWorkflow.created_at.desc())
    )


def list_steps(db: Session, workflow_id: uuid.UUID) -> list[CareerWorkflowStep]:
    return list(
        db.scalars(
            select(CareerWorkflowStep)
            .where(CareerWorkflowStep.workflow_id == workflow_id)
            .order_by(CareerWorkflowStep.seq.asc(), CareerWorkflowStep.created_at.asc())
        ).all()
    )


def start_from_brief_verify(
    db: Session,
    *,
    brief: JobBrief,
    staff: User,
    background=None,
) -> CareerWorkflow:
    """Create (or reuse) a career workflow after brief verification and enqueue search."""
    existing = active_workflow(db, brief.user_id)
    if existing is not None:
        if existing.paused:
            existing.paused = False
            existing.status = "running"
        return existing

    wf = CareerWorkflow(
        candidate_user_id=brief.user_id,
        brief_id=brief.id,
        status="queued",
        daily_cap=int(brief.daily_cap or 100),
        started_by_user_id=staff.id,
        meta={"trigger": "brief_verify", "brief_version": brief.version},
    )
    db.add(wf)
    db.flush()
    step = CareerWorkflowStep(
        workflow_id=wf.id,
        kind="search",
        status="queued",
        seq=0,
        detail={"staff_id": str(staff.id)},
    )
    db.add(step)
    db.flush()
    wf.status = "running"
    # Search is started by job_brief_service.approve_and_run (verify / start_for_candidate).
    # Celery tick advances match → apply steps afterward.
    _ = background  # reserved for future async enqueue without double-starting search
    return wf


def start_for_candidate(db: Session, *, candidate: User, actor: User, background=None) -> CareerWorkflow:
    """Candidate or admin starts server automation (replaces desktop start_run)."""
    from backend.app.services import job_brief_service

    brief = job_brief_service.get_brief(db, candidate.id)
    if brief is None or brief.status != "verified" or brief.verified_version != brief.version:
        raise AppError(
            "BRIEF_NOT_VERIFIED",
            "An Internal Agent must verify your job brief before automation can run.",
            409,
        )
    if brief.agent_paused:
        raise AppError("BRIEF_PAUSED", "Automatic applying is paused. Ask your agent to resume it.", 409)
    from backend.app.services import availability_service

    if availability_service.is_away(db, candidate.id):
        raise AppError(
            "CANDIDATE_AWAY",
            "You are marked Away. Switch to Available in Settings to resume automatic applying.",
            409,
        )
    return start_from_brief_verify(db, brief=brief, staff=actor, background=background)


def pause_workflow(db: Session, workflow_id: uuid.UUID, *, actor: User | None = None) -> CareerWorkflow:
    wf = db.get(CareerWorkflow, workflow_id)
    if wf is None:
        raise AppError("NOT_FOUND", "Workflow not found.", 404)
    wf.paused = True
    wf.status = "paused"
    return wf


def resume_workflow(db: Session, workflow_id: uuid.UUID, *, actor: User | None = None) -> CareerWorkflow:
    wf = db.get(CareerWorkflow, workflow_id)
    if wf is None:
        raise AppError("NOT_FOUND", "Workflow not found.", 404)
    wf.paused = False
    if wf.status == "paused":
        wf.status = "running"
    return wf


def stop_workflow(db: Session, workflow_id: uuid.UUID, *, reason: str = "") -> CareerWorkflow:
    wf = db.get(CareerWorkflow, workflow_id)
    if wf is None:
        raise AppError("NOT_FOUND", "Workflow not found.", 404)
    wf.status = "cancelled"
    wf.paused = True
    wf.last_error = (reason or "Stopped")[:500]
    for step in list_steps(db, wf.id):
        if step.status in ACTIVE:
            step.status = "cancelled"
    return wf


def _add_step(
    db: Session,
    wf: CareerWorkflow,
    *,
    kind: str,
    seq: int,
    job_id: uuid.UUID | None = None,
    detail: dict | None = None,
) -> CareerWorkflowStep:
    step = CareerWorkflowStep(
        workflow_id=wf.id,
        kind=kind,
        status="queued",
        seq=seq,
        job_id=job_id,
        detail=detail or {},
    )
    db.add(step)
    db.flush()
    return step


def _next_seq(db: Session, workflow_id: uuid.UUID) -> int:
    steps = list_steps(db, workflow_id)
    return (max((s.seq for s in steps), default=-1) + 1)


def _url_host(url: str) -> str:
    from urllib.parse import urlparse

    text = (url or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    try:
        host = (urlparse(text).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return ""
    return host[4:] if host.startswith("www.") else host


def _hosts_match_or_subdomain(apply_host: str, board_host: str) -> bool:
    """True when apply URL is on the board domain (or a subdomain of it)."""
    if not apply_host or not board_host:
        return False
    return apply_host == board_host or apply_host.endswith("." + board_host)


def _apply_target_is_off_board(db: Session, job, site_key: str) -> bool:
    """True when the job's apply URL points off the discovery board (employer/ATS form)."""
    from backend.app.services import job_login_service

    board_home = job_login_service._home_url(site_key) or ""
    board_host = _url_host(board_home)
    if not board_host:
        return False
    for raw in (getattr(job, "application_url", None), getattr(job, "job_url", None)):
        host = _url_host(str(raw or ""))
        if not host:
            continue
        if host.startswith("mailto"):
            continue
        if not _hosts_match_or_subdomain(host, board_host):
            return True
    return False


def _enqueue_kind_for_job(db: Session, candidate_id: uuid.UUID, job) -> tuple[str, str]:
    """Return (step_kind, site_key) for the next career apply-path step.

    Signup / profile_fill only when an on-board account is actually required.
    Guest employer/ATS forms and mail apply go straight to apply_*.
    """
    from backend.app.services import (
        job_brief_service,
        job_login_service,
        job_site_profile_fill_service,
        pipeline_service,
    )
    from backend.app.services.job_login_service import SIGNUP_URLS

    site_key = (getattr(job, "platform", None) or getattr(job, "source", None) or "").strip().lower()
    site_key = job_login_service.ALIASES.get(site_key, site_key)

    if pipeline_service.is_email_apply(job):
        return "apply_mail", site_key

    board_needed = False
    try:
        board_needed = bool(job_brief_service._board_login_required(db, job))
    except Exception:  # noqa: BLE001
        board_needed = site_key in SIGNUP_URLS

    if not board_needed:
        return "apply_browser", site_key

    # Off-board guest / employer form: skip board signup when ATS does not require an account.
    if _apply_target_is_off_board(db, job, site_key):
        try:
            portal_needs_account = bool(job_brief_service._portal_requires_account(db, job))
        except Exception:  # noqa: BLE001
            portal_needs_account = False
        if not portal_needs_account:
            return "apply_browser", site_key

    # On-board apply (or ATS that requires an account on the board path).
    if site_key in SIGNUP_URLS:
        vault = job_login_service._rows(db, candidate_id).get(site_key)
        if vault is None:
            return "signup", site_key
        gate = job_site_profile_fill_service.apply_gate_blocks(db, candidate_id, site_key)
        if gate:
            return "profile_fill", site_key

    return "apply_browser", site_key


def enqueue_apply_for_job(
    db: Session,
    wf: CareerWorkflow,
    *,
    job_id: uuid.UUID,
    staff_id: uuid.UUID | None = None,
) -> CareerWorkflowStep | None:
    if wf.applied_count >= wf.daily_cap:
        return None
    existing = db.scalar(
        select(CareerWorkflowStep).where(
            CareerWorkflowStep.workflow_id == wf.id,
            CareerWorkflowStep.job_id == job_id,
            CareerWorkflowStep.kind.in_(("apply_browser", "apply_mail", "signup", "profile_fill")),
            CareerWorkflowStep.status.in_(tuple(ACTIVE | {"done"})),
        )
    )
    if existing is not None:
        return existing
    from backend.app.models.job import Job

    job = db.get(Job, job_id)
    if job is None:
        return None
    kind, site_key = _enqueue_kind_for_job(db, wf.candidate_user_id, job)
    detail = {"staff_id": str(staff_id) if staff_id else "", "site_key": site_key}
    return _add_step(
        db, wf, kind=kind, seq=_next_seq(db, wf.id), job_id=job_id, detail=detail,
    )


def tick(db: Session, *, limit: int = 25) -> dict:
    """Advance due career workflow steps. Safe to run from Celery beat every minute."""
    from backend.app.services import job_brief_service

    processed = 0
    workflows = list(
        db.scalars(
            select(CareerWorkflow)
            .where(
                CareerWorkflow.paused.is_(False),
                CareerWorkflow.status.in_(
                    ("queued", "running", "waiting_sms_otp", "waiting_email_otp", "waiting_captcha_human", "done")
                ),
            )
            .order_by(CareerWorkflow.updated_at.asc())
            .limit(50)
        ).all()
    )
    for wf in workflows:
        if wf.paused:
            continue
        if job_brief_service.candidate_hired(db, wf.candidate_user_id):
            brief = db.get(JobBrief, wf.brief_id) if wf.brief_id else None
            if brief is not None:
                job_brief_service.stop_automation_for_hire(db, brief, staff_id=wf.started_by_user_id)
            wf.paused = True
            wf.status = "done"
            wf.last_error = "Stopped: offer accepted"
            db.commit()
            continue
        ensure_daily_apply_window(wf)
        steps = list_steps(db, wf.id)
        # Resume wait steps first.
        for step in steps:
            if step.status == "waiting_sms_otp":
                _poll_sms_wait(db, wf, step)
                processed += 1
            elif step.status == "waiting_email_otp":
                _poll_email_wait(db, wf, step)
                processed += 1
        # Process one queued step per workflow per tick.
        queued = next((s for s in steps if s.status == "queued"), None)
        if queued is None:
            if all(s.status in TERMINAL for s in steps) and steps:
                # Daily continue: if still eligible and last search was before today, queue a new search.
                if _eligible_for_daily_cycle(db, wf) and _needs_new_daily_search(db, wf):
                    staff_id = str(wf.started_by_user_id) if wf.started_by_user_id else ""
                    _add_step(db, wf, kind="search", seq=_next_seq(db, wf.id), detail={"staff_id": staff_id})
                    wf.status = "running"
                    wf.last_error = ""
                    db.commit()
                    processed += 1
                elif wf.status not in TERMINAL:
                    wf.status = "done"
                    db.commit()
            continue
        if processed >= limit:
            break
        try:
            _run_step(db, wf, queued)
        except Exception as exc:  # noqa: BLE001
            logger.exception("career step failed workflow=%s step=%s", wf.id, queued.id)
            queued.status = "failed"
            queued.error = str(exc)[:500]
            wf.last_error = queued.error
        processed += 1
        db.commit()
    return {"processed": processed, "workflows": len(workflows)}


def _needs_new_daily_search(db: Session, wf: CareerWorkflow) -> bool:
    """True when the candidate's last search was before today's UTC day (or never)."""
    from backend.app.models import JobSearchRun

    day = _utc_day()
    meta = dict(wf.meta or {})
    if meta.get("last_daily_search_day") == day:
        return False
    latest = db.scalar(
        select(JobSearchRun)
        .where(JobSearchRun.user_id == wf.candidate_user_id)
        .order_by(JobSearchRun.created_at.desc())
        .limit(1)
    )
    if latest is None or latest.created_at is None:
        return True
    created = latest.created_at if latest.created_at.tzinfo else latest.created_at.replace(tzinfo=timezone.utc)
    return created.astimezone(timezone.utc).strftime("%Y-%m-%d") != day


def _run_step(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    step.status = "running"
    db.flush()
    if step.kind == "search":
        _step_search(db, wf, step)
    elif step.kind == "match":
        _step_match(db, wf, step)
    elif step.kind == "profile_fill":
        _step_profile_fill(db, wf, step)
    elif step.kind in {"apply_browser", "apply_mail", "signup", "resume"}:
        _step_apply(db, wf, step)
    else:
        step.status = "failed"
        step.error = f"Unknown step kind: {step.kind}"


def _step_search(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    from backend.app.services import job_brief_service

    ensure_daily_apply_window(wf)
    staff_id = (step.detail or {}).get("staff_id") or (str(wf.started_by_user_id) if wf.started_by_user_id else "")
    staff = db.get(User, uuid.UUID(staff_id)) if staff_id else None
    if staff is None and wf.started_by_user_id:
        staff = db.get(User, wf.started_by_user_id)
    if staff is None:
        step.status = "needs_agent"
        step.error = "No staff actor to run search."
        wf.status = "needs_agent"
        return
    if job_brief_service.candidate_hired(db, wf.candidate_user_id):
        brief = db.get(JobBrief, wf.brief_id) if wf.brief_id else None
        if brief is not None:
            job_brief_service.stop_automation_for_hire(db, brief, staff_id=staff.id)
        step.status = "cancelled"
        step.error = "Stopped: offer accepted"
        wf.status = "done"
        wf.paused = True
        return
    # Catalogue match first; boards fill via interval discovery.
    try:
        job_brief_service.approve_and_run(db, staff, wf.candidate_user_id, background=None, scrape_boards=False)
    except AppError as exc:
        if exc.code not in {"BRIEF_INCOMPLETE"}:
            # May already be running — continue to match harvest.
            logger.info("search step note: %s", exc.message)
        else:
            step.status = "failed"
            step.error = exc.message[:500]
            return
    meta = dict(wf.meta or {})
    meta["last_daily_search_day"] = _utc_day()
    wf.meta = meta
    flag_modified(wf, "meta")
    step.status = "done"
    _add_step(db, wf, kind="match", seq=_next_seq(db, wf.id), detail={"staff_id": str(staff.id)})


def _step_match(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    """Harvest recent matched jobs from the brief search path and enqueue apply steps."""
    from backend.app.models.job import Job
    from backend.app.models.discovery import JobMatch
    from backend.app.services import availability_service, job_brief_service

    if availability_service.is_away(db, wf.candidate_user_id):
        step.status = "cancelled"
        step.error = "Candidate is away"
        return

    brief = db.get(JobBrief, wf.brief_id) if wf.brief_id else job_brief_service.get_brief(db, wf.candidate_user_id)
    staff_id = (step.detail or {}).get("staff_id")
    staff_uuid = uuid.UUID(staff_id) if staff_id else wf.started_by_user_id

    matches = list(
        db.scalars(
            select(JobMatch)
            .where(JobMatch.user_id == wf.candidate_user_id)
            .order_by(JobMatch.created_at.desc())
            .limit(max(5, wf.daily_cap))
        ).all()
    )
    # Fallback: recent jobs if matches table empty for this user.
    job_ids: list[uuid.UUID] = []
    for m in matches:
        jid = getattr(m, "job_id", None)
        if jid and jid not in job_ids:
            job_ids.append(jid)
    if not job_ids:
        recent = list(db.scalars(select(Job).order_by(Job.created_at.desc()).limit(wf.daily_cap)).all())
        job_ids = [j.id for j in recent]

    enqueued = 0
    for jid in job_ids:
        if wf.applied_count + enqueued >= wf.daily_cap:
            break
        if enqueue_apply_for_job(db, wf, job_id=jid, staff_id=staff_uuid):
            enqueued += 1
    step.status = "done"
    step.detail = {**(step.detail or {}), "enqueued": enqueued, "brief_min_score": getattr(brief, "min_score", None)}
    if enqueued == 0 and not any(s.kind.startswith("apply") for s in list_steps(db, wf.id)):
        # Keep workflow running; later ticks / searches may find jobs.
        wf.status = "running"


def _step_profile_fill(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    from backend.app.services import job_site_profile_fill_service

    site_key = (step.detail or {}).get("site_key") or ""
    if not site_key:
        step.status = "failed"
        step.error = "Missing site_key for profile fill"
        return
    try:
        result = job_site_profile_fill_service.run_fill(db, wf.candidate_user_id, site_key)
    except AppError as exc:
        step.status = "failed"
        step.error = exc.message[:500]
        return
    step.detail = {**(step.detail or {}), "completion": result}
    status = result.get("status") or ""
    if status == "completed":
        step.status = "done"
        wf.status = "running"
        # Chain apply after successful fill for the same job.
        if step.job_id:
            staff_id = (step.detail or {}).get("staff_id")
            staff_uuid = uuid.UUID(staff_id) if staff_id else wf.started_by_user_id
            enqueue_apply_for_job(db, wf, job_id=step.job_id, staff_id=staff_uuid)
        return
    if status == "paused":
        intervention = result.get("intervention_type") or ""
        if intervention == "otp":
            step.status = "waiting_sms_otp"
            wf.status = "waiting_sms_otp"
        elif intervention == "captcha":
            step.status = "waiting_captcha_human"
            wf.status = "waiting_captcha_human"
        else:
            step.status = "needs_agent"
            wf.status = "needs_agent"
        step.error = (result.get("last_error") or intervention or "paused")[:500]
        return
    step.status = "needs_agent" if status == "needs_agent" else "failed"
    step.error = (result.get("last_error") or status or "profile fill failed")[:500]
    if step.status == "needs_agent":
        wf.status = "needs_agent"


def _step_apply(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    from backend.app.models.job import Job
    from backend.app.services import availability_service, job_brief_service, job_login_service, job_signup_service, pipeline_service
    from backend.app.services.job_login_service import SIGNUP_URLS

    if availability_service.is_away(db, wf.candidate_user_id):
        step.status = "cancelled"
        step.error = "Candidate is away"
        return
    if step.job_id is None and step.kind != "signup":
        step.status = "failed"
        step.error = "Missing job_id"
        return
    if wf.applied_count >= wf.daily_cap:
        step.status = "cancelled"
        step.error = "Daily apply cap reached"
        return

    user = db.get(User, wf.candidate_user_id)
    brief = db.get(JobBrief, wf.brief_id) if wf.brief_id else job_brief_service.get_brief(db, wf.candidate_user_id)
    job = db.get(Job, step.job_id) if step.job_id else None
    staff_id = (step.detail or {}).get("staff_id")
    staff = db.get(User, uuid.UUID(staff_id)) if staff_id else None
    if staff is None and wf.started_by_user_id:
        staff = db.get(User, wf.started_by_user_id)

    if step.kind == "signup":
        if user is None or staff is None:
            step.status = "needs_agent"
            step.error = "Missing user or staff for signup."
            wf.status = "needs_agent"
            return
        site_key = (step.detail or {}).get("site_key") or (getattr(job, "platform", None) or "")
        site_key = job_login_service.ALIASES.get(str(site_key).strip().lower(), str(site_key).strip().lower())
        if site_key not in SIGNUP_URLS:
            step.status = "failed"
            step.error = f"No signup playbook for {site_key or 'unknown'}"
            return
        try:
            signup = job_signup_service.enqueue(db, staff, user.id, site_key)
        except AppError as exc:
            step.status = "failed"
            step.error = exc.message[:500]
            return
        if not isinstance(signup, dict):
            step.status = "failed"
            step.error = "Signup enqueue returned unexpected payload"
            return
        sid = signup.get("id")
        if sid:
            step.signup_job_id = uuid.UUID(str(sid))
        st = signup.get("status") or ""
        if st == "succeeded":
            step.status = "done"
            _add_step(
                db, wf, kind="profile_fill", seq=_next_seq(db, wf.id), job_id=step.job_id,
                detail={**(step.detail or {}), "site_key": site_key},
            )
            return
        if st == "waiting_sms_otp":
            step.status = "waiting_sms_otp"
            wf.status = "waiting_sms_otp"
            return
        if st == "waiting_email_otp":
            step.status = "waiting_email_otp"
            wf.status = "waiting_email_otp"
            return
        if st in {"needs_agent", "failed"}:
            step.status = "needs_agent"
            step.error = (signup.get("error_summary") or st)[:500]
            wf.status = "needs_agent"
            return
        # queued/running — leave as running; OTP waits update status on later ticks
        step.status = "running"
        step.detail = {**(step.detail or {}), "signup": signup}
        return

    if user is None or brief is None or job is None or staff is None:
        step.status = "needs_agent"
        step.error = "Missing user, brief, job, or staff for apply."
        wf.status = "needs_agent"
        return

    # Gate: only divert browser apply when on-board account/fill is still required.
    if step.kind == "apply_browser":
        needed_kind, site_key = _enqueue_kind_for_job(db, user.id, job)
        step.detail = {**(step.detail or {}), "site_key": site_key}
        if needed_kind in {"signup", "profile_fill"}:
            _add_step(
                db, wf, kind=needed_kind, seq=_next_seq(db, wf.id), job_id=step.job_id,
                detail={**(step.detail or {}), "site_key": site_key},
            )
            step.status = "cancelled"
            step.error = f"Deferred: {needed_kind} required before apply."
            return

    if step.kind == "apply_mail" or pipeline_service.is_email_apply(job):
        outcome, reason, prep_id = job_brief_service._auto_apply_one(db, user, staff, brief, job)
        step.preparation_id = prep_id
        if outcome in {"applied", "mailed", "prepared", "already_in_progress"}:
            step.status = "done"
            if outcome in {"applied", "mailed"}:
                wf.applied_count += 1
        elif outcome == "needs_input":
            step.status = "needs_agent"
            step.error = reason[:500]
        else:
            step.status = "failed"
            step.error = reason[:500]
        return

    outcome, reason, prep_id = job_brief_service._auto_apply_one(db, user, staff, brief, job)
    step.preparation_id = prep_id
    step.detail = {**(step.detail or {}), "outcome": outcome, "reason": reason}

    # Detect signup OTP waits for this candidate.
    waiting = db.scalar(
        select(JobSiteSignupJob).where(
            JobSiteSignupJob.candidate_user_id == user.id,
            JobSiteSignupJob.status.in_(("waiting_sms_otp", "waiting_email_otp")),
        ).order_by(JobSiteSignupJob.created_at.desc())
    )
    if waiting is not None:
        step.signup_job_id = waiting.id
        if waiting.status == "waiting_sms_otp":
            step.status = "waiting_sms_otp"
            wf.status = "waiting_sms_otp"
            return
        if waiting.status == "waiting_email_otp":
            step.status = "waiting_email_otp"
            wf.status = "waiting_email_otp"
            return

    if outcome in {"applied", "prepared", "already_in_progress", "mailed"}:
        step.status = "done"
        if outcome == "applied":
            wf.applied_count += 1
        wf.status = "running"
    elif outcome == "needs_input":
        step.status = "needs_agent"
        step.error = reason[:500]
        wf.status = "needs_agent"
    else:
        # Captcha / agent handoff language
        if "captcha" in (reason or "").lower():
            step.status = "waiting_captcha_human"
            step.error = reason[:500]
            wf.status = "waiting_captcha_human"
        else:
            step.status = "failed" if outcome == "failed" else "needs_agent"
            step.error = reason[:500]
            if step.status == "needs_agent":
                wf.status = "needs_agent"


def _after_signup_success(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep, site_key: str) -> None:
    step.status = "done"
    wf.status = "running"
    _add_step(
        db, wf, kind="profile_fill", seq=_next_seq(db, wf.id), job_id=step.job_id,
        detail={**(step.detail or {}), "site_key": site_key},
    )


def _poll_sms_wait(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    if not step.signup_job_id:
        step.status = "needs_agent"
        return
    job = db.get(JobSiteSignupJob, step.signup_job_id)
    if job is None:
        step.status = "failed"
        step.error = "Signup job missing"
        return
    if job.status == "succeeded":
        _after_signup_success(db, wf, step, job.site_key)
    elif job.status in {"failed", "needs_agent"}:
        step.status = "needs_agent"
        step.error = (job.error_summary or "Signup needs agent")[:500]
        wf.status = "needs_agent"
    # else still waiting


def _poll_email_wait(db: Session, wf: CareerWorkflow, step: CareerWorkflowStep) -> None:
    from backend.app.services import job_signup_service

    if not step.signup_job_id:
        step.status = "needs_agent"
        return
    job = db.get(JobSiteSignupJob, step.signup_job_id)
    if job is None:
        step.status = "failed"
        return
    if job.status == "waiting_email_otp":
        try:
            job_signup_service.poll_email_otp(db, job.id)
            job = db.get(JobSiteSignupJob, step.signup_job_id)
        except Exception:  # noqa: BLE001
            logger.info("email otp poll failed for signup %s", step.signup_job_id)
    if job and job.status == "succeeded":
        _after_signup_success(db, wf, step, job.site_key)
    elif job and job.status in {"failed", "needs_agent"}:
        step.status = "needs_agent"
        step.error = (job.error_summary or "Email OTP needs agent")[:500]
        wf.status = "needs_agent"


def candidate_overview(db: Session, candidate_id: uuid.UUID) -> dict:
    wf = active_workflow(db, candidate_id)
    if wf is None:
        latest = db.scalar(
            select(CareerWorkflow)
            .where(CareerWorkflow.candidate_user_id == candidate_id)
            .order_by(CareerWorkflow.created_at.desc())
        )
        if latest is None:
            return {"workflow": None, "server_apply": True}
        return {"workflow": workflow_out(latest, list_steps(db, latest.id)), "server_apply": True}
    return {"workflow": workflow_out(wf, list_steps(db, wf.id)), "server_apply": True}
