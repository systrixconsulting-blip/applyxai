"""Jobs, applications, interviews and offers for an assigned candidate, as the internal agent sees them."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response
from backend.app.models import (
    Application, CandidateInterview, CandidateJobDismissal, CandidateOffer, Job, JobBrief, JobMatch, JobSearchRun, JobVerification,
)
from backend.app.models.enums import ApplicationStatus
from backend.app.services import company_ai_service, job_verification_service, staff_service
from backend.app.services.company_names import board_names, employer_or_blank


def _location(job: Job) -> str:
    return job.location or ", ".join(p for p in (job.city, job.country) if p)


def _like(term: str) -> str:
    return "%" + term.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _has_mail_apply(job: Job) -> bool:
    """True when the posting published a hiring email agents can write to."""
    contacts = job.published_contacts if isinstance(job.published_contacts, list) else []
    for contact in contacts:
        if not isinstance(contact, dict):
            continue
        for key in ("email", "value"):
            value = str(contact.get(key) or "").strip()
            if "@" in value and not value.lower().startswith("mailto:"):
                return True
            if value.lower().startswith("mailto:") and "@" in value:
                return True
    return False


def _has_link_apply(job: Job) -> bool:
    """True when there is a web apply / posting URL (not a mailto link)."""
    for raw in (job.application_url, job.job_url):
        url = (raw or "").strip()
        if url and not url.lower().startswith("mailto:"):
            return True
    return False


def is_email_apply(job: Job) -> bool:
    """True when the job should go through mail_apply (mailto / email-only), not Playwright."""
    return apply_via(job) == "mail"


def apply_via(job: Job) -> str:
    """How this job can be applied to from the agent desk: mail, link, both, or none."""
    mail, link = _has_mail_apply(job), _has_link_apply(job)
    if mail and link:
        return "both"
    if mail:
        return "mail"
    if link:
        return "link"
    return "none"


VERDICT_FILTERS = {"genuine", "doubt", "blocked"}
SCOPES = {"relevant", "all", "removed"}
APPLICATION_FILTERS = {"applied", "open", "failed"}
SORTS = {"match", "newest"}
AI_COMPANIES_PER_PAGE_LOAD = 6
# The matcher scores a job with no title, skill or place in common with the brief around 50-59. A real overlap is 60+.
RELEVANT_MIN_SCORE = 60


def list_jobs(
    db: Session, staff_id: uuid.UUID | None, candidate_id: uuid.UUID, params: PageParams, q: str | None = None,
    verdict: str | None = None, *, scope: str = "relevant", source: str | None = None,
    application: str | None = None, min_score: int | None = None, sort: str = "match",
) -> dict:
    """The jobs that fit what this candidate asked for, best match first.

    `scope`: `relevant` (the default) only jobs that match the candidate's brief (`min_score`, 60 or more) and that
    nobody removed; `all` every listed job that was not removed; `removed` what an agent took off the list.
    """
    if staff_id is not None:  # None: the candidate looking at their own list
        staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    if verdict and verdict not in VERDICT_FILTERS:
        raise AppError("VALIDATION_ERROR", "Verdict filter must be genuine, doubt or blocked.", 422)
    if scope not in SCOPES:
        raise AppError("VALIDATION_ERROR", "Scope must be relevant, all or removed.", 422)
    if application and application not in APPLICATION_FILTERS:
        raise AppError("VALIDATION_ERROR", "Application filter must be applied, open or failed.", 422)
    if sort not in SORTS:
        raise AppError("VALIDATION_ERROR", "Sort must be match or newest.", 422)
    floor = RELEVANT_MIN_SCORE if min_score is None else max(0, min(int(min_score), 100))
    job_verification_service.ensure_checked(db)  # every job has a verdict, so filters and counts are complete
    status = job_verification_service.status_expression()
    base = [Job.canonical_job_id.is_(None), Job.listing_status.in_(("active", "updated", "discovered"))]
    if q and q.strip():
        term = _like(q)
        base.append(or_(func.lower(Job.title).like(term, escape="\\"), func.lower(Job.company).like(term, escape="\\")))

    def frame(*columns):
        return (
            select(*columns).select_from(Job)
            .outerjoin(JobVerification, JobVerification.job_id == Job.id)
            .outerjoin(JobMatch, (JobMatch.job_id == Job.id) & (JobMatch.user_id == candidate_id))
            .outerjoin(CandidateJobDismissal, (CandidateJobDismissal.job_id == Job.id) & (CandidateJobDismissal.user_id == candidate_id))
            .outerjoin(Application, (Application.job_id == Job.id) & (Application.user_id == candidate_id))
        )

    def scoped(which: str) -> list:
        if which == "removed":
            return [CandidateJobDismissal.id.is_not(None)]
        rules = [CandidateJobDismissal.id.is_(None)]
        if which == "relevant":  # a job the candidate already applied to stays, whatever its score
            rules.append(or_(JobMatch.score >= floor, Application.id.is_not(None)))
        return rules

    def filtered() -> list:
        rules = list(scoped(scope))
        if source:
            rules.append(Job.platform == source)
        if application == "applied":
            rules.append(Application.status == ApplicationStatus.APPLIED)
        elif application == "failed":
            rules.append(Application.status.in_((ApplicationStatus.FAILED, ApplicationStatus.SKIPPED)))
        elif application == "open":
            rules.append(or_(Application.id.is_(None), Application.status.not_in((
                ApplicationStatus.APPLIED, ApplicationStatus.FAILED, ApplicationStatus.SKIPPED, ApplicationStatus.CANCELLED,
            ))))
        return rules

    counts = {"genuine": 0, "doubt": 0, "blocked": 0}
    for key, n in db.execute(frame(status, func.count(func.distinct(Job.id))).where(*base, *filtered()).group_by(status)).all():
        counts[key] = n
    scope_counts = {
        which: db.scalar(frame(func.count(func.distinct(Job.id))).where(*base, *scoped(which))) or 0 for which in sorted(SCOPES)
    }
    unrelated = db.scalar(frame(func.count(func.distinct(Job.id))).where(
        *base, CandidateJobDismissal.id.is_(None), Application.id.is_(None), JobMatch.score < RELEVANT_MIN_SCORE,
    )) or 0
    sources = [
        {"key": key, "count": n}
        for key, n in db.execute(
            frame(Job.platform, func.count(func.distinct(Job.id))).where(*base, *scoped(scope)).group_by(Job.platform)
            .order_by(func.count(func.distinct(Job.id)).desc())
        ).all() if key
    ]
    stmt = select(Job).where(Job.id.in_(frame(Job.id).where(*base, *filtered(), *([status == verdict] if verdict else []))))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = [Job.discovered_at.desc(), Job.id]
    if sort == "match":
        stmt = stmt.outerjoin(JobMatch, (JobMatch.job_id == Job.id) & (JobMatch.user_id == candidate_id))
        order = [JobMatch.score.is_(None), JobMatch.score.desc(), *order]
    jobs = list(db.scalars(stmt.order_by(*order).limit(params.page_size).offset((params.page - 1) * params.page_size)))
    boards = board_names(db)
    ids = [j.id for j in jobs] or [uuid.uuid4()]
    scores = {m.job_id: m.score for m in db.scalars(select(JobMatch).where(JobMatch.user_id == candidate_id, JobMatch.job_id.in_(ids)))}
    outcomes = {
        a.job_id: a.status.value
        for a in db.scalars(select(Application).where(Application.user_id == candidate_id, Application.job_id.in_(ids)))
    }
    removed = {
        d.job_id: d.reason
        for d in db.scalars(select(CandidateJobDismissal).where(CandidateJobDismissal.user_id == candidate_id, CandidateJobDismissal.job_id.in_(ids)))
    }
    verification = job_verification_service.views_for(db, jobs, ai_new=AI_COMPANIES_PER_PAGE_LOAD)
    waiting = company_ai_service.pending(db, jobs)
    items = [{
        "id": j.id, "title": j.title, "company": employer_or_blank(j.company, boards), "location": _location(j), "source": j.platform,
        "job_url": j.job_url, "discovered_at": j.discovered_at, "score": scores.get(j.id),
        "application_status": outcomes.get(j.id), "verification": verification.get(j.id),
        "apply_via": apply_via(j),
        "removed": j.id in removed, "removed_reason": removed.get(j.id, ""),
    } for j in jobs]
    # `ai_pending`: companies on this page the AI has not reviewed yet. The screen looks again until it reaches 0.
    return {
        **page_response(items, total, params), "counts": counts, "ai_pending": waiting,
        "scope": scope, "scope_counts": scope_counts, "sources": sources, "relevant_min_score": floor, "unrelated": unrelated,
    }


def _owned_job(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, job_id: uuid.UUID) -> Job:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    return job


def remove_job(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, job_id: uuid.UUID, reason: str = "") -> dict:
    """Take a job off this candidate's list. It stays in the catalogue, and is never applied to for them."""
    _owned_job(db, staff_id, candidate_id, job_id)
    row = db.scalar(select(CandidateJobDismissal).where(CandidateJobDismissal.user_id == candidate_id, CandidateJobDismissal.job_id == job_id))
    if row is None:
        db.add(CandidateJobDismissal(user_id=candidate_id, job_id=job_id, staff_user_id=staff_id, reason=(reason or "").strip()[:255]))
    db.commit()
    return {"id": job_id, "removed": True}


def candidate_dismiss_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID, reason: str = "") -> dict:
    """Candidate self-dismiss — strong negative label for the learned ranker."""
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    row = db.scalar(select(CandidateJobDismissal).where(CandidateJobDismissal.user_id == user_id, CandidateJobDismissal.job_id == job_id))
    if row is None:
        db.add(CandidateJobDismissal(user_id=user_id, job_id=job_id, staff_user_id=None, reason=(reason or "Not interested").strip()[:255]))
    db.flush()
    return {"id": job_id, "removed": True}


def candidate_restore_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    row = db.scalar(select(CandidateJobDismissal).where(CandidateJobDismissal.user_id == user_id, CandidateJobDismissal.job_id == job_id))
    if row is not None:
        if row.staff_user_id is not None:
            raise AppError("FORBIDDEN", "An agent removed this job; ask them to restore it.", 403)
        db.delete(row)
    db.flush()
    return {"id": job_id, "removed": False}


def restore_job(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    _owned_job(db, staff_id, candidate_id, job_id)
    row = db.scalar(select(CandidateJobDismissal).where(CandidateJobDismissal.user_id == candidate_id, CandidateJobDismissal.job_id == job_id))
    if row is not None:
        db.delete(row)
    db.commit()
    return {"id": job_id, "removed": False}


def remove_unrelated(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID) -> dict:
    """Remove every listed job that does not fit the brief (below the relevant score, not applied to)."""
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    already = select(CandidateJobDismissal.job_id).where(CandidateJobDismissal.user_id == candidate_id)
    applied = select(Application.job_id).where(Application.user_id == candidate_id)
    ids = list(db.scalars(
        select(Job.id)
        .outerjoin(JobMatch, (JobMatch.job_id == Job.id) & (JobMatch.user_id == candidate_id))
        .where(
            Job.canonical_job_id.is_(None), Job.listing_status.in_(("active", "updated", "discovered")),
            Job.id.not_in(already), Job.id.not_in(applied),
            JobMatch.score < RELEVANT_MIN_SCORE,
        )
    ))
    for job_id in ids:
        db.add(CandidateJobDismissal(user_id=candidate_id, job_id=job_id, staff_user_id=staff_id, reason="Not relevant to the brief"))
    db.commit()
    return {"removed": len(ids)}


def run_jobs(
    db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, run_id: uuid.UUID, params: PageParams,
    q: str | None = None, matched_only: bool = False,
) -> dict:
    """The jobs one search looked at: the catalogue as it stood when the run started, scored for this candidate.

    A run searches the whole catalogue, so this is every job listed by then that is still listed now,
    best match first. `outcome` is what the run itself did with a job (prepared, applied, blocked...).
    """
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    run = db.get(JobSearchRun, run_id)
    if run is None or run.user_id != candidate_id:
        raise AppError("NOT_FOUND", "Search run not found", 404)
    brief = db.get(JobBrief, run.brief_id)
    min_score = brief.min_score if brief is not None else 0
    conditions = [
        Job.canonical_job_id.is_(None), Job.listing_status.in_(("active", "updated")),
        Job.verification_status != "needs_review", Job.discovered_at <= run.created_at,
    ]
    if q and q.strip():
        term = _like(q)
        conditions.append(or_(func.lower(Job.title).like(term, escape="\\"), func.lower(Job.company).like(term, escape="\\")))
    base = (
        select(Job, JobMatch.score)
        .outerjoin(JobMatch, (JobMatch.job_id == Job.id) & (JobMatch.user_id == candidate_id))
        .where(*conditions)
    )
    everything = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    matched = db.scalar(select(func.count()).select_from(base.where(JobMatch.score >= min_score).subquery())) or 0
    stmt = base.where(JobMatch.score >= min_score) if matched_only else base
    total = matched if matched_only else everything
    rows = db.execute(
        stmt.order_by(JobMatch.score.is_(None), JobMatch.score.desc(), Job.discovered_at.desc(), Job.id)
        .limit(params.page_size).offset((params.page - 1) * params.page_size)
    ).all()
    jobs = [r[0] for r in rows]
    boards = board_names(db)
    ids = [j.id for j in jobs] or [uuid.uuid4()]
    outcomes = {
        a.job_id: a.status.value
        for a in db.scalars(select(Application).where(Application.user_id == candidate_id, Application.job_id.in_(ids)))
    }
    did = {str(e.get("job_id")): e for e in (run.results or []) if isinstance(e, dict)}
    verification = job_verification_service.views_for(db, jobs)
    items = []
    for job, score in rows:
        entry = did.get(str(job.id)) or {}
        items.append({
            "id": job.id, "title": job.title, "company": employer_or_blank(job.company, boards), "location": _location(job),
            "source": job.platform, "job_url": job.job_url, "discovered_at": job.discovered_at, "score": score,
            "matched": score is not None and score >= min_score, "application_status": outcomes.get(job.id),
            "apply_via": apply_via(job),
            "outcome": entry.get("outcome") or "", "reason": entry.get("reason") or "",
            "preparation_id": entry.get("preparation_id"), "verification": verification.get(job.id),
        })
    return {
        **page_response(items, total, params),
        "counts": {"all": everything, "matched": matched},
        "run": {"id": run.id, "scanned": run.scanned, "jobs_found": run.jobs_found, "min_score": min_score, "created_at": run.created_at},
    }


def posting_fields(db: Session, job: Job) -> dict:
    """The posting itself, the same for every candidate (and for the admin catalogue)."""
    boards = board_names(db)
    website = job.employer_website or ""
    if not website:  # the directory profile is the listing's source of truth for the company's website
        from backend.app.services import company_directory_service

        profile = company_directory_service.get_profile(db, job.company or "")
        if profile is not None and profile.website:
            website = profile.website
    contacts = []
    for c in (job.published_contacts if isinstance(job.published_contacts, list) else []):
        if isinstance(c, dict):
            contacts.append({"name": str(c.get("name") or ""), "email": str(c.get("email") or ""), "phone": str(c.get("phone") or ""),
                             "value": str(c.get("value") or "")})
    return {
        "id": job.id, "title": job.title, "company": employer_or_blank(job.company, boards), "location": _location(job),
        "source": job.platform, "job_url": job.job_url, "application_url": job.application_url,
        "employer_website": website, "discovered_at": job.discovered_at, "posted_at": job.posted_at,
        "expires_at": job.expires_at, "employment_type": job.employment_type, "work_setting": job.work_setting,
        "experience_level": job.experience_level, "experience_min": job.experience_min, "experience_max": job.experience_max,
        "salary_min": job.salary_min, "salary_max": job.salary_max, "salary_currency": job.salary_currency,
        "salary_period": job.salary_period, "education": job.education, "industry": job.industry,
        "description": job.description or "", "responsibilities": job.responsibilities or "",
        "required_skills": job.required_skills or [], "preferred_skills": job.preferred_skills or [],
        "contacts": contacts, "apply_via": apply_via(job), "jd_status": job.jd_status, "listing_status": job.listing_status,
    }


def _job_pipeline_without_package(
    db: Session,
    job: Job,
    *,
    verification: dict,
    match_score: float | None,
    application_status: str | None,
) -> dict:
    """Five-step progress when no application package exists yet."""
    from backend.app.services.application_preparation_service import PIPELINE_STAGES, _stage_label

    source = (job.platform or "").replace("-", " ").replace("_", " ")
    stages: list[dict] = [
        {"key": "searched", "state": "done", "detail": f"Found on {source}" if source else "Found by the job search"},
    ]
    if not verification or verification.get("status") == "unchecked":
        stages.append({"key": "verified", "state": "pending", "detail": "The job and company are checked before anything is prepared."})
    elif verification.get("blocked"):
        stages.append({"key": "verified", "state": "blocked", "detail": verification.get("summary") or "This job was blocked."})
    elif verification.get("needs_approval"):
        stages.append({"key": "verified", "state": "attention", "detail": "Doubtful. Approve or reject below to continue."})
    else:
        score_text = f" · trust {verification['score']}/100" if verification.get("score") is not None else ""
        stages.append({"key": "verified", "state": "done", "detail": f"{verification.get('label', 'Checked')}{score_text}"})

    if match_score is None:
        stages.append({"key": "matched", "state": "pending", "detail": "Not scored against the candidate's brief yet."})
    elif match_score >= RELEVANT_MIN_SCORE:
        stages.append({"key": "matched", "state": "done", "detail": f"{round(match_score)}% match with the brief"})
    else:
        stages.append({"key": "matched", "state": "attention", "detail": f"Only {round(match_score)}% match: probably unrelated to the brief."})

    stages.append({"key": "resume", "state": "pending", "detail": "Built when you apply or when auto-apply prepares this job."})
    if application_status == "applied":
        stages.append({"key": "applied", "state": "done", "detail": "Application submitted"})
    else:
        stages.append({"key": "applied", "state": "pending", "detail": "Applies after verification and match checks pass."})

    for earlier in stages:
        if earlier["state"] != "done":
            if earlier["state"] == "pending":
                earlier["state"] = "current"
            break
    for number, stage in enumerate(stages, 1):
        stage["label"] = _stage_label(stage["key"], stage["state"])
        stage["number"] = number
    # Keep keys aligned with preparation pipeline_view for the UI.
    _ = PIPELINE_STAGES
    return {
        "stages": stages,
        "apply_url": job.application_url or job.job_url or "",
        "register_url": job.employer_website or job.job_url or "",
        "credentials": None,
        "manual_only": False,
        "submitted": application_status == "applied",
    }


def job_detail(db: Session, staff_id: uuid.UUID | None, candidate_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    """Full job dashboard: posting, strict check, match, application progress, and package when one exists."""
    from backend.app.models import ApplicationPreparation, User
    from backend.app.services import application_preparation_service as preparations

    if staff_id is not None:
        staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    job_verification_service.prefetch_dns({job_verification_service.employer_host(job)})
    check = job_verification_service.views_for(db, [job], ai_new=1)[job.id]
    company_review = company_ai_service.view(company_ai_service.fresh_reviews(db, [company_ai_service.key_for(job)]).get(company_ai_service.key_for(job)))
    match = db.scalar(select(JobMatch).where(JobMatch.user_id == candidate_id, JobMatch.job_id == job.id))
    application = db.scalar(select(Application).where(Application.user_id == candidate_id, Application.job_id == job.id))
    prep = db.scalar(
        select(ApplicationPreparation)
        .where(ApplicationPreparation.user_id == candidate_id, ApplicationPreparation.job_id == job.id)
        .order_by(ApplicationPreparation.created_at.desc())
    )
    app_status = application.status.value if application else None
    match_score = float(match.score) if match is not None else None
    package = None
    pipeline = None
    if prep is not None and staff_id is not None:
        staff_user = db.get(User, staff_id)
        if staff_user is not None:
            package = preparations.get_for_agent(db, staff_user, prep.id)
            pipeline = package.get("pipeline")
    if pipeline is None:
        pipeline = _job_pipeline_without_package(
            db, job, verification=check, match_score=match_score, application_status=app_status,
        )
    return {
        **posting_fields(db, job),
        "verification": check, "company_review": company_review,
        "match": None if match is None else {
            "score": match.score, "matched_skills": match.matched_skills or [], "missing_skills": match.missing_skills or [],
            "experience": match.experience_compatibility, "location": match.location_compatibility,
            "education": match.education_compatibility, "explanation": match.explanation,
        },
        "auto_apply_min_score": job_verification_service.AUTO_APPLY_MIN_SCORE,
        "application_status": app_status,
        "removed": db.scalar(select(CandidateJobDismissal.id).where(
            CandidateJobDismissal.user_id == candidate_id, CandidateJobDismissal.job_id == job.id)) is not None,
        "preparation": None if prep is None else {"id": prep.id, "status": prep.status},
        "pipeline": pipeline,
        "package": package,
    }


def verify_job_now(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    """Read the full posting from its link, then run the strict check again."""
    from backend.app.services import jd_capture_service

    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    try:
        jd_capture_service.capture(db, job, force=True)
    except Exception:  # noqa: BLE001 - a page that cannot be read still gets checked on what we have
        pass
    job_verification_service.prefetch_dns({job_verification_service.employer_host(job)})
    job_verification_service.verify_job(db, job, force=True, ai=True, refresh_ai=True)  # asks the AI about the company again
    db.commit()
    key = company_ai_service.key_for(job)
    if key:
        job_verification_service.apply_company_reviews(db, {key})
    return job_detail(db, staff_id, candidate_id, job_id)


def list_applications(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID) -> list[dict]:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    rows = list(db.execute(
        select(Application, Job).join(Job, Job.id == Application.job_id)
        .where(Application.user_id == candidate_id)
        .order_by(func.coalesce(Application.applied_at, Application.updated_at).desc())
        .limit(500)
    ))
    interviews: dict[uuid.UUID, int] = dict(db.execute(
        select(CandidateInterview.application_id, func.count()).where(
            CandidateInterview.user_id == candidate_id, CandidateInterview.application_id.is_not(None),
        ).group_by(CandidateInterview.application_id)
    ).all())
    offers: dict[uuid.UUID, int] = dict(db.execute(
        select(CandidateOffer.application_id, func.count()).where(
            CandidateOffer.user_id == candidate_id, CandidateOffer.application_id.is_not(None),
        ).group_by(CandidateOffer.application_id)
    ).all())
    return [{
        "id": app.id, "job_id": job.id, "job_title": job.title, "company": job.company, "location": _location(job),
        "source": job.platform, "job_url": job.job_url, "status": app.status.value, "applied_at": app.applied_at,
        "updated_at": app.updated_at, "interviews": interviews.get(app.id, 0), "offers": offers.get(app.id, 0),
    } for app, job in rows]


def _application_for(db: Session, candidate_id: uuid.UUID, raw: str | None) -> Application | None:
    if not raw:
        return None
    try:
        app_id = uuid.UUID(str(raw))
    except ValueError:
        raise AppError("VALIDATION_ERROR", "Unknown application.", 422) from None
    app = db.get(Application, app_id)
    if app is None or app.user_id != candidate_id:
        raise AppError("VALIDATION_ERROR", "That application does not belong to this candidate.", 422)
    return app


def _fill_from_application(db: Session, row, app: Application | None) -> None:
    """Job title and company default to the linked application's job so the agent types them once."""
    if app is None:
        return
    job = db.get(Job, app.job_id)
    if job is not None:
        row.job_title = row.job_title or job.title
        row.company = row.company or employer_or_blank(job.company, board_names(db))


def _interview_out(row: CandidateInterview) -> dict:
    return {
        "id": row.id, "application_id": row.application_id, "job_title": row.job_title, "company": row.company,
        "round_name": row.round_name, "mode": row.mode, "status": row.status, "scheduled_at": row.scheduled_at,
        "interviewer": row.interviewer, "location_or_link": row.location_or_link, "notes": row.notes,
        "created_at": row.created_at, "updated_at": row.updated_at,
    }


def _offer_out(row: CandidateOffer) -> dict:
    return {
        "id": row.id, "application_id": row.application_id, "job_title": row.job_title, "company": row.company,
        "status": row.status, "compensation": row.compensation, "offered_on": row.offered_on,
        "joining_on": row.joining_on, "notes": row.notes, "created_at": row.created_at, "updated_at": row.updated_at,
    }


def list_interviews(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID) -> list[dict]:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    return my_interviews(db, candidate_id)


def my_interviews(db: Session, user_id: uuid.UUID) -> list[dict]:
    """Signed-in candidate view of interviews recorded for their account."""
    rows = db.scalars(
        select(CandidateInterview).where(CandidateInterview.user_id == user_id)
        .order_by(func.coalesce(CandidateInterview.scheduled_at, CandidateInterview.created_at).desc())
    )
    return [_interview_out(r) for r in rows]


def save_interview(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, data: dict, interview_id: uuid.UUID | None = None) -> dict:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    app = _application_for(db, candidate_id, data.pop("application_id", None))
    if interview_id is None:
        row = CandidateInterview(user_id=candidate_id, staff_user_id=staff_id)
        db.add(row)
    else:
        row = _owned(db, CandidateInterview, interview_id, candidate_id)
    for key, value in data.items():
        setattr(row, key, value)
    row.application_id = app.id if app else None
    _fill_from_application(db, row, app)
    if not (row.job_title or row.company):
        raise AppError("VALIDATION_ERROR", "Pick an application or enter the job title or company.", 422)
    db.flush()
    return _interview_out(row)


def list_offers(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID) -> list[dict]:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    return my_offers(db, candidate_id)


def my_offers(db: Session, user_id: uuid.UUID) -> list[dict]:
    """Signed-in candidate view of offers recorded for their account."""
    rows = db.scalars(
        select(CandidateOffer).where(CandidateOffer.user_id == user_id).order_by(CandidateOffer.created_at.desc())
    )
    return [_offer_out(r) for r in rows]


def save_offer(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, data: dict, offer_id: uuid.UUID | None = None) -> dict:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    app = _application_for(db, candidate_id, data.pop("application_id", None))
    if offer_id is None:
        row = CandidateOffer(user_id=candidate_id, staff_user_id=staff_id)
        db.add(row)
    else:
        row = _owned(db, CandidateOffer, offer_id, candidate_id)
    for key, value in data.items():
        setattr(row, key, value)
    row.application_id = app.id if app else None
    _fill_from_application(db, row, app)
    if not (row.job_title or row.company):
        raise AppError("VALIDATION_ERROR", "Pick an application or enter the job title or company.", 422)
    db.flush()
    return _offer_out(row)


def _owned(db: Session, model, row_id: uuid.UUID, candidate_id: uuid.UUID):
    row = db.get(model, row_id)
    if row is None or row.user_id != candidate_id:
        raise AppError("NOT_FOUND", "Not found.", 404)
    return row


def delete_entry(db: Session, staff_id: uuid.UUID, candidate_id: uuid.UUID, kind: str, row_id: uuid.UUID) -> None:
    staff_service.assert_candidate_assignment(db, staff_id, candidate_id)
    row = _owned(db, CandidateInterview if kind == "interview" else CandidateOffer, row_id, candidate_id)
    db.delete(row)


def my_jobs(db: Session, user_id: uuid.UUID, params: PageParams, **filters) -> dict:
    """The signed-in candidate's own list: the jobs that fit what they asked for, minus any an agent removed."""
    filters.pop("scope", None)
    return list_jobs(db, None, user_id, params, scope="relevant", **filters)


def my_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    if db.scalar(select(CandidateJobDismissal.id).where(CandidateJobDismissal.user_id == user_id, CandidateJobDismissal.job_id == job_id)) is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    return job_detail(db, None, user_id, job_id)
