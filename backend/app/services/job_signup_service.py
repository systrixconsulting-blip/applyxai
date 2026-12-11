"""Enqueue and run automated job-board account creation for candidates."""

from __future__ import annotations

import logging
import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

logger = logging.getLogger("applyxai.job_signup")

from backend.app.core.errors import AppError
from backend.app.models import JobSiteSignupJob, User, UserProfile
from backend.app.services import (
    gmail_vault_service,
    job_login_service,
    job_signup_browser,
    job_signup_otp,
    job_signup_playbooks,
    mailbox_service,
    notification_service,
    support_service,
)
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret
from backend.app.services.staff_service import assert_candidate_assignment

OPEN_STATUSES = ("queued", "running", "waiting_email_otp", "waiting_sms_otp")
TERMINAL = ("succeeded", "needs_agent", "failed")
OTP_TTL_MINUTES = 10
MAX_OTP_ATTEMPTS = 3
_PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def generate_strong_password(length: int = 20) -> str:
    """Unique strong password for one board account. Never log the return value."""
    length = max(16, min(int(length), 48))
    # Ensure character class coverage.
    picks = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%^&*()-_=+"),
    ]
    picks += [secrets.choice(_PASSWORD_ALPHABET) for _ in range(length - len(picks))]
    # Fisher–Yates via secrets
    for i in range(len(picks) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        picks[i], picks[j] = picks[j], picks[i]
    return "".join(picks)


def _site_name(db: Session, site_key: str) -> str:
    for key, name in job_login_service._approved_sites(db):
        if key == site_key:
            return name
    return site_key


def job_out(job: JobSiteSignupJob, *, site_name: str = "") -> dict:
    return {
        "id": str(job.id),
        "site_key": job.site_key,
        "site_name": site_name or job.site_key,
        "status": job.status,
        "step": job.step or "",
        "error_summary": job.error_summary or "",
        "expires_at": job.expires_at,
        "updated_at": job.updated_at,
        "created_at": job.created_at,
    }


def list_jobs(db: Session, candidate_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(
        select(JobSiteSignupJob)
        .where(JobSiteSignupJob.candidate_user_id == candidate_id)
        .order_by(JobSiteSignupJob.created_at.desc())
        .limit(100)
    ).all()
    names = dict(job_login_service._approved_sites(db))
    return [job_out(r, site_name=names.get(r.site_key, r.site_key)) for r in rows]


def latest_open_by_site(db: Session, candidate_id: uuid.UUID) -> dict[str, JobSiteSignupJob]:
    rows = db.scalars(
        select(JobSiteSignupJob).where(
            JobSiteSignupJob.candidate_user_id == candidate_id,
            JobSiteSignupJob.status.in_(OPEN_STATUSES),
        )
    ).all()
    return {r.site_key: r for r in rows}


def _wipe_temp_secret(job: JobSiteSignupJob) -> None:
    job.password_ciphertext = ""


def _alert_agent(db: Session, job: JobSiteSignupJob, *, title: str, body: str) -> None:
    link = f"/internal/candidates/{job.candidate_user_id}?tab=logins"
    targets: list[uuid.UUID] = []
    if job.staff_user_id:
        targets.append(job.staff_user_id)
    for agent in support_service.assigned_agents(db, job.candidate_user_id):
        if agent.id not in targets:
            targets.append(agent.id)
    for uid in targets:
        notification_service.notify(
            db,
            uid,
            "job_signup_needs_agent",
            title,
            body[:500],
            link,
        )


def _ledger_for_signup(db: Session, job: JobSiteSignupJob):
    from backend.app.services import ai_workforce_ledger as ledger

    return ledger.find_active(
        db,
        candidate_user_id=job.candidate_user_id,
        action_kind="portal_registration",
        resource_key=job.site_key,
    )


def _fail(db: Session, job: JobSiteSignupJob, *, status: str, step: str, error: str, save_untested: bool = False) -> JobSiteSignupJob:
    from backend.app.services import ai_workforce_ledger as ledger

    job.status = status
    job.step = step
    job.error_summary = (error or "")[:500]
    job.finished_at = _now()
    claim = _ledger_for_signup(db, job)
    if claim is not None and claim.status == "claimed":
        if status in {"failed", "needs_agent"} and "uncertain" in (error or "").lower():
            ledger.mark_needs_reconcile(db, claim, fencing_token=claim.fencing_token, reason=error[:300])
        else:
            ledger.cancel(db, claim, fencing_token=claim.fencing_token, reason=f"signup_{status}:{step}")
    if save_untested and job.username and job.password_ciphertext:
        try:
            password = decrypt_secret(job.password_ciphertext)
            job_login_service._save(
                db,
                job.candidate_user_id,
                site_key=job.site_key,
                site_name="",
                username=job.username,
                password=password,
                added_by="system",
            )
        except Exception:  # noqa: BLE001
            pass
        finally:
            password = ""  # type: ignore
    _wipe_temp_secret(job)
    db.commit()
    _alert_agent(
        db,
        job,
        title=f"Signup needs you · {_site_name(db, job.site_key)}",
        body=f"Step: {step}. {error}"[:500],
    )
    db.commit()
    return job


def _succeed(db: Session, job: JobSiteSignupJob, *, password: str) -> JobSiteSignupJob:
    from backend.app.services import ai_workforce_ledger as ledger

    claim = _ledger_for_signup(db, job)
    if claim is not None and claim.status == "claimed":
        ledger.complete(db, claim, fencing_token=claim.fencing_token, evidence={"signup_job_id": str(job.id), "status": "succeeded"})
    job_login_service._save(
        db,
        job.candidate_user_id,
        site_key=job.site_key,
        site_name="",
        username=job.username,
        password=password,
        added_by="system",
    )
    # Best-effort connection test.
    try:
        from backend.app.services import job_login_test_service

        url = job_login_test_service.login_url_for(job.site_key, job_login_service._home_url(job.site_key))
        status, message = job_login_test_service.sign_in(url, job.username, password)
        row = job_login_service._rows(db, job.candidate_user_id).get(job.site_key)
        if row is not None:
            row.test_status = status
            row.test_error = "" if status == "connected" else (message or "")[:255]
            row.tested_at = _now()
    except Exception:  # noqa: BLE001
        pass
    job.status = "succeeded"
    job.step = "done"
    job.error_summary = ""
    job.finished_at = _now()
    _wipe_temp_secret(job)
    db.commit()
    # After vault is populated, fill the board account from Master Profile.
    try:
        from backend.app.services import job_site_profile_fill_service

        job_site_profile_fill_service.enqueue_fill(db, job.candidate_user_id, job.site_key)
        db.commit()
    except Exception:  # noqa: BLE001
        logger.exception("post-signup profile fill enqueue failed for %s", job.site_key)
    return job


def _candidate_profile(db: Session, candidate_id: uuid.UUID) -> tuple[User, str, str, str]:
    user = db.get(User, candidate_id)
    if user is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == candidate_id))
    full_name = f"{user.first_name} {user.last_name}".strip() or (user.email or "").split("@")[0]
    phone = (profile.phone if profile is not None else "") or ""
    gmail = gmail_vault_service.status(db, candidate_id)
    email = (gmail.get("address") or user.email or "").strip()
    return user, full_name, email, phone


def enqueue(
    db: Session,
    agent: User,
    candidate_id: uuid.UUID,
    site_key: str,
) -> dict:
    """Create a signup job and run the first automation pass immediately."""
    from backend.app.core.external_actions import assert_signup_automation_allowed

    assert_signup_automation_allowed()
    assert_candidate_assignment(db, agent.id, candidate_id)
    key = job_login_service.ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    playbook = job_signup_playbooks.playbook_for(key)
    if playbook is None:
        raise AppError("VALIDATION_ERROR", "No signup playbook for this job source.", 422)

    # Already connected → nothing to do.
    existing = job_login_service._rows(db, candidate_id).get(key)
    if existing is not None and existing.test_status == "connected":
        raise AppError("ALREADY_CONNECTED", "This site login is already connected.", 409)

    open_job = db.scalar(
        select(JobSiteSignupJob).where(
            JobSiteSignupJob.candidate_user_id == candidate_id,
            JobSiteSignupJob.site_key == key,
            JobSiteSignupJob.status.in_(OPEN_STATUSES),
        )
    )
    if open_job is not None:
        return job_out(open_job, site_name=_site_name(db, key))

    if playbook.assisted_only:
        job = JobSiteSignupJob(
            candidate_user_id=candidate_id,
            site_key=key,
            status="needs_agent",
            step="assisted_only",
            error_summary="This board requires the Internal Agent to create the account manually.",
            staff_user_id=agent.id,
            finished_at=_now(),
        )
        db.add(job)
        db.commit()
        _alert_agent(
            db,
            job,
            title=f"Manual signup required · {_site_name(db, key)}",
            body="Open Create account, register for the candidate, then save and test the login.",
        )
        db.commit()
        return job_out(job, site_name=_site_name(db, key))

    user, full_name, email, phone = _candidate_profile(db, candidate_id)
    if not email:
        raise AppError("VALIDATION_ERROR", "Candidate needs an email (dedicated Gmail preferred).", 422)

    # Shared ledger: STANDARD signup cannot race workforce portal registration for the same site.
    from backend.app.services import ai_workforce_ledger as ledger

    claim = ledger.claim(
        db,
        candidate_user_id=candidate_id,
        action_kind="portal_registration",
        resource_key=key,
        idempotency_key=f"standard-signup:{candidate_id}:{key}",
        owner_system="STANDARD",
        owner_ref=f"staff:{agent.id}",
        evidence={"site_key": key, "path": "job_signup_service.enqueue"},
    )

    password = generate_strong_password()
    job = JobSiteSignupJob(
        candidate_user_id=candidate_id,
        site_key=key,
        status="queued",
        step="queued",
        username=email,
        password_ciphertext=encrypt_secret(password),
        staff_user_id=agent.id,
        expires_at=_now() + timedelta(minutes=OTP_TTL_MINUTES),
    )
    db.add(job)
    db.flush()
    detail = dict(claim.evidence_json or {})
    detail["signup_job_id"] = str(job.id)
    claim.evidence_json = detail
    claim.owner_ref = str(job.id)[:255]
    db.commit()
    db.refresh(job)
    return job_out(run_job(db, job.id), site_name=_site_name(db, key))


def run_job(db: Session, job_id: uuid.UUID) -> JobSiteSignupJob:
    job = db.get(JobSiteSignupJob, job_id)
    if job is None:
        raise AppError("NOT_FOUND", "Signup job not found.", 404)
    if job.status in TERMINAL:
        return job

    playbook = job_signup_playbooks.playbook_for(job.site_key)
    if playbook is None:
        return _fail(db, job, status="failed", step="playbook", error="Signup playbook missing.")

    job.status = "running"
    job.step = "fill_form"
    db.commit()

    _user, full_name, email, phone = _candidate_profile(db, job.candidate_user_id)
    job.username = email or job.username
    password = decrypt_secret(job.password_ciphertext) if job.password_ciphertext else ""
    if not password:
        password = generate_strong_password()
        job.password_ciphertext = encrypt_secret(password)
        db.commit()

    result = job_signup_browser.sign_up(
        playbook,
        full_name=full_name,
        email=job.username,
        phone=phone,
        password=password,
    )

    if result.outcome == "filled":
        return _succeed(db, job, password=password)

    if result.outcome == "needs_email_otp":
        if not gmail_vault_service.status(db, job.candidate_user_id).get("configured"):
            return _fail(
                db, job, status="needs_agent", step="email_otp",
                error="Email OTP required but dedicated Gmail is not configured.",
                save_untested=True,
            )
        job.status = "waiting_email_otp"
        job.step = "email_otp"
        job.error_summary = result.detail[:500]
        job.expires_at = _now() + timedelta(minutes=OTP_TTL_MINUTES)
        db.commit()
        # Try an immediate poll; otherwise leave waiting for a later poll/resume.
        return poll_email_otp(db, job.id)

    if result.outcome == "needs_sms_otp":
        return _ask_sms_otp(db, job, detail=result.detail)

    if result.outcome == "exists":
        return _fail(
            db, job, status="needs_agent", step="exists",
            error=result.detail or "Account may already exist — agent should sign in or reset.",
        )

    if result.outcome == "captcha":
        # One optional solver attempt (admin 2Captcha/CapSolver); otherwise honest agent handoff.
        try:
            from backend.app.services import captcha_solver_service

            site_key = ""
            page_url = ""
            if isinstance(result.detail, str) and "sitekey=" in result.detail.lower():
                # Playbooks may append sitekey=...; otherwise solver cannot run.
                for part in result.detail.split():
                    if part.lower().startswith("sitekey="):
                        site_key = part.split("=", 1)[-1].strip()
            playbook = job_signup_playbooks.playbook_for(job.site_key)
            page_url = (playbook.signup_url if playbook else "") or ""
            token = captcha_solver_service.try_solve_recaptcha_v2(
                db, site_key=site_key, page_url=page_url,
            ) if site_key and page_url else None
            if token:
                job.error_summary = "Captcha solver returned a token; agent should retry submit."[:500]
                # Token is not persisted (security). Signal retry via needs_agent with hint.
                return _fail(
                    db, job, status="needs_agent", step="captcha_solver_token",
                    error="Captcha token obtained — Internal Agent should resume signup in the browser session.",
                    save_untested=True,
                )
        except Exception:  # noqa: BLE001
            pass
        return _fail(db, job, status="needs_agent", step="captcha", error=result.detail or "Captcha blocked signup.")

    return _fail(
        db, job, status="needs_agent" if result.outcome == "blocked" else "failed",
        step=result.outcome,
        error=result.detail or "Signup could not finish automatically.",
        save_untested=result.outcome == "blocked",
    )


def _ask_sms_otp(db: Session, job: JobSiteSignupJob, *, detail: str) -> JobSiteSignupJob:
    job.status = "waiting_sms_otp"
    job.step = "sms_otp"
    job.error_summary = (detail or "Waiting for SMS OTP from the candidate.")[:500]
    job.expires_at = _now() + timedelta(minutes=OTP_TTL_MINUTES)
    db.commit()

    site = _site_name(db, job.site_key)
    body = (
        f"{site} sent a one-time code to your phone for account signup. "
        f"Reply in this chat with the {6}-digit OTP only. It expires in {OTP_TTL_MINUTES} minutes."
    )
    staff = db.get(User, job.staff_user_id) if job.staff_user_id else None
    if staff is None:
        agents = support_service.assigned_agents(db, job.candidate_user_id)
        staff = agents[0] if agents else None
    if staff is None:
        return _fail(db, job, status="needs_agent", step="sms_otp", error="No assigned agent to request SMS OTP.", save_untested=True)

    posted = support_service.post_agent_message(
        db,
        staff,
        job.candidate_user_id,
        body,
        extra_meta={
            "signup_otp_request": {
                "job_id": str(job.id),
                "site_key": job.site_key,
                "status": "open",
                "channel": "sms",
            }
        },
    )
    try:
        job.chat_message_id = uuid.UUID(str(posted["message"]["id"]))
    except Exception:  # noqa: BLE001
        job.chat_message_id = None
    db.commit()
    return job


def poll_email_otp(db: Session, job_id: uuid.UUID) -> JobSiteSignupJob:
    job = db.get(JobSiteSignupJob, job_id)
    if job is None:
        raise AppError("NOT_FOUND", "Signup job not found.", 404)
    if job.status != "waiting_email_otp":
        return job
    if job.expires_at and job.expires_at < _now():
        return _fail(db, job, status="needs_agent", step="email_otp_timeout", error="Email OTP timed out.", save_untested=True)

    playbook = job_signup_playbooks.playbook_for(job.site_key)
    if playbook is None:
        return _fail(db, job, status="failed", step="playbook", error="Signup playbook missing.")

    try:
        listing = mailbox_service.list_messages(db, job.candidate_user_id, folder="inbox", page=1, q="")
    except AppError as exc:
        return _fail(db, job, status="needs_agent", step="mailbox", error=str(exc.message)[:400], save_untested=True)

    items = listing.get("items") if isinstance(listing, dict) else listing
    messages: list[dict] = []
    for summary in (items or [])[:15]:
        if not isinstance(summary, dict):
            continue
        mid = str(summary.get("uid") or summary.get("id") or "")
        if not mid:
            messages.append(summary)
            continue
        try:
            detail = mailbox_service.get_message(db, job.candidate_user_id, mid)
            if isinstance(detail, dict):
                # Normalize body key for the OTP extractor.
                detail = {**detail, "body_text": detail.get("body") or ""}
                messages.append(detail)
            else:
                messages.append(summary)
        except Exception:  # noqa: BLE001
            messages.append(summary)

    code = job_signup_otp.pick_otp_from_messages(job.site_key, messages)
    if not code:
        # Still waiting — leave status as waiting_email_otp.
        job.step = "email_otp_waiting"
        db.commit()
        return job

    return _complete_with_otp(db, job, playbook=playbook, code=code)


def _complete_with_otp(db: Session, job: JobSiteSignupJob, *, playbook, code: str) -> JobSiteSignupJob:
    job.otp_attempts = int(job.otp_attempts or 0) + 1
    if job.otp_attempts > MAX_OTP_ATTEMPTS:
        return _fail(db, job, status="needs_agent", step="otp_attempts", error="Too many OTP attempts.", save_untested=True)

    password = decrypt_secret(job.password_ciphertext) if job.password_ciphertext else ""
    result = job_signup_browser.submit_otp_on_signup_page(playbook, code=code)
    # Drop code from local scope ASAP
    code = ""  # noqa: F841

    if result.outcome == "filled":
        if not password:
            return _fail(db, job, status="needs_agent", step="password_missing", error="Password lost before vault save.")
        return _succeed(db, job, password=password)

    if result.outcome in {"blocked", "captcha"}:
        return _fail(
            db, job, status="needs_agent", step="otp_resume",
            error=result.detail or "OTP could not be completed automatically.",
            save_untested=True,
        )

    job.error_summary = (result.detail or "OTP not accepted.")[:500]
    db.commit()
    if job.status == "waiting_sms_otp":
        return job
    return _fail(db, job, status="needs_agent", step="otp_rejected", error=job.error_summary, save_untested=True)


def resume_with_sms_otp(db: Session, candidate: User, *, job_id: uuid.UUID, code: str) -> JobSiteSignupJob:
    """Candidate-supplied SMS OTP from chat. Code is not stored."""
    digits = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(digits) < 4 or len(digits) > 8:
        raise AppError("VALIDATION_ERROR", "Enter the OTP digits from your SMS.", 422)

    job = db.get(JobSiteSignupJob, job_id)
    if job is None or job.candidate_user_id != candidate.id:
        raise AppError("NOT_FOUND", "Signup job not found.", 404)
    if job.status != "waiting_sms_otp":
        raise AppError("INVALID_STATE", "This signup is not waiting for an SMS OTP.", 409)
    if job.expires_at and job.expires_at < _now():
        return _fail(db, job, status="needs_agent", step="sms_otp_timeout", error="SMS OTP timed out.", save_untested=True)

    playbook = job_signup_playbooks.playbook_for(job.site_key)
    if playbook is None:
        return _fail(db, job, status="failed", step="playbook", error="Signup playbook missing.")

    # Mark chat request consumed if we can find it.
    if job.chat_message_id:
        from backend.app.models import SupportMessage

        msg = db.get(SupportMessage, job.chat_message_id)
        if msg is not None and isinstance(msg.meta, dict):
            req = dict(msg.meta.get("signup_otp_request") or {})
            if req:
                msg.meta = {**msg.meta, "signup_otp_request": {**req, "status": "consumed"}}

    return _complete_with_otp(db, job, playbook=playbook, code=digits)


def expire_stale(db: Session) -> int:
    """Mark timed-out waiting jobs as needs_agent and alert staff."""
    now = _now()
    rows = db.scalars(
        select(JobSiteSignupJob).where(
            JobSiteSignupJob.status.in_(("waiting_email_otp", "waiting_sms_otp")),
            JobSiteSignupJob.expires_at.is_not(None),
            JobSiteSignupJob.expires_at < now,
        )
    ).all()
    count = 0
    for job in rows:
        _fail(
            db, job, status="needs_agent",
            step=f"{job.status}_timeout",
            error="Signup OTP timed out.",
            save_untested=True,
        )
        count += 1
    return count


def retry(db: Session, agent: User, candidate_id: uuid.UUID, site_key: str) -> dict:
    assert_candidate_assignment(db, agent.id, candidate_id)
    key = job_login_service.ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    open_job = db.scalar(
        select(JobSiteSignupJob).where(
            JobSiteSignupJob.candidate_user_id == candidate_id,
            JobSiteSignupJob.site_key == key,
            JobSiteSignupJob.status.in_(OPEN_STATUSES),
        )
    )
    if open_job is not None:
        if open_job.status == "waiting_email_otp":
            return job_out(poll_email_otp(db, open_job.id), site_name=_site_name(db, key))
        raise AppError("IN_PROGRESS", "A signup job is already in progress for this site.", 409)
    # Close prior needs_agent/failed is fine — enqueue creates a new job.
    return enqueue(db, agent, candidate_id, key)


def attach_jobs_to_logins(db: Session, candidate_id: uuid.UUID, items: list[dict]) -> list[dict]:
    open_map = latest_open_by_site(db, candidate_id)
    # Also attach latest terminal job per site for banners.
    latest = db.scalars(
        select(JobSiteSignupJob)
        .where(JobSiteSignupJob.candidate_user_id == candidate_id)
        .order_by(JobSiteSignupJob.created_at.desc())
        .limit(200)
    ).all()
    latest_by_site: dict[str, JobSiteSignupJob] = {}
    for row in latest:
        latest_by_site.setdefault(row.site_key, row)
    names = dict(job_login_service._approved_sites(db))
    out = []
    for item in items:
        key = item.get("site_key") or ""
        job = open_map.get(key) or latest_by_site.get(key)
        cloned = dict(item)
        cloned["signup_job"] = job_out(job, site_name=names.get(key, key)) if job else None
        out.append(cloned)
    return out
