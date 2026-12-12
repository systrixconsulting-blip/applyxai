"""Job-search journey.

Candidate: master profile -> custom questions -> job brief (exact requirement posting) -> submit.
Internal agent: cross-check the brief, ask for clarification in chat, verify it, then run the search.
Standing consent: with the candidate's one-time consent, every match at or above the minimum score is prepared,
approved, authorized and queued automatically. Editing the brief ends the consent.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import (
    Application, ApplicationPreparation, CandidateJobDismissal, CandidateOffer, EmployerPortal, Job, JobBrief,
    JobMatch, JobSearchRun, JobSource, SearchConfig, User, UserProfile,
)
from backend.app.models.enums import ApplicationStatus
from backend.app.schemas.job_brief import JobBriefIn
from backend.app.services import (
    company_names, job_match, job_verification_service, master_profile_service, preferences_service, support_service,
)
from backend.app.services.notification_service import notify
from backend.app.services.staff_service import assert_candidate_assignment

logger = logging.getLogger("applyxai.job_brief")

PROFILE_MIN_PERCENT = 90
ENGINE_VERSION = "brief-1"
HISTORY_LIMIT = 50

STANDING_CONSENT = (
    "I allow my assigned Internal Agent to search for jobs that match this job brief. For each job that scores at or "
    "above my minimum score, ApplyXAI may prepare a tailored resume and application package from my stored profile "
    "and submit it for me. I can revoke this at any time, and editing the brief ends it."
)

CONTENT_FIELDS = (
    "role_titles", "must_have_skills", "nice_to_have_skills", "locations", "work_settings", "job_types",
    "experience_levels", "industries", "companies_include", "companies_exclude", "sources", "experience_min",
    "experience_max", "salary_min", "salary_max", "salary_currency", "notice_period_days", "description",
)

_WEIGHTS = {
    "title": 25, "must_have": 30, "nice_to_have": 5, "location": 15, "work_setting": 5, "job_type": 5,
    "experience": 10, "salary": 5,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _history(brief: JobBrief, event: str, by: str, note: str = "") -> None:
    rows = list(brief.history or [])
    rows.append({"at": _now().isoformat(), "event": event, "by": by, "note": note[:300]})
    brief.history = rows[-HISTORY_LIMIT:]
    flag_modified(brief, "history")


def get_brief(db: Session, user_id: uuid.UUID) -> JobBrief | None:
    return db.scalar(select(JobBrief).where(JobBrief.user_id == user_id))


def approval_ref(db: Session, user_id: uuid.UUID) -> str:
    """Reference to the candidate's sent job brief, or "" when they have not sent the current version.
    Sending the brief to the agent is the candidate's approval for the agent to review application packages for jobs that
    match it. It does not authorise submitting an application: that stays a separate, recorded authorization."""
    brief = get_brief(db, user_id)
    if brief is None or brief.status not in {"submitted", "clarification", "verified"}:
        return ""
    if brief.submitted_version != brief.version:
        return ""
    return f"brief:{brief.id}:v{brief.version}"


def ensure_brief(db: Session, user: User) -> JobBrief:
    brief = get_brief(db, user.id)
    if brief is None:
        brief = JobBrief(user_id=user.id, sources=["catalogue"], history=[])
        db.add(brief)
        db.flush()
    return brief


# ------------------------------------------------------------------ journey state


def profile_status(db: Session, user: User) -> dict:
    master = master_profile_service.master_profile_payload(db, user)
    completion = master.get("completion") or {}
    percent = int(completion.get("percent") or 0)
    return {
        "percent": percent,
        "required": PROFILE_MIN_PERCENT,
        "done": percent >= PROFILE_MIN_PERCENT,
        "missing": completion.get("missing") or [],
    }


def questions_status(db: Session, user: User) -> dict:
    from backend.app.services import custom_questions_service

    items = custom_questions_service.list_custom_questions(db, user)["items"]
    placeholders = custom_questions_service._PLACEHOLDER_ANSWERS
    unanswered = [row for row in items if str(row.get("answer") or "").strip().lower() in placeholders]
    prefs = preferences_service._application_row(db, user)
    pending = preferences_service._public_pending(prefs.pending_form_questions or [])
    return {
        "total": len(items),
        "answered": len(items) - len(unanswered),
        "unanswered": [str(row.get("pattern") or "")[:200] for row in unanswered][:20],
        "unanswered_count": len(unanswered),
        "pending_count": len(pending),
        "complete": not unanswered and not pending,
    }


def _missing_for_submit(brief: JobBrief) -> list[str]:
    missing = []
    if not brief.role_titles:
        missing.append("At least one role title")
    if not brief.must_have_skills:
        missing.append("At least one must-have skill")
    if not brief.locations and "Remote" not in (brief.work_settings or []):
        missing.append("A location, or Remote as the work setting")
    if not brief.sources:
        missing.append("At least one job source")
    return missing


def consent_active(brief: JobBrief) -> bool:
    return bool(
        brief.auto_apply_enabled and brief.consented_at is not None and brief.consent_revoked_at is None
        and brief.consent_version == brief.version
    )


def auto_apply_active(brief: JobBrief, db: Session | None = None) -> bool:
    """No separate candidate approval or standing-consent gate is required once the brief is verified."""
    if not (
        brief.status == "verified"
        and brief.verified_version == brief.version
        and not brief.agent_paused
        and brief.consent_revoked_at is None
    ):
        return False
    from sqlalchemy.orm import object_session

    from backend.app.services import availability_service

    session = db or object_session(brief)
    if session is not None and availability_service.is_away(session, brief.user_id):
        return False
    return True


def public_brief(brief: JobBrief | None) -> dict | None:
    if brief is None:
        return None
    data = {f: getattr(brief, f) for f in CONTENT_FIELDS}
    data.update({
        "id": brief.id,
        "status": brief.status,
        "version": brief.version,
        "questions_confirmed": brief.questions_confirmed_at is not None,
        "auto_apply_enabled": consent_active(brief),
        "min_score": brief.min_score,
        "daily_cap": brief.daily_cap,
        "consented_at": brief.consented_at,
        "consent_revoked_at": brief.consent_revoked_at,
        "agent_paused": brief.agent_paused,
        "auto_apply_active": auto_apply_active(brief),
        "submitted_at": brief.submitted_at,
        "verified_at": brief.verified_at,
        "verified": brief.status == "verified" and brief.verified_version == brief.version,
        "review_note": brief.review_note,
        "last_search_at": brief.last_search_at,
        "missing": _missing_for_submit(brief),
        "history": list(brief.history or [])[-10:],
    })
    return data


def public_run(row: JobSearchRun, *, include_internal: bool = False) -> dict:
    data = {
        "id": row.id,
        "created_at": row.created_at,
        "status": row.status,
        "auto_apply": row.auto_apply,
        "sources": row.sources or [],
        "brief_version": row.brief_version,
        "scanned": row.scanned,
        "jobs_found": row.jobs_found or 0,
        "companies_found": row.companies_found or 0,
        "source_stats": row.source_stats or [],
        "matched": row.matched,
        "prepared": row.prepared,
        "applied": row.applied,
        "skipped": row.skipped,
        "desktop_run_id": row.desktop_run_id,
        "results": row.results or [],
        "notes": row.notes or [],
    }
    if include_internal:
        data["staff_user_id"] = row.staff_user_id
    return data


def recent_runs(db: Session, user_id: uuid.UUID, limit: int = 5) -> list[JobSearchRun]:
    stmt = select(JobSearchRun).where(JobSearchRun.user_id == user_id).order_by(JobSearchRun.created_at.desc())
    if limit and limit > 0:
        stmt = stmt.limit(limit)
    return list(db.scalars(stmt).all())


def runs_total(db: Session, user_id: uuid.UUID) -> int:
    return int(
        db.scalar(select(func.count()).select_from(JobSearchRun).where(JobSearchRun.user_id == user_id)) or 0
    )


def journey(db: Session, user: User) -> dict:
    brief = get_brief(db, user.id)
    profile = profile_status(db, user)
    questions = questions_status(db, user)
    confirmed = brief is not None and brief.questions_confirmed_at is not None
    submitted = brief is not None and brief.status in {"submitted", "clarification", "verified"}
    verified = brief is not None and brief.status == "verified" and brief.verified_version == brief.version
    searched = brief is not None and brief.last_search_at is not None
    agents = support_service.agent_names(db, user.id)
    done = [profile["done"], confirmed and profile["done"], submitted, verified, searched]
    steps = []
    blocked = False
    current = None
    for index, (key, title) in enumerate((
        ("profile", "Complete your master profile"),
        ("questions", "Answer your custom questions"),
        ("brief", "Post your job requirement"),
        ("verification", "Agent cross-check"),
        ("search", "Agent job search and applying"),
    )):
        locked = blocked
        if not done[index] and not blocked and current is None:
            current = key
        steps.append({"key": key, "title": title, "done": done[index] and not locked, "locked": locked})
        if not done[index]:
            blocked = True
    # The job requirement is never locked: the candidate can write it and send it to the agent at any time. The agent
    # sees which earlier steps are unfinished and can ask about them in chat.
    steps[2]["locked"] = False
    steps[2]["done"] = submitted
    if submitted:
        steps[3]["locked"] = False
        steps[3]["done"] = verified
    # The search step opens (for consent) as soon as the brief is submitted, even before verification.
    search = steps[4]
    if submitted and profile["done"] and confirmed:
        search["locked"] = False
    return {
        "steps": steps,
        "current": current or "search",
        "profile": profile,
        "questions": questions,
        "brief": public_brief(brief),
        "agents": agents,
        "agent_assigned": bool(agents),
        "consent_statement": STANDING_CONSENT,
        "runs": [public_run(row) for row in recent_runs(db, user.id)],
    }


def _manual_sources(db: Session) -> dict[str, JobSource]:
    """Built-in job boards searched via Playwright browser scraper or by hand."""
    from backend.app.services import job_discovery

    job_discovery.ensure_builtin_sources(db)
    rows = db.scalars(
        select(JobSource).where(JobSource.access_method.in_(("browser_search", "manual_search")))
    ).all()
    return {row.key: row for row in rows}


def available_sources(db: Session) -> list[dict]:
    from backend.app.services import platform_settings_service

    desktop_on = set(platform_settings_service.enabled_source_names(db))
    out = [{
        "key": "catalogue", "name": "ApplyXAI job catalogue", "kind": "catalogue", "available": True,
        "detail": "Jobs from every approved feed, scored and applied through approved destinations.",
    }]
    manual = _manual_sources(db)
    for row in sorted(manual.values(), key=lambda item: (item.name or item.key).lower()):
        gated = row.key in ("linkedin", "naukri")
        available = row.key in desktop_on if gated else True
        out.append({
            "key": row.key, "name": row.name or row.key, "kind": "agent", "available": available,
            "detail": "Searched by hand by your Internal Agent. You approve each application." if available
            else "Turned off by the platform administrator.",
        })
    feeds = db.scalars(select(JobSource).where(JobSource.enabled.is_(True)).order_by(JobSource.name)).all()
    for feed in feeds:
        if feed.key in manual:
            continue
        out.append({
            "key": feed.key, "name": feed.name or feed.key, "kind": "feed", "available": True,
            "detail": "Approved job feed added by the platform.",
        })
    return out


# ------------------------------------------------------------------ candidate actions


def _require_ready(db: Session, user: User) -> JobBrief:
    brief = ensure_brief(db, user)
    if not profile_status(db, user)["done"]:
        raise AppError("STEP_LOCKED", f"Complete your master profile to {PROFILE_MIN_PERCENT}% first.", 409)
    if brief.questions_confirmed_at is None:
        raise AppError("STEP_LOCKED", "Confirm your custom questions first.", 409)
    return brief


def confirm_questions(db: Session, user: User, *, leave_unanswered: bool = False) -> dict:
    """Unanswered questions block confirming unless the candidate says to continue without them. Many are stale
    employer-specific screening questions, so a dead end here would stop the whole journey. The agent still sees
    the count in the cross-check and can ask about them in chat."""
    brief = ensure_brief(db, user)
    if not profile_status(db, user)["done"]:
        raise AppError("STEP_LOCKED", f"Complete your master profile to {PROFILE_MIN_PERCENT}% first.", 409)
    status = questions_status(db, user)
    count = status["unanswered_count"] + status["pending_count"]
    if count and not leave_unanswered:
        raise AppError("QUESTIONS_INCOMPLETE", f"{count} custom question(s) still need an answer.", 409)
    if brief.questions_confirmed_at is None:
        brief.questions_confirmed_at = _now()
        _history(
            brief, "questions_confirmed", "candidate",
            f"Continued with {count} unanswered question(s)." if count else "",
        )
    db.commit()
    return journey(db, user)


def _check_sources(db: Session, sources: list[str]) -> list[str]:
    known = {item["key"] for item in available_sources(db)}
    unknown = [s for s in sources if s not in known]
    if unknown:
        raise AppError("VALIDATION_ERROR", f"Unknown job source: {', '.join(unknown)}.", 422)
    return sources


def save_brief(db: Session, user: User, payload: JobBriefIn) -> dict:
    # Drafting is open at any time; only sending the brief to the agent waits for the earlier steps.
    brief = ensure_brief(db, user)
    values = payload.model_dump()
    values["sources"] = _check_sources(db, values["sources"])
    before = {f: getattr(brief, f) for f in CONTENT_FIELDS}
    changed = any(before[f] != values[f] for f in CONTENT_FIELDS)
    for field in CONTENT_FIELDS:
        setattr(brief, field, values[field])
    if changed and brief.status != "draft":
        # An edit invalidates the review and the standing consent: both belong to one version.
        brief.version += 1
        brief.status = "draft"
        brief.verified_at = None
        brief.verified_version = None
        brief.verified_by_user_id = None
        brief.submitted_at = None
        brief.submitted_version = None
        brief.review_note = ""
        if brief.auto_apply_enabled:
            brief.auto_apply_enabled = False
            brief.consent_revoked_at = _now()
        brief.agent_paused = False
        _history(brief, "edited", "candidate", "Edited after submission. Review and consent were reset.")
    elif changed:
        _history(brief, "saved", "candidate")
    db.commit()
    return journey(db, user)


def submit_brief(db: Session, user: User) -> dict:
    brief = ensure_brief(db, user)
    if not brief.sources:
        brief.sources = ["catalogue"]
    missing = _missing_for_submit(brief)
    if missing:
        raise AppError("BRIEF_INCOMPLETE", "Add: " + "; ".join(missing) + ".", 422, details=missing)
    if brief.status in {"submitted", "verified"}:
        raise AppError("INVALID_TRANSITION", "This brief is already with your agent.", 409)
    brief.status = "submitted"
    brief.submitted_at = _now()
    brief.submitted_version = brief.version
    brief.review_note = ""
    _history(brief, "submitted", "candidate")
    db.flush()
    from backend.app.services import application_preparation_service as prep

    # Packages already waiting for this candidate's approval are covered by the brief they just sent.
    for row in db.scalars(select(ApplicationPreparation).where(
        ApplicationPreparation.user_id == user.id,
        ApplicationPreparation.status == "ready_for_candidate_review",
    )).all():
        prep.adopt_brief_approval(db, user, row)
    for agent in support_service.assigned_agents(db, user.id):
        notify(
            db, agent.id, "application_preparation", "A candidate submitted a job brief",
            "Cross-check the brief, ask for clarification, or verify it.", f"/internal/candidates/{user.id}?tab=brief",
        )
    db.commit()
    return journey(db, user)


def set_auto_apply(db: Session, user: User, *, enabled: bool, consent: str, min_score: int, daily_cap: int) -> dict:
    brief = _require_ready(db, user)
    if brief.status not in {"submitted", "clarification", "verified"}:
        raise AppError("STEP_LOCKED", "Submit your job brief before you set up automatic applying.", 409)
    if enabled:
        if consent != STANDING_CONSENT:
            raise AppError("CONSENT_REQUIRED", "The exact standing consent statement is required.", 422)
        brief.auto_apply_enabled = True
        brief.consent_text = STANDING_CONSENT
        brief.consent_version = brief.version
        brief.consented_at = _now()
        brief.consent_revoked_at = None
        brief.min_score = min_score
        brief.daily_cap = max(1, min(int(daily_cap), 100))
        _history(brief, "consent_granted", "candidate", f"Minimum score {min_score}; daily apply cap {brief.daily_cap}.")
    else:
        if brief.auto_apply_enabled:
            brief.consent_revoked_at = _now()
            _history(brief, "consent_revoked", "candidate")
        brief.auto_apply_enabled = False
    db.commit()
    return journey(db, user)


HIRED_OFFER_STATUSES = frozenset({"accepted", "joined"})


def candidate_hired(db: Session, user_id: uuid.UUID) -> bool:
    """True when staff recorded an accepted/joined offer — daily automation should stop."""
    row = db.scalar(
        select(CandidateOffer.id).where(
            CandidateOffer.user_id == user_id,
            CandidateOffer.status.in_(tuple(HIRED_OFFER_STATUSES)),
        ).limit(1)
    )
    return row is not None


def applications_today(db: Session, user_id: uuid.UUID, *, now: datetime | None = None) -> int:
    """Count applications marked applied for this candidate on the current UTC day."""
    from sqlalchemy import and_

    now = now or _now()
    start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    return int(
        db.scalar(
            select(func.count()).select_from(Application).where(
                Application.user_id == user_id,
                Application.status == ApplicationStatus.APPLIED,
                or_(
                    Application.applied_at >= start,
                    and_(Application.applied_at.is_(None), Application.updated_at >= start),
                ),
            )
        )
        or 0
    )


def stop_automation_for_hire(db: Session, brief: JobBrief, *, staff_id: uuid.UUID | None = None) -> None:
    """Pause agent automation once and notify when the candidate has accepted an offer."""
    if any(h.get("event") == "hired_stop" and h.get("version") == brief.version for h in (brief.history or [])):
        return
    brief.agent_paused = True
    _history(brief, "hired_stop", "system", "Stopped daily search/apply — offer accepted.")
    notify_id = staff_id or brief.verified_by_user_id
    if notify_id is not None:
        user = db.get(User, brief.user_id)
        who = (user.email if user is not None else "") or "candidate"
        notify(
            db, notify_id, "job_search_failed", "Candidate hired — automation stopped",
            f"{who}: an accepted offer was recorded, so daily search and apply stopped.",
            f"/internal/candidates/{brief.user_id}",
        )
    try:
        from backend.app.services import career_automation_service

        wf = career_automation_service.active_workflow(db, brief.user_id)
        if wf is not None:
            wf.paused = True
            wf.status = "done"
            wf.last_error = "Stopped: offer accepted"
            meta = dict(wf.meta or {})
            meta["stopped_reason"] = "hired"
            wf.meta = meta
    except Exception:
        logger.exception("could not stop career workflow for hire user=%s", brief.user_id)


SUGGEST_LISTS = (
    "role_titles", "must_have_skills", "nice_to_have_skills", "locations", "work_settings", "job_types",
    "experience_levels", "industries",
)


def _profile_suggestion(profile: UserProfile | None, master: dict) -> dict:
    """What the stored profile already says, with no AI."""
    out: dict = {}
    if profile is None:
        return out
    titles = [t for t in (profile.preferred_roles or []) if str(t).strip()] or (
        [profile.current_title] if profile.current_title else []
    )
    if titles:
        out["role_titles"] = [str(t) for t in titles][:5]
    skills = [str(s) for s in (profile.skills or []) if str(s).strip()]
    if skills:
        out["must_have_skills"] = skills[:8]
        out["nice_to_have_skills"] = skills[8:18]
    places = [str(p) for p in (profile.preferred_locations or []) if str(p).strip()]
    if places:
        out["locations"] = places[:5]
    years = profile.experience_years
    if years is not None:
        out["experience_min"] = max(0, int(years) - 1)
        out["experience_max"] = int(years) + 2
    notice = (master.get("professional") or {}).get("notice_period_days")
    if notice is not None:
        out["notice_period_days"] = int(notice)
    return out


def _clean_suggestion(raw: dict) -> dict:
    """Keep only values the brief accepts. Anything else from the model is dropped."""
    from automation.options import EXPERIENCE_LEVELS, JOB_TYPES, WORK_SETTINGS

    allowed = {"work_settings": WORK_SETTINGS, "job_types": JOB_TYPES, "experience_levels": EXPERIENCE_LEVELS}
    out: dict = {}
    for key in SUGGEST_LISTS:
        value = raw.get(key)
        if not isinstance(value, list):
            continue
        items = []
        for item in value:
            text = re.sub(r"\s+", " ", str(item or "")).strip()[:120]
            if not text or text.lower() in {i.lower() for i in items}:
                continue
            if key in allowed:
                match = next((a for a in allowed[key] if a.lower() == text.lower()), None)
                if match is None:
                    continue
                text = match
            items.append(text)
        if items:
            out[key] = items[:30 if key.endswith("skills") else 10]
    for key, high in (("experience_min", 60), ("experience_max", 60), ("notice_period_days", 365)):
        value = raw.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= high:
            out[key] = int(value)
    if "experience_min" in out and "experience_max" in out and out["experience_min"] > out["experience_max"]:
        del out["experience_min"], out["experience_max"]
    description = re.sub(r"[ \t]+", " ", str(raw.get("description") or "")).strip()[:1500]
    if description:
        out["description"] = description
    return out


def suggest_from_resume(db: Session, user: User) -> dict:
    """Draft brief values from the default resume and master profile. Nothing is saved; the candidate reviews them.
    Salary, companies and sources are never suggested: they are the candidate's own choices."""
    import json

    from backend.app.services import application_context
    from backend.app.services.ai_service import AiTask, ai_available, complete
    from backend.app.services.custom_questions_service import _parse_json_object

    ensure_brief(db, user)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    master = master_profile_service.ensure_master_data(profile) if profile is not None else {}
    suggestion = _profile_suggestion(profile, master)
    source, note = "profile", "Filled from your master profile. AI is not enabled on this platform."
    feature = next((f for f in ("resume", "applications") if ai_available(db, feature=f)), None)
    if feature is not None:
        try:
            context = application_context.build_context(db, user.id, include_default_resume=True)
        except Exception:
            context = ""
        if not context:
            note = "Add a resume or fill your master profile so there is something to read."
        else:
            system = (
                "You draft a job search brief for a candidate from their resume and profile. Output ONLY a JSON object "
                "with these keys: role_titles (target job titles, up to 5), must_have_skills (up to 8 core skills the "
                "resume clearly shows), nice_to_have_skills (up to 10), locations (cities from the profile only), "
                "work_settings (subset of On-site, Remote, Hybrid), job_types (subset of Full-time, Part-time, "
                "Contract, Temporary, Volunteer, Internship, Other), experience_levels (subset of Internship, Entry "
                "level, Associate, Mid-Senior level, Director, Executive), industries, experience_min and "
                "experience_max (whole years), notice_period_days, description (2-3 sentences describing the ideal "
                "next role, written in the first person). Use only facts in candidate_context. Leave a key out when "
                "the context does not support it. Never invent employers, skills, cities, salary or dates."
            )
            try:
                raw = complete(
                    db, AiTask.APP_ANSWER, system=system,
                    user=json.dumps({"candidate_context": context[:9000]}, ensure_ascii=False),
                    feature=feature, temperature=0.2, max_tokens=1200,
                )
                drafted = _clean_suggestion(_parse_json_object(raw))
                if drafted:
                    suggestion = {**suggestion, **drafted}
                    source, note = "ai", "Drafted by AI from your resume and master profile. Check every field before you save."
            except AppError as exc:
                note = f"AI could not draft this ({exc.message}). Filled from your master profile instead."
    return {"suggestion": suggestion, "source": source, "note": note}


# ------------------------------------------------------------------ agent cross-check


def search_links_for_brief(db: Session, brief: JobBrief | None) -> list[dict]:
    """Pre-filled live search URLs for the manual job boards, ordered with the brief's selected sources first."""
    from backend.app.services import job_discovery, job_source_instructions

    job_discovery.ensure_builtin_sources(db)
    query = (brief.role_titles[0] if brief and brief.role_titles else "") or ""
    location = (brief.locations[0] if brief and brief.locations else "") or ""
    selected = set(brief.sources or []) if brief else set()
    by_key = {row.key: row for row in db.scalars(select(JobSource)).all()}
    rows = []
    for key, name, _base in job_discovery.MANUAL_JOB_SOURCES:
        source = by_key.get(key)
        tip = (
            job_source_instructions.public_instructions(source)
            if source is not None
            else job_source_instructions.default_for_key(key)
        )
        rows.append({
            "key": key,
            "name": name,
            "query": query,
            "location": location,
            "url": job_discovery.build_search_url(key, query=query, location=location),
            "selected": key in selected,
            "apply_instructions": tip,
        })
    rows.sort(key=lambda item: (not item["selected"], item["name"].lower()))
    return rows


def agent_overview(db: Session, staff: User, candidate_id: uuid.UUID) -> dict:
    assert_candidate_assignment(db, staff.id, candidate_id)
    candidate = db.get(User, candidate_id)
    if candidate is None:
        raise AppError("NOT_FOUND", "Candidate not found", 404)
    data = journey(db, candidate)
    # Return every search run for the Runs tab (was hard-capped at 10, so the badge never moved).
    data["runs"] = [public_run(row, include_internal=True) for row in recent_runs(db, candidate_id, 0)]
    data["runs_total"] = runs_total(db, candidate_id)
    brief = get_brief(db, candidate_id)
    reviewable = brief is not None and brief.status in {"submitted", "clarification"} \
        and brief.submitted_version == brief.version
    data["can_review"] = reviewable
    data["can_search"] = brief is not None and brief.status == "verified" and brief.verified_version == brief.version
    data["search_links"] = search_links_for_brief(db, brief)
    return data


def _sync_search_config(db: Session, user: User, brief: JobBrief) -> None:
    """Point the existing search settings (used by matching and the desktop agent) at the verified brief."""
    from backend.app.schemas.profile import SearchConfigIn

    config = preferences_service.get_search(db, user)
    existing = {}
    if config is not None:
        existing = {
            "easy_apply_only": config.easy_apply_only, "date_posted": config.date_posted or "",
            "sort_by": config.sort_by or "", "extra": dict(config.extra or {}),
        }
    payload = SearchConfigIn(
        keywords=list(brief.role_titles or [])[:20],
        location=(brief.locations or [""])[0],
        experience_level=list(brief.experience_levels or []),
        job_type=list(brief.job_types or []),
        on_site=list(brief.work_settings or []),
        companies=list(brief.companies_include or [])[:50],
        salary_min=brief.salary_min,
        salary_max=brief.salary_max,
        **existing,
    )
    if config is None:
        config = SearchConfig(user_id=user.id)
        db.add(config)
    for name, value in payload.model_dump().items():
        setattr(config, name, value)
    db.flush()


def agent_review(db: Session, staff: User, candidate_id: uuid.UUID, *, decision: str, note: str = "",
                 expected_version: int | None = None, background=None) -> dict:
    assert_candidate_assignment(db, staff.id, candidate_id)
    candidate = db.get(User, candidate_id)
    brief = get_brief(db, candidate_id)
    if candidate is None or brief is None:
        raise AppError("NOT_FOUND", "This candidate has no job brief yet.", 404)
    if expected_version is not None and expected_version != brief.version:
        raise AppError("OUTDATED_VERSION", "The candidate changed the brief. Reload and review the new version.", 409)
    name = (f"{staff.first_name or ''} {staff.last_name or ''}".strip()) or "Your agent"
    note = (note or "").strip()
    if decision in {"verify", "clarify"}:
        if brief.status not in {"submitted", "clarification"} or brief.submitted_version != brief.version:
            raise AppError("INVALID_TRANSITION", "There is no submitted brief waiting for review.", 409)
    if decision == "verify":
        brief.status = "verified"
        brief.verified_at = _now()
        brief.verified_version = brief.version
        brief.verified_by_user_id = staff.id
        brief.review_note = note
        brief.agent_paused = False
        _sync_search_config(db, candidate, brief)
        _history(brief, "verified", "agent", note)
        notify(
            db, candidate.id, "application_preparation", "Your job brief was verified",
            "Your agent can now run the job search for you.", "/app/job-setup",
        )
    elif decision == "clarify":
        if not note:
            raise AppError("VALIDATION_ERROR", "Write what you need the candidate to clarify.", 422)
        brief.status = "clarification"
        brief.review_note = note
        _history(brief, "clarification_requested", "agent", note)
        support_service.post_agent_message(db, staff, candidate.id, f"About your job brief: {note}")
    elif decision == "pause":
        if brief.status != "verified":
            raise AppError("INVALID_TRANSITION", "Only a verified brief can be paused.", 409)
        brief.agent_paused = True
        _history(brief, "paused", "agent", note)
        notify(db, candidate.id, "application_preparation", "Automatic applying was paused",
               note or f"{name} paused automatic applying.", "/app/job-setup")
    elif decision == "resume":
        brief.agent_paused = False
        _history(brief, "resumed", "agent", note)
    else:
        raise AppError("INVALID_DECISION", "Decision is not recognized.", 422)
    db.commit()
    if decision == "verify":
        # Durable server career workflow (search → match → apply). Desktop apply is not used.
        try:
            from backend.app.services import career_automation_service

            career_automation_service.start_from_brief_verify(
                db, brief=brief, staff=staff, background=background,
            )
            db.commit()
        except Exception:  # noqa: BLE001
            logger.exception("career workflow start after verify failed")
            db.rollback()
        if background is not None and settings.BRIEF_AUTO_SEARCH_ON_VERIFY:
            try:
                approve_and_run(db, staff, candidate_id, background=background)
            except AppError as exc:
                logger.info("auto search after verify skipped: %s", exc.message)
    return agent_overview(db, staff, candidate_id)


# ------------------------------------------------------------------ scoring


def _term_in(blob: str, term: str) -> bool:
    term = term.strip().lower()
    if not term:
        return False
    return re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", blob) is not None


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9+#]+", (text or "").lower()))


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def score_job(brief: JobBrief, profile: UserProfile | None, search: SearchConfig | None, job: Job) -> dict:
    """How well a job fits the brief, blended with how well the candidate fits the job."""
    positives: list[str] = []
    mismatches: list[str] = []
    unknown: list[str] = []
    dims: list[tuple[str, float]] = []
    company = (job.company or "").lower()
    blob = " ".join([
        job.title or "", job.description or "", job.responsibilities or "",
        " ".join(str(s) for s in (job.required_skills or [])), " ".join(str(s) for s in (job.preferred_skills or [])),
    ]).lower()
    excluded = [c for c in (brief.companies_exclude or []) if c.strip() and c.strip().lower() in company]
    if excluded:
        fit = job_match.explain_match(profile, search, job)
        return _result(0, 0, fit, "insufficient", [], [f"company {job.company} is on your exclude list"], [], 0, [], [])
    if brief.companies_include and not any(c.strip().lower() in company for c in brief.companies_include if c.strip()):
        fit = job_match.explain_match(profile, search, job)
        return _result(0, 0, fit, "insufficient", [], ["company is not on your preferred list"], [], 0, [], [])

    job_title_words = _words(job.title)
    if brief.role_titles:
        best = max((len(_words(t) & job_title_words) / len(_words(t)) for t in brief.role_titles if _words(t)), default=0.0)
        dims.append(("title", best))
        (positives if best >= 0.5 else mismatches).append(f"title {'matches' if best >= 0.5 else 'does not match'} your target roles")
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    if brief.must_have_skills:
        matched_skills = [s for s in brief.must_have_skills if _term_in(blob, s)]
        missing_skills = [s for s in brief.must_have_skills if s not in matched_skills]
        dims.append(("must_have", len(matched_skills) / len(brief.must_have_skills)))
        (positives if matched_skills else mismatches).append(
            f"must-have skills {len(matched_skills)} of {len(brief.must_have_skills)}"
        )
    if brief.nice_to_have_skills:
        nice = [s for s in brief.nice_to_have_skills if _term_in(blob, s)]
        dims.append(("nice_to_have", len(nice) / len(brief.nice_to_have_skills)))
    place = {p.lower() for p in (job.city, job.country, job.location) if p}
    wants_remote = "Remote" in (brief.work_settings or [])
    if (job.work_setting or "").lower() == "remote" and wants_remote:
        dims.append(("location", 1.0))
        positives.append("remote role")
    elif brief.locations and place:
        hit = any(loc.lower() in p or p in loc.lower() for loc in brief.locations for p in place)
        dims.append(("location", 1.0 if hit else 0.0))
        (positives if hit else mismatches).append("location overlaps your list" if hit else "location is outside your list")
    else:
        unknown.append("location cannot be compared")
    if job.work_setting and brief.work_settings:
        ok = _norm(job.work_setting) in {_norm(s) for s in brief.work_settings}
        dims.append(("work_setting", 1.0 if ok else 0.0))
        (positives if ok else mismatches).append("work setting fits" if ok else "work setting does not fit")
    if job.employment_type and brief.job_types:
        ok = _norm(job.employment_type) in {_norm(s) for s in brief.job_types}
        dims.append(("job_type", 1.0 if ok else 0.0))
        (positives if ok else mismatches).append("job type fits" if ok else "job type does not fit")
    exp_ratio = None
    if job.experience_min is not None and (brief.experience_min is not None or brief.experience_max is not None):
        low = brief.experience_min if brief.experience_min is not None else 0
        high = brief.experience_max if brief.experience_max is not None else 60
        job_high = job.experience_max if job.experience_max is not None else 60
        exp_ratio = 1.0 if (low <= job_high and job.experience_min <= high) else 0.0
    elif job.experience_level and brief.experience_levels:
        exp_ratio = 1.0 if _norm(job.experience_level) in {_norm(s) for s in brief.experience_levels} else 0.0
    if exp_ratio is not None:
        dims.append(("experience", exp_ratio))
        (positives if exp_ratio else mismatches).append("experience range fits" if exp_ratio else "experience range does not fit")
    if job.salary_max is not None and brief.salary_min is not None:
        ok = job.salary_max >= brief.salary_min
        dims.append(("salary", 1.0 if ok else 0.0))
        (positives if ok else mismatches).append("listed salary reaches your minimum" if ok else "listed salary is below your minimum")
    if job.salary_max is None and brief.salary_min is not None:
        unknown.append("salary is not listed")

    total = sum(_WEIGHTS[name] for name, _ in dims)
    brief_score = int(round(100 * sum(_WEIGHTS[name] * ratio for name, ratio in dims) / total)) if total else 0
    fit = job_match.explain_match(profile, search, job)
    blended = int(round(0.6 * brief_score + 0.4 * fit["score"]))
    confidence = "compared" if len(dims) >= 3 and any(name == "title" for name, _ in dims) else "insufficient"
    return _result(blended, brief_score, fit, confidence, positives, mismatches, unknown, len(dims), matched_skills, missing_skills)


def _result(score, brief_score, fit, confidence, positives, mismatches, unknown, compared, matched, missing) -> dict:
    return {
        "score": score, "brief_score": brief_score, "fit_score": fit["score"], "confidence": confidence,
        "positives": positives, "mismatches": mismatches, "unknown": unknown, "compared": compared,
        "matched_skills": matched, "missing_skills": missing, "fit": fit,
    }


def _populate_match(row: JobMatch, scored: dict, *, user: User | None = None, job: Job | None = None, db: Session | None = None) -> None:
    from backend.app.core.config import settings
    from backend.app.services import job_ranker_service

    fit = scored["fit"]
    brief_engine = ENGINE_VERSION
    score = scored["score"]
    explanation = (
        f"Fit to your job brief {scored['brief_score']} and profile fit {scored['fit_score']}. "
        + "; ".join(scored["positives"] + scored["mismatches"] + scored["unknown"]) + f". Engine {ENGINE_VERSION}."
    )
    detail = {
        "comparable_count": scored["compared"], "dimensions_evaluated": scored["compared"],
        "confidence": scored["confidence"], "missing_information": scored["unknown"],
        "positive_matches": scored["positives"], "mismatches": scored["mismatches"],
        "brief_score": scored["brief_score"], "fit_score": scored["fit_score"],
    }
    if settings.JOB_RANKER_ENABLED and user is not None and job is not None and db is not None:
        job_ranker_service.ensure_bootstrap_model(db)
        learned = job_ranker_service.explain_learned(
            db, user, job, baseline=fit, brief_score=float(scored["score"]),
        )
        score = learned["score"]
        explanation = learned["explanation"]
        brief_engine = job_ranker_service.ENGINE_VERSION
        detail.update({
            "model_score": learned.get("model_score"),
            "heuristic_score": learned.get("heuristic_score"),
            "embedding_cosine": learned.get("embedding_cosine"),
            "brief_blend_input": scored["score"],
        })
    row.score = score
    row.matched_skills = scored["matched_skills"]
    row.missing_skills = scored["missing_skills"]
    row.experience_compatibility = fit["experience_compatibility"]
    row.location_compatibility = fit["location_compatibility"]
    row.education_compatibility = fit["education_compatibility"]
    row.explanation = explanation
    row.engine_version = brief_engine
    row.detail = detail
    row.matched_at = _now()


# ------------------------------------------------------------------ search and automatic applying


def _catalogue_jobs(db: Session, brief: JobBrief) -> list[Job]:
    query = select(Job).where(
        Job.canonical_job_id.is_(None),
        Job.listing_status.in_(("active", "updated")),
        Job.verification_status != "needs_review",
    )
    return list(db.scalars(query.order_by(Job.discovered_at.desc())).all())


def _prefill(db: Session, user: User, brief: JobBrief) -> dict[str, str]:
    """Required application answers that the candidate has already stated in the master profile or brief."""
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    master = master_profile_service.ensure_master_data(profile) if profile is not None else {}
    common = {str(a.get("key")): str(a.get("answer") or "").strip() for a in (master.get("common_answers") or [])
              if isinstance(a, dict)}
    professional = master.get("professional") or {}
    filled: dict[str, str] = {}
    notice = brief.notice_period_days if brief.notice_period_days is not None else professional.get("notice_period_days")
    if notice is not None:
        filled["notice_period"] = f"{int(notice)} days"
    elif common.get("notice_period"):
        filled["notice_period"] = common["notice_period"]
    auth = common.get("work_auth", "").lower()
    if auth.startswith("yes"):
        filled["work_authorization"] = "yes"
    elif auth.startswith("no"):
        filled["work_authorization"] = "no"
    start = common.get("when_join") or str(professional.get("availability_description") or "").strip()
    if start:
        filled["availability"] = start
    return filled


def apply_brief_to_package(db: Session, agent: User, preparation_id: uuid.UUID) -> ApplicationPreparation:
    """The agent applies the candidate's sent job brief to one package that has no candidate approval yet: the package is
    prepared if needed, required answers the candidate already stated in the master profile or brief are filled in, and the
    package is approved on the brief's basis and sent for review. Answers nobody has stated are never guessed."""
    from backend.app.services import application_preparation_service as prep

    row = prep._assigned(db, agent, prep._load(db, preparation_id))
    candidate = db.get(User, row.user_id)
    ref = approval_ref(db, row.user_id)
    if not ref:
        raise AppError("BRIEF_NOT_SENT", "The candidate has not sent a current job brief.", 409)
    if row.candidate_approval_status == "approved":
        raise AppError("INVALID_TRANSITION", "The candidate approval is already recorded.", 409)
    if row.status in {"job_selected", "eligibility_check", "validation_required", "candidate_changes_requested"}:
        kept = {item["key"]: item["answer"] for item in (row.answers or []) if item.get("answer")}
        row = prep.prepare(db, candidate, row.id)
        if kept:
            # Preparing again must not throw away what the candidate already answered.
            row = prep.save_answers(db, candidate, row.id, [{"key": k, "answer": v} for k, v in kept.items()])
    open_keys = [item["key"] for item in (row.answers or []) if item["required"] and not item["answer"]]
    if open_keys:
        brief = get_brief(db, row.user_id)
        filled = _prefill(db, candidate, brief)
        unanswered = [k for k in open_keys if not filled.get(k)]
        if unanswered:
            db.commit()
            raise AppError(
                "NEEDS_CANDIDATE",
                "The candidate still has to answer: " + ", ".join(k.replace("_", " ") for k in unanswered) + ".",
                409, details=unanswered,
            )
        row = prep.save_answers(db, candidate, row.id, [{"key": k, "answer": filled[k]} for k in open_keys])
        answers = [dict(item) for item in row.answers]
        for item in answers:
            if item["key"] in open_keys:
                item["source"] = "master_profile_job_brief"
                item["verification_status"] = "profile_prefilled"
        row.answers = answers
        flag_modified(row, "answers")
    if row.candidate_approval_status == "approved":
        return row  # restoring the candidate's own answers already approved the package for the agent
    if not prep.adopt_brief_approval(db, candidate, row):
        raise AppError(
            "INVALID_TRANSITION", f"This package cannot be approved from {row.status}. Check that an agent is assigned.", 409,
        )
    return row


DESTINATION_CODES = {"DESTINATION_BLOCKED", "DESTINATION_REJECTED", "INTEGRATION_NOT_READY", "INTEGRATION_BLOCKED", "COMPANY_NOT_VERIFIED", "COMPANY_REJECTED", "PORTAL_NOT_APPROVED"}


def _ensure_account_task(db: Session, user, portal, job) -> None:
    """One task per candidate x portal. Called only for required-login portals."""
    from backend.app.models import PortalAccountTask
    from sqlalchemy import select
    if portal.account_policy not in {"required", "optional", "unknown"}:
        return
    existing = db.scalar(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == user.id, PortalAccountTask.portal_id == portal.id))
    if existing is not None:
        # attach job if not present
        ids = list(existing.job_ids or [])
        if str(job.id) not in ids:
            ids.append(str(job.id))
            existing.job_ids = ids
        return
    db.add(PortalAccountTask(candidate_user_id=user.id, portal_id=portal.id, job_ids=[str(job.id)], status="needed", consent_version=f"{brief_version_for_user(db, user.id)}"))
    db.flush()


def brief_version_for_user(db: Session, candidate_id) -> str:
    brief = get_brief(db, candidate_id)
    return f"{brief.id}:v{brief.version}" if brief else ""


def _board_login_required(db: Session, job: Job) -> bool:
    """True when the job's source needs a board account (LinkedIn/Naukri/…). Company careers default False."""
    from backend.app.services import job_source_instructions

    return job_source_instructions.board_login_required_for_platform(db, job.platform or "")


def _hiring_email(job: Job) -> str:
    contacts = job.published_contacts if isinstance(job.published_contacts, list) else []
    for contact in contacts:
        if not isinstance(contact, dict):
            continue
        for key in ("email", "value"):
            value = str(contact.get(key) or "").strip()
            if value.lower().startswith("mailto:"):
                value = value.split(":", 1)[-1].strip()
            if "@" in value and " " not in value:
                return value.lower()
    for raw in (job.application_url, job.job_url):
        text = (raw or "").strip()
        if text.lower().startswith("mailto:") and "@" in text:
            return text.split(":", 1)[-1].split("?")[0].strip().lower()
    return ""


def _portal_requires_account(db: Session, job: Job) -> bool:
    from backend.app.services import portal_service

    app_url = job.application_url or job.employer_website or job.job_url or ""
    if not app_url or app_url.lower().startswith("mailto:"):
        return False
    portal = portal_service.capture_portal(
        db,
        application_url=app_url,
        employer_website=job.employer_website,
        company_name=job.company,
        discovered_via="run_search",
    )
    return portal is not None and portal.account_policy == "required"


def _check_trust_and_portal(db: Session, job: Job) -> None:
    """Gate auto-apply: a genuine (or agent-approved) job + usable portal (if portal exists) must both pass."""
    from backend.app.services import portal_service
    try:
        job_verification_service.gate(db, job)
    except AppError as exc:
        if exc.code == "JOB_BLOCKED_SCAM" or exc.code == "JOB_REJECTED_BY_AGENT":
            raise AppError("COMPANY_REJECTED", exc.message, 409) from exc
        raise AppError("COMPANY_NOT_VERIFIED", exc.message, 409) from exc
    # Portal usable check when catalogued portal exists
    app_url = job.application_url or job.employer_website or ""
    if app_url and not app_url.lower().startswith("mailto:"):
        # capture if missing (pending) then assert usable; pending portal blocks
        portal = portal_service.capture_portal(db, application_url=app_url, employer_website=job.employer_website, company_name=job.company, discovered_via="run_search")
        if portal is not None:
            # guest portals may proceed if ATS is known-guest and portal is approved; pending portal blocks
            portal_service.assert_portal_usable(portal)


def _capture_jd(db: Session, job: Job) -> None:
    """Read the full JD from the job link before preparing; a page that cannot be read never stops the run."""
    from backend.app.services import jd_capture_service

    try:
        if job.jd_status != "captured":
            jd_capture_service.capture(db, job)
            db.flush()
    except Exception:  # noqa: BLE001 - best effort only
        logger.warning("JD capture failed for job %s", job.id, exc_info=True)


def _auto_apply_one(db: Session, user: User, staff: User, brief: JobBrief, job: Job) -> tuple[str, str, uuid.UUID | None]:
    from backend.app.services import application_preparation_service as prep

    ref = f"{brief.id}:v{brief.version}"
    key = f"auto-{brief.id.hex[:12]}-{job.id.hex[:24]}"
    _capture_jd(db, job)  # read the full posting first: the strict check is only as good as what it can see
    job_verification_service.gate(db, job)  # scam / rejected / not-yet-approved doubt never gets a resume
    row = prep.create_draft(db, user, job.id, key)
    if row.status != "job_selected":
        return "already_in_progress", "This job already has an application in progress.", row.id
    _capture_jd(db, job)
    row = prep.prepare(db, user, row.id)
    db.commit()
    filled = _prefill(db, user, brief)
    open_keys = [item["key"] for item in (row.answers or []) if item["required"] and not item["answer"]]
    unanswered = [k for k in open_keys if not filled.get(k)]
    if unanswered:
        return "needs_input", "Needs your answer for: " + ", ".join(k.replace("_", " ") for k in unanswered), row.id
    if open_keys:
        row = prep.save_answers(db, user, row.id, [{"key": k, "answer": filled[k]} for k in open_keys])
        answers = [dict(item) for item in row.answers]
        for item in answers:
            if item["key"] in open_keys:
                item["source"] = "master_profile_standing_consent"
                item["verification_status"] = "profile_prefilled"
        row.answers = answers
        flag_modified(row, "answers")
    row = prep.candidate_approve(db, user, row.id, "", expected_version=row.version, standing=ref)
    row = prep.send_to_agent(db, user, row.id)
    row.staff_user_id = staff.id
    row = prep.agent_review(
        db, staff, row.id, decision="approve", internal_note=f"Auto-approved under verified job brief v{brief.version}.",
        expected_version=row.version,
    )
    db.commit()

    try:
        _check_trust_and_portal(db, job)
    except AppError as exc:
        db.rollback()
        if exc.code in {"COMPANY_REJECTED", "COMPANY_NOT_VERIFIED", "PORTAL_NOT_APPROVED", "APPROVAL_EXPIRED"}:
            try:
                from backend.app.services import portal_service
                app_url = job.application_url or job.employer_website or ""
                portal = portal_service.capture_portal(db, application_url=app_url, employer_website=job.employer_website, company_name=job.company, discovered_via="run_search_gate")
                if portal is not None and portal.account_policy in {"required", "optional"}:
                    _ensure_account_task(db, user, portal, job)
                    db.commit()
            except Exception:
                db.rollback()
            return "prepared", f"Package prepared and agent-approved. {exc.message}", row.id
        raise
    db.commit()
    no_board_login = not _board_login_required(db, job)
    # Company career / no-registration sources: only wait when the ATS itself requires an account.
    if no_board_login and not _portal_requires_account(db, job):
        mail_outcome = _try_mail_apply_no_login(db, user, job, row)
        if mail_outcome is not None:
            return mail_outcome
        return _execute_prepared(db, user, row, ref)

    waiting = pending_credentials(db, user.id, job)
    if waiting is not None:
        _ensure_portal_task_for(db, user, job)
        db.commit()
        return "prepared", f"Package approved. Waiting for the agent to add the {waiting['site']} login; it applies on its own after that.", row.id
    if no_board_login:
        mail_outcome = _try_mail_apply_no_login(db, user, job, row)
        if mail_outcome is not None:
            return mail_outcome
    return _execute_prepared(db, user, row, ref)


def _try_mail_apply_no_login(db: Session, user: User, job: Job, row) -> tuple[str, str, uuid.UUID | None] | None:
    """For no-board-login sources with a hiring email + Gmail vault: send the JD-tailored resume."""
    from backend.app.services import gmail_vault_service, mail_apply_service, resume_service
    from backend.app.models import Resume

    to_email = _hiring_email(job)
    if not to_email:
        return None
    status = gmail_vault_service.status(db, user.id)
    if not status.get("configured"):
        return None
    resume_id_raw = (row.customized_resume or {}).get("customized_resume_id")
    if not resume_id_raw:
        return None
    try:
        resume_id = uuid.UUID(str(resume_id_raw))
    except ValueError:
        return None
    resume = db.get(Resume, resume_id)
    if resume is None:
        return None
    path = resume_service.absolute_path(resume)
    if not path.is_file():
        return None
    resume_bytes = path.read_bytes()
    name = " ".join(p for p in (user.first_name, user.last_name) if p).strip() or (user.email or "Candidate")
    skills = [str(s) for s in ((row.package or {}).get("relevant_skills") or []) if s][:4]
    fit = skills or [f"Experience relevant to {(job.title or 'this role')}"]
    contact = (user.email or "").strip()
    draft = mail_apply_service.draft_mail(
        candidate_name=name,
        title=job.title or "the role",
        company=job.company or "your company",
        fit_points=fit,
        contact_line=contact,
    )
    log = mail_apply_service.send_mail_apply(
        db,
        candidate=user,
        job=job,
        to_email=to_email,
        subject=draft["subject"],
        body=draft["body"],
        resume_id=resume_id,
        resume_bytes=resume_bytes,
        resume_filename=(resume.filename or "resume.pdf")[:255],
        resume_mime="application/pdf" if (resume.file_type or "pdf") == "pdf" else "application/octet-stream",
    )
    db.commit()
    if log.status == "sent":
        return "applied", f"JD-tailored resume emailed to {to_email}.", row.id
    return "prepared", f"Mail apply failed: {log.error_message or 'unknown error'}. Package is ready for retry.", row.id


def pending_credentials(db: Session, user_id: uuid.UUID, job: Job) -> dict | None:
    """The employer portal login that is still missing for this job, or None when nothing blocks applying.

    Only portals that require an account block an automatic application. The agent adds the login on the candidate's
    Portals tab; saving it resumes the application (see resume_after_credentials)."""
    from backend.app.models import PortalAccountTask

    for task in db.scalars(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == user_id)):
        if str(job.id) in (task.job_ids or []) and task.status != "created":
            portal = db.get(EmployerPortal, task.portal_id)
            if portal is not None and portal.account_policy == "required":
                return {"task_id": str(task.id), "site": portal.host, "portal_id": str(portal.id), "kind": "portal_task"}
    return None


def _ensure_portal_task_for(db: Session, user: User, job: Job) -> None:
    from backend.app.services import portal_service

    app_url = job.application_url or job.employer_website or ""
    portal = portal_service.capture_portal(
        db, application_url=app_url, employer_website=job.employer_website, company_name=job.company, discovered_via="run_search_gate",
    ) if app_url else None
    if portal is not None and portal.account_policy in {"required", "optional"}:
        _ensure_account_task(db, user, portal, job)


def resume_after_credentials(db: Session, staff: User, candidate_id: uuid.UUID, job_ids: list) -> list[dict]:
    """The agent saved a portal login: send every package that was waiting on it, with no further clicks."""
    from backend.app.models import ApplicationPreparation

    user = db.get(User, candidate_id)
    brief = get_brief(db, candidate_id)
    if user is None or brief is None or not auto_apply_active(brief):
        return []
    ref = f"{brief.id}:v{brief.version}"
    outcomes = []
    for raw in job_ids or []:
        try:
            job_id = uuid.UUID(str(raw))
        except ValueError:
            continue
        row = db.scalar(select(ApplicationPreparation).where(
            ApplicationPreparation.user_id == candidate_id, ApplicationPreparation.job_id == job_id,
        ).order_by(ApplicationPreparation.created_at.desc()))
        job = db.get(Job, job_id)
        if row is None or job is None or row.status != "agent_approved" or not (row.customized_resume or {}).get("customized_resume_id"):
            continue
        try:
            outcome, message, _ = _execute_prepared(db, user, row, ref)
        except AppError as exc:
            db.rollback()
            outcome, message = "prepared", exc.message
        outcomes.append({"job_id": str(job_id), "outcome": outcome, "message": message})
    return outcomes


def _execute_prepared(db: Session, user: User, row, ref: str) -> tuple[str, str, uuid.UUID | None]:
    from backend.app.services import application_execution_service as execution
    from backend.app.models.application_execution import ApplicationDestination

    try:
        resume_id = uuid.UUID(str(row.customized_resume["customized_resume_id"]))
        authorization = execution.begin_authorization(db, user, row.id, resume_id)
        authorization = execution.grant_authorization(db, user, authorization.id, "", standing=ref)
        destination = db.get(ApplicationDestination, authorization.destination_id)
        live = execution.destination_is_live_browser(destination)
        request = execution.request_execution(
            db, user, authorization.id, f"autox-{row.id.hex[:24]}-{row.version}",
            mode="playwright" if live else "mock",
        )
        if live:
            db.commit()
            return "prepared", "Package approved. Submission is queued for the Playwright worker.", row.id
        done = execution.run_mock(db, user, request.id, "success")
    except AppError as exc:
        db.rollback()
        if exc.code in DESTINATION_CODES:
            return "prepared", "Package approved. This employer is not an approved submission path yet.", row.id
        raise
    db.commit()
    if done.simulated_confirmation:
        return "prepared", "Package approved. Mock confirmation only — nothing was sent to the employer.", row.id
    if done.status == "submitted":
        return "applied", "Application submitted.", row.id
    if done.status == "submission_pending_confirmation":
        return "prepared", "Application is waiting for confirmation.", row.id
    return "prepared", f"Package approved. Submission ended as {done.status.replace('_', ' ')}.", row.id


def apply_for_candidate(db: Session, staff: User, candidate_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    """Agent click: prepare the resume and apply for this one job. Needs a genuine or agent-approved job."""
    assert_candidate_assignment(db, staff.id, candidate_id)
    user = db.get(User, candidate_id)
    job = db.get(Job, job_id)
    if user is None or job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    brief = get_brief(db, candidate_id)
    if brief is None or not auto_apply_active(brief):
        raise AppError(
            "BRIEF_NOT_VERIFIED",
            "Verify the candidate's current job brief (and keep the agent running) before applying for them.", 409,
        )
    from backend.app.services import usage_service

    if usage_service.remaining_applications(db, user.id) <= 0:
        raise AppError("LIMIT_REACHED", "This candidate has used this month's applications.", 409)
    try:
        outcome, reason, prep_id = _auto_apply_one(db, user, staff, brief, job)
    except AppError:
        db.rollback()
        raise
    return {"outcome": outcome, "message": reason, "preparation_id": str(prep_id) if prep_id else None}


def _pull_enabled_feeds(db: Session, brief: JobBrief) -> tuple[int, int]:
    """Pull fresh listings from all enabled public feed sources configured by the admin."""
    from backend.app.services import job_discovery

    query = select(JobSource).where(
        JobSource.enabled.is_(True),
        JobSource.access_method == "public_feed",
        JobSource.authorization_status == "approved",
    )
    sources = list(db.scalars(query).all())
    if not sources:
        return 0, 0
    pulled_sources = 0
    new_jobs = 0
    stamp = int(_now().timestamp())
    from backend.app.core.sqlite_retry import commit_with_retry

    for source in sources:
        try:
            run = job_discovery.run_source(
                db, source, idempotency_key=f"brief:{str(brief.id)[:8]}:{source.key[:20]}:{stamp}",
            )
            commit_with_retry(db)
            if run.status == "completed":
                pulled_sources += 1
                new_jobs += int(run.jobs_discovered or 0) + int(run.jobs_updated or 0)
        except Exception:
            db.rollback()
    return pulled_sources, new_jobs


def _execute_search_run(
    db: Session,
    *,
    run_id: uuid.UUID,
    staff_id: uuid.UUID,
    candidate_id: uuid.UUID,
    brief_id: uuid.UUID,
    scrape_boards: bool = False,
    board_fetcher=None,
) -> dict:
    from backend.app.services import board_scraper_service, usage_service

    user = db.get(User, candidate_id)
    staff = db.get(User, staff_id)
    brief = db.get(JobBrief, brief_id)
    if user is None or staff is None or brief is None:
        raise AppError("NOT_FOUND", "Search run context not found.", 404)

    auto = auto_apply_active(brief)
    notes: list[str] = []
    results: list[dict] = []
    counts = {"scanned": 0, "matched": 0, "prepared": 0, "applied": 0, "skipped": 0}
    jobs_found = 0
    companies_found = 0
    source_stats: list[dict] = []

    pulled_sources, new_jobs = _pull_enabled_feeds(db, brief)
    jobs_found += new_jobs
    if pulled_sources:
        notes.append(f"Checked {pulled_sources} enabled feed source(s) and ingested {new_jobs} job(s).")

    if scrape_boards:
        query_term = (brief.role_titles[0] if brief.role_titles else "") or ""
        loc_term = (brief.locations[0] if brief.locations else "") or ""

        def _on_progress(summary: dict) -> None:
            from backend.app.core.sqlite_retry import commit_with_retry

            try:
                r = db.get(JobSearchRun, run_id)
                if r is not None:
                    r.notes = [
                        *notes,
                        f"Searching job boards: {summary['boards_checked']}/{summary['boards_total']} checked, "
                        f"{summary['jobs_ingested']} job(s) found so far.",
                    ]
                    commit_with_retry(db)
            except Exception:
                db.rollback()

        scrape_summary = board_scraper_service.scrape_all_enabled_boards(
            db,
            query=query_term,
            location=loc_term,
            fetcher=board_fetcher,
            on_progress=_on_progress,
        )
        jobs_found += int(scrape_summary.get("jobs_found", 0))
        companies_found = len(scrape_summary.get("companies") or [])
        source_stats = [
            {k: entry.get(k) for k in ("key", "name", "status", "found", "ingested", "error")}
            for entry in scrape_summary.get("per_source", [])
        ]
        notes.append(
            f"Searched {scrape_summary['boards_checked']} enabled job board(s): "
            f"{scrape_summary['boards_succeeded']} responded, {scrape_summary['boards_blocked']} blocked/timed out. "
            f"{jobs_found} job(s) searched across {companies_found} compan{'y' if companies_found == 1 else 'ies'}; "
            f"{scrape_summary['jobs_ingested']} new or updated."
        )

    _sync_search_config(db, user, brief)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
    scored_jobs: list[tuple[Job, dict]] = []
    jobs = _catalogue_jobs(db, brief)
    counts["scanned"] = len(jobs)
    # Load existing matches once and write everything in a single flush (one query per job was the bottleneck).
    existing: dict[uuid.UUID, JobMatch] = {}
    if jobs:
        existing = {
            m.job_id: m
            for m in db.scalars(
                select(JobMatch).where(
                    JobMatch.user_id == user.id,
                    JobMatch.job_id.in_([job.id for job in jobs]),
                )
            ).all()
        }
    dismissed = set(db.scalars(select(CandidateJobDismissal.job_id).where(CandidateJobDismissal.user_id == user.id)))
    for job in jobs:
        scored = score_job(brief, profile, search, job)
        # min_score is about brief fit; the optional ranker only reorders matches for display.
        brief_match_score = scored["score"]
        row = existing.get(job.id)
        if row is None:
            row = JobMatch(user_id=user.id, job_id=job.id, matched_at=_now())
            db.add(row)
            existing[job.id] = row
        _populate_match(row, scored, user=user, job=job, db=db)
        scored["score"] = row.score  # learned-1 may rewrite the persisted rank
        scored["brief_match_score"] = brief_match_score
        if brief_match_score >= brief.min_score and job.id not in dismissed:  # an agent took it off this candidate's list
            scored_jobs.append((job, scored))
    boards = company_names.board_names(db)
    scored_jobs.sort(key=lambda pair: pair[1]["score"], reverse=True)
    counts["matched"] = len(scored_jobs)
    db.commit()

    if not auto:
        if brief.agent_paused:
            notes.append("Automatic preparing is paused by your agent. Matches were scored only.")
        else:
            notes.append("Matches were scored and saved.")
    else:
        daily_cap = max(1, min(int(brief.daily_cap or 100), 100))
        applied_today = applications_today(db, user.id)
        remaining_today = max(0, daily_cap - applied_today)
        if remaining_today <= 0:
            notes.append(f"Daily apply cap of {daily_cap} already reached; matches were scored only.")
        for job, scored in scored_jobs:
            entry = {
                "job_id": str(job.id), "title": job.title, "company": company_names.employer_or_blank(job.company, boards), "score": scored["score"],
                "outcome": "matched", "reason": "", "preparation_id": None,
            }
            if remaining_today <= 0:
                entry.update(outcome="skipped", reason=f"Daily apply cap of {daily_cap} reached.")
                counts["skipped"] += 1
            elif scored["confidence"] != "compared":
                entry.update(outcome="skipped", reason="Not enough job details to prepare with confidence.")
                counts["skipped"] += 1
            elif scored.get("brief_match_score", scored["score"]) < job_verification_service.AUTO_APPLY_MIN_SCORE:
                entry.update(
                    outcome="matched",
                    reason=f"Below {job_verification_service.AUTO_APPLY_MIN_SCORE}% match, so it is not applied automatically.",
                )
            elif usage_service.remaining_applications(db, user.id) <= 0:
                entry.update(outcome="skipped", reason="Monthly application limit reached.")
                counts["skipped"] += 1
            else:
                try:
                    outcome, reason, prep_id = _auto_apply_one(db, user, staff, brief, job)
                except AppError as exc:
                    db.rollback()
                    outcome, reason, prep_id = "failed", exc.message, None
                    if exc.code == "JOB_BLOCKED_SCAM":
                        outcome = "blocked"
                    elif exc.code == "JOB_NEEDS_AGENT_APPROVAL":
                        outcome = "needs_approval"
                    elif exc.code == "JOB_REJECTED_BY_AGENT":
                        outcome = "blocked"
                entry.update(outcome=outcome, reason=reason, preparation_id=str(prep_id) if prep_id else None)
                if outcome == "applied":
                    counts["applied"] += 1
                    counts["prepared"] += 1
                    remaining_today -= 1
                elif outcome in {"prepared", "needs_input", "mailed"}:
                    counts["prepared"] += 1
                    # Each package consumes a daily slot (resume build → apply budget).
                    remaining_today -= 1
                elif outcome != "already_in_progress":
                    counts["skipped"] += 1
            results.append(entry)
    if not auto:
        results = [
            {"job_id": str(job.id), "title": job.title, "company": company_names.employer_or_blank(job.company, boards), "score": scored["score"],
             "outcome": "matched", "reason": "; ".join(scored["positives"][:2]), "preparation_id": None}
            for job, scored in scored_jobs
        ]

    run = db.get(JobSearchRun, run_id)
    run.status = "completed"
    run.scanned, run.matched = counts["scanned"], counts["matched"]
    run.jobs_found, run.companies_found, run.source_stats = jobs_found, companies_found, source_stats
    run.prepared, run.applied, run.skipped = counts["prepared"], counts["applied"], counts["skipped"]
    run.results, run.notes = results, notes
    run.desktop_run_id = None
    fresh_brief = db.get(JobBrief, brief_id)
    fresh_brief.last_search_at = _now()
    _history(fresh_brief, "search_run", "agent", f"{counts['matched']} matches, {counts['prepared']} prepared, {counts['applied']} applied.")
    notify(
        db, candidate_id, "application_preparation", "Your agent ran a job search",
        f"{counts['matched']} matching job(s); {counts['prepared']} package(s) prepared.", "/app/job-setup",
    )
    db.commit()
    return public_run(db.get(JobSearchRun, run_id), include_internal=True)


def fail_interrupted_runs(db: Session) -> int:
    """Mark every run still flagged 'running' as failed.

    Search runs execute in a background task inside this process. If the process restarts
    mid-search the task dies with it and the row would stay 'running' forever, which strands
    the UI on 'Searching sources...'. This only runs at startup, so no live worker is affected
    in a single-process deployment.
    """
    stuck = list(db.scalars(select(JobSearchRun).where(JobSearchRun.status == "running")).all())
    for run in stuck:
        run.status = "failed"
        run.notes = [
            *(run.notes or []),
            "Search was interrupted by a server restart. Please start a new search.",
        ]
    if stuck:
        db.commit()
    return len(stuck)


def _fail_stale_running(db: Session, user_id: uuid.UUID, *, max_age: timedelta) -> None:
    """Fail this candidate's runs that have been 'running' longer than the live window allows."""
    cutoff = _now() - max_age
    stale = list(db.scalars(select(JobSearchRun).where(
        JobSearchRun.user_id == user_id,
        JobSearchRun.status == "running",
        JobSearchRun.created_at < cutoff,
    )).all())
    for run in stale:
        run.status = "failed"
        run.notes = [
            *(run.notes or []),
            "Search timed out without finishing. Please start a new search.",
        ]
    if stale:
        db.commit()


def _background_search_worker(run_id: uuid.UUID, staff_id: uuid.UUID, candidate_id: uuid.UUID, brief_id: uuid.UUID) -> None:
    from backend.app.core.database import SessionLocal

    db = SessionLocal()
    try:
        _execute_search_run(
            db,
            run_id=run_id,
            staff_id=staff_id,
            candidate_id=candidate_id,
            brief_id=brief_id,
            scrape_boards=False,
        )
    except Exception as exc:
        db.rollback()
        _record_run_failure(db, run_id, staff_id, candidate_id, str(exc))
    finally:
        db.close()


def _record_run_failure(db: Session, run_id: uuid.UUID, staff_id: uuid.UUID | None, candidate_id: uuid.UUID, reason: str) -> None:
    """Mark the run failed and tell the agent, so a failed search is never silent."""
    try:
        run = db.get(JobSearchRun, run_id)
        if run is not None:
            run.status = "failed"
            run.notes = [*(run.notes or []), f"Search failed: {reason[:180]}"]
        if staff_id is not None:
            candidate = db.get(User, candidate_id)
            who = (candidate.email if candidate is not None else "") or "a candidate"
            notify(
                db, staff_id, "job_search_failed", "A job search failed",
                f"The search for {who} did not finish ({reason[:120]}). Open the candidate and run it again.",
                f"/internal/candidates/{candidate_id}",
            )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("could not record the failed search run %s", run_id)


def approve_and_run(
    db: Session,
    staff: User,
    candidate_id: uuid.UUID,
    *,
    background=None,
    scrape_boards: bool = False,
    board_fetcher=None,
) -> dict:
    """Verify brief and match the shared jobs catalogue (boards fill via interval discovery)."""
    from backend.app.services import job_discovery

    assert_candidate_assignment(db, staff.id, candidate_id)
    user = db.get(User, candidate_id)
    brief = get_brief(db, candidate_id)
    if user is None or brief is None:
        raise AppError("NOT_FOUND", "This candidate has no job brief yet.", 404)
    if not brief.role_titles:
        raise AppError("BRIEF_INCOMPLETE", "Candidate needs at least one target role title before searching.", 422)

    if brief.status != "verified" or brief.verified_version != brief.version:
        brief.status = "verified"
        brief.verified_at = _now()
        brief.verified_version = brief.version
        brief.verified_by_user_id = staff.id
        brief.agent_paused = False
        if brief.submitted_at is None:
            brief.submitted_at = _now()
            brief.submitted_version = brief.version
        _history(brief, "verified", "agent", "Approved and started search.")

    from datetime import timedelta

    recent_cutoff = _now() - timedelta(minutes=10)
    already_running = db.scalar(
        select(JobSearchRun)
        .where(
            JobSearchRun.user_id == user.id,
            JobSearchRun.status == "running",
            JobSearchRun.created_at >= recent_cutoff,
        )
        .order_by(JobSearchRun.created_at.desc())
    )
    if already_running is not None:
        return public_run(already_running, include_internal=True)
    # Older 'running' rows are zombies (their worker died); fail them so they cannot strand the UI.
    _fail_stale_running(db, user.id, max_age=timedelta(minutes=10))

    job_discovery.ensure_builtin_sources(db)
    enabled_keys = list(db.scalars(select(JobSource.key).where(JobSource.enabled.is_(True)).order_by(JobSource.key)).all())
    run = JobSearchRun(
        user_id=user.id,
        brief_id=brief.id,
        brief_version=brief.version,
        staff_user_id=staff.id,
        status="running",
        auto_apply=auto_apply_active(brief),
        sources=enabled_keys or list(brief.sources or []),
        notes=[f"Starting search across {len(enabled_keys)} enabled admin job source(s)..."],
    )
    db.add(run)
    db.commit()
    run_id, brief_id = run.id, brief.id

    if background is not None and scrape_boards:
        background.add_task(_background_search_worker, run_id, staff.id, candidate_id, brief_id)
        return public_run(run, include_internal=True)

    return _execute_search_run(
        db,
        run_id=run_id,
        staff_id=staff.id,
        candidate_id=candidate_id,
        brief_id=brief_id,
        scrape_boards=scrape_boards,
        board_fetcher=board_fetcher,
    )


def run_search(db: Session, staff: User, candidate_id: uuid.UUID) -> dict:
    assert_candidate_assignment(db, staff.id, candidate_id)
    user = db.get(User, candidate_id)
    brief = get_brief(db, candidate_id)
    if user is None or brief is None:
        raise AppError("NOT_FOUND", "This candidate has no job brief yet.", 404)
    if brief.status != "verified" or brief.verified_version != brief.version:
        raise AppError("BRIEF_NOT_VERIFIED", "Verify the candidate's current job brief before you run a search.", 409)
    _fail_stale_running(db, user.id, max_age=timedelta(minutes=10))
    run = JobSearchRun(
        user_id=user.id, brief_id=brief.id, brief_version=brief.version, staff_user_id=staff.id,
        status="running", auto_apply=auto_apply_active(brief), sources=list(brief.sources or []),
    )
    db.add(run)
    db.commit()
    return _execute_search_run(
        db,
        run_id=run.id,
        staff_id=staff.id,
        candidate_id=candidate_id,
        brief_id=brief.id,
        scrape_boards=False,
    )


def _consecutive_failures(db: Session, user_id: uuid.UUID, limit: int) -> int:
    runs = db.scalars(
        select(JobSearchRun.status).where(JobSearchRun.user_id == user_id).order_by(JobSearchRun.created_at.desc()).limit(limit)
    ).all()
    count = 0
    for status in runs:
        if status != "failed":
            break
        count += 1
    return count


def run_scheduled_searches(db: Session, *, now: datetime | None = None, scrape_boards: bool = False, board_fetcher=None) -> dict:
    """Recurring catalogue match for verified briefs (listings refreshed by interval discovery).

    A brief is searched again once its last search is older than ``BRIEF_SEARCH_INTERVAL_HOURS``. A failed
    run is retried after ``BRIEF_SEARCH_RETRY_MINUTES``; after ``BRIEF_SEARCH_MAX_FAILURES`` failures in a
    row the brief is left alone and its agent is told once. Paused, edited-since-verification and
    unassigned briefs are skipped. Empty match days do not count as failures.
    """
    summary = {"started": 0, "failed": 0, "skipped": 0, "given_up": 0, "stopped_hired": 0, "discovery_enabled": settings.JOB_DISCOVERY_ENABLED}
    interval = settings.BRIEF_SEARCH_INTERVAL_HOURS
    if interval <= 0:
        return summary
    # Optional live board scrape (staff/tests only); off by default — discovery fills listings.
    if scrape_boards and not settings.JOB_DISCOVERY_ENABLED:
        scrape_boards = False
    now = now or _now()
    due = db.scalars(
        select(JobBrief)
        .where(
            JobBrief.status == "verified",
            JobBrief.agent_paused.is_(False),
            or_(JobBrief.last_search_at.is_(None), JobBrief.last_search_at < now - timedelta(hours=interval)),
            # Candidate Away mode is re-checked per brief below (users.away_mode).
        )
        .order_by(JobBrief.last_search_at.asc())
    ).all()
    for brief in due:
        if summary["started"] + summary["failed"] >= max(1, settings.BRIEF_SEARCH_MAX_PER_TICK):
            break
        user = db.get(User, brief.user_id)
        staff = db.get(User, brief.verified_by_user_id) if brief.verified_by_user_id else None
        if (
            user is None or not user.is_active or staff is None or not staff.is_active
            or brief.verified_version != brief.version or not brief.role_titles
        ):
            summary["skipped"] += 1
            continue
        from backend.app.services import availability_service

        if availability_service.is_away(db, brief.user_id):
            summary["skipped"] += 1
            continue
        if candidate_hired(db, user.id):
            stop_automation_for_hire(db, brief, staff_id=staff.id)
            db.commit()
            summary["stopped_hired"] += 1
            continue
        try:
            assert_candidate_assignment(db, staff.id, user.id)
        except AppError:
            summary["skipped"] += 1
            continue
        latest = db.scalar(
            select(JobSearchRun).where(JobSearchRun.user_id == user.id).order_by(JobSearchRun.created_at.desc()).limit(1)
        )
        if latest is not None:
            created = latest.created_at if latest.created_at.tzinfo else latest.created_at.replace(tzinfo=timezone.utc)
            if latest.status == "running" and created > now - timedelta(minutes=10):
                summary["skipped"] += 1
                continue
            if latest.status == "failed" and created > now - timedelta(minutes=max(1, settings.BRIEF_SEARCH_RETRY_MINUTES)):
                summary["skipped"] += 1
                continue
        failures = _consecutive_failures(db, user.id, settings.BRIEF_SEARCH_MAX_FAILURES)
        if failures >= max(1, settings.BRIEF_SEARCH_MAX_FAILURES):
            summary["given_up"] += 1
            if not any(h.get("event") == "schedule_gave_up" and h.get("version") == brief.version for h in (brief.history or [])):
                _history(brief, "schedule_gave_up", "system", f"{failures} searches in a row failed.")
                brief.history[-1]["version"] = brief.version
                flag_modified(brief, "history")
                notify(
                    db, staff.id, "job_search_failed", "Scheduled searches stopped",
                    f"{user.email}: the last {failures} searches failed, so automatic searching is on hold. Run one by hand once the cause is fixed.",
                    f"/internal/candidates/{user.id}",
                )
                db.commit()
            continue
        _fail_stale_running(db, user.id, max_age=timedelta(minutes=10))
        run = JobSearchRun(
            user_id=user.id, brief_id=brief.id, brief_version=brief.version, staff_user_id=staff.id,
            status="running", auto_apply=auto_apply_active(brief),
            notes=["Scheduled search started."],
        )
        db.add(run)
        db.commit()
        run_id = run.id
        try:
            _execute_search_run(
                db, run_id=run_id, staff_id=staff.id, candidate_id=user.id, brief_id=brief.id,
                scrape_boards=scrape_boards, board_fetcher=board_fetcher,
            )
            summary["started"] += 1
        except Exception as exc:  # one candidate's failure must not stop the rest
            db.rollback()
            _record_run_failure(db, run_id, staff.id, user.id, str(exc))
            summary["failed"] += 1
    return summary
