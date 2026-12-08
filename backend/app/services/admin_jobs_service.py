"""The whole job catalogue for the admin: every job any search ever found, whoever it was found for."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response
from backend.app.models import Application, Job, JobMatch, JobVerification
from backend.app.models.enums import ApplicationStatus
from backend.app.services import company_ai_service, job_verification_service, pipeline_service
from backend.app.services.company_names import board_names, employer_or_blank

LISTINGS = {"listed", "closed", "all"}
SORTS = {"newest", "oldest", "company", "title"}
LIVE = ("active", "updated", "discovered")


def _like(term: str) -> str:
    return "%" + term.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def list_jobs(
    db: Session, params: PageParams, *, q: str | None = None, source: str | None = None, verdict: str | None = None,
    listing: str = "listed", sort: str = "newest",
) -> dict:
    if verdict and verdict not in pipeline_service.VERDICT_FILTERS:
        raise AppError("VALIDATION_ERROR", "Verdict filter must be genuine, doubt or blocked.", 422)
    if listing not in LISTINGS:
        raise AppError("VALIDATION_ERROR", "Listing must be listed, closed or all.", 422)
    if sort not in SORTS:
        raise AppError("VALIDATION_ERROR", "Sort must be newest, oldest, company or title.", 422)
    job_verification_service.ensure_checked(db)
    status = job_verification_service.status_expression()
    base = [Job.canonical_job_id.is_(None)]
    if listing == "listed":
        base.append(Job.listing_status.in_(LIVE))
    elif listing == "closed":
        base.append(Job.listing_status.not_in(LIVE))
    if q and q.strip():
        term = _like(q)
        base.append(or_(
            func.lower(Job.title).like(term, escape="\\"), func.lower(Job.company).like(term, escape="\\"),
            func.lower(Job.location).like(term, escape="\\"),
        ))

    def frame(*columns):
        return select(*columns).select_from(Job).outerjoin(JobVerification, JobVerification.job_id == Job.id)

    sources = [
        {"key": key, "count": n}
        for key, n in db.execute(
            frame(Job.platform, func.count()).where(*base).group_by(Job.platform).order_by(func.count().desc())
        ).all() if key
    ]
    conditions = [*base, *([Job.platform == source] if source else [])]
    counts = {"genuine": 0, "doubt": 0, "blocked": 0}
    for key, n in db.execute(frame(status, func.count()).where(*conditions).group_by(status)).all():
        counts[key] = n
    stmt = select(Job).outerjoin(JobVerification, JobVerification.job_id == Job.id).where(*conditions)
    if verdict:
        stmt = stmt.where(status == verdict)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "newest": [Job.discovered_at.desc(), Job.id], "oldest": [Job.discovered_at.asc(), Job.id],
        "company": [func.lower(Job.company), Job.discovered_at.desc()], "title": [func.lower(Job.title), Job.discovered_at.desc()],
    }[sort]
    jobs = list(db.scalars(stmt.order_by(*order).limit(params.page_size).offset((params.page - 1) * params.page_size)))
    ids = [j.id for j in jobs] or [uuid.uuid4()]
    applied = dict(db.execute(
        select(Application.job_id, func.count()).where(Application.job_id.in_(ids), Application.status == ApplicationStatus.APPLIED)
        .group_by(Application.job_id)
    ).all())
    matched = dict(db.execute(
        select(JobMatch.job_id, func.count()).where(
            JobMatch.job_id.in_(ids), JobMatch.score >= pipeline_service.RELEVANT_MIN_SCORE,
        ).group_by(JobMatch.job_id)
    ).all())
    boards = board_names(db)
    verification = job_verification_service.views_for(db, jobs, ai_new=pipeline_service.AI_COMPANIES_PER_PAGE_LOAD)
    waiting = company_ai_service.pending(db, jobs)
    items = [{
        "id": j.id, "title": j.title, "company": employer_or_blank(j.company, boards), "location": pipeline_service._location(j),
        "source": j.platform, "job_url": j.job_url, "discovered_at": j.discovered_at, "listing_status": j.listing_status,
        "candidates_matched": int(matched.get(j.id, 0)), "applied": int(applied.get(j.id, 0)), "verification": verification.get(j.id),
    } for j in jobs]
    return {**page_response(items, total, params), "counts": counts, "sources": sources, "ai_pending": waiting}


def job_detail(db: Session, job_id: uuid.UUID) -> dict:
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    job_verification_service.prefetch_dns({job_verification_service.employer_host(job)})
    key = company_ai_service.key_for(job)
    review = company_ai_service.view(company_ai_service.fresh_reviews(db, [key]).get(key)) if key else None
    return {
        **pipeline_service.posting_fields(db, job),
        "verification": job_verification_service.views_for(db, [job], ai_new=1)[job.id],
        "company_review": review,
        "candidates_matched": db.scalar(select(func.count()).where(
            JobMatch.job_id == job.id, JobMatch.score >= pipeline_service.RELEVANT_MIN_SCORE)) or 0,
        "applied": db.scalar(select(func.count()).where(
            Application.job_id == job.id, Application.status == ApplicationStatus.APPLIED)) or 0,
    }


def verify_job(db: Session, job_id: uuid.UUID) -> dict:
    """Read the posting again and ask the AI about the company again."""
    from backend.app.services import jd_capture_service

    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    try:
        jd_capture_service.capture(db, job, force=True)
    except Exception:  # noqa: BLE001 - a page that cannot be read still gets checked on what we have
        pass
    job_verification_service.prefetch_dns({job_verification_service.employer_host(job)})
    job_verification_service.verify_job(db, job, force=True, ai=True, refresh_ai=True)
    db.commit()
    key = company_ai_service.key_for(job)
    if key:
        job_verification_service.apply_company_reviews(db, {key})
    return job_detail(db, job_id)


def company_ai_view(db: Session, names: list[str]) -> dict[str, dict | None]:
    """The AI's verdict for each company name (None when it has not looked yet)."""
    keys = {name: company_ai_service.company_key(name) for name in names}
    reviews = company_ai_service.fresh_reviews(db, [k for k in keys.values() if k])
    return {name: company_ai_service.view(reviews.get(key)) if key else None for name, key in keys.items()}
