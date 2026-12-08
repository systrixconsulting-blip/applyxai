"""Deterministic candidate-job matching. A score is not a hiring decision."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import Job, JobMatch, SearchConfig, User, UserProfile
from backend.app.services.staff_service import assert_candidate_assignment

ENGINE_VERSION = "baseline-1"
DISCLAIMER = "This score explains overlap with the stored profile. It is not a guarantee of eligibility or selection."


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm(values) -> set[str]:
    return {str(item).strip().lower() for item in (values or []) if str(item).strip()}


def explain_match(profile: UserProfile | None, search: SearchConfig | None, job: Job) -> dict:
    comparable = 0
    informed = 0
    points = 0.0
    notes = []
    required = _norm(job.required_skills)
    skills = _norm(profile.skills if profile is not None else [])
    if required and skills:
        comparable += 1
        informed += 1
        matched = sorted(required & skills)
        missing = sorted(required - skills)
        points += len(matched) / len(required)
        notes.append(f"skills {len(matched)} of {len(required)}")
    elif required and not skills:
        comparable += 1
        matched, missing = [], sorted(required)
        notes.append("candidate skills are missing, so skills do not count as a match")
    else:
        matched, missing = [], []
        notes.append("job required skills are unknown")
    if job.experience_min is not None:
        comparable += 1
        years = profile.experience_years if profile is not None else None
        if years is None:
            experience = "unknown"
            notes.append("candidate experience is missing")
        elif years < job.experience_min or (job.experience_max is not None and years > job.experience_max):
            experience = "mismatch"
            informed += 1
            notes.append("experience is outside the stated range")
        else:
            experience = "compatible"
            informed += 1
            points += 1
            notes.append("experience is inside the stated range")
    else:
        experience = "unknown"
        notes.append("job experience range is unknown")
    job_place = {part.lower() for part in (job.city, job.country, job.location) if part}
    prefs = _norm(profile.preferred_locations if profile is not None else [])
    if search is not None and search.location:
        prefs.add(search.location.strip().lower())
    if job.work_setting == "remote":
        comparable += 1
        location = "compatible"
        points += 1
        notes.append("job is remote")
    elif job_place and prefs:
        comparable += 1
        if any(pref in place or place in pref for pref in prefs for place in job_place):
            location = "compatible"
            informed += 1
            points += 1
            notes.append("location overlaps a preference")
        else:
            location = "mismatch"
            informed += 1
            notes.append("location does not overlap a preference")
    else:
        location = "unknown"
        notes.append("location cannot be compared")
    education = "unknown"
    if job.education:
        comparable += 1
        held = " ".join(str(item).lower() for item in ((profile.education if profile is not None else None) or []))
        if not held:
            notes.append("candidate education is missing")
        elif job.education.lower() in held:
            education = "compatible"
            informed += 1
            points += 1
            notes.append("education text overlaps")
        else:
            education = "mismatch"
            informed += 1
            notes.append("education text does not overlap")
    else:
        notes.append("job education requirement is unknown")
    if search is not None and search.salary_min is not None and job.salary_max is not None:
        comparable += 1
        if job.salary_max < search.salary_min:
            informed += 1
            notes.append("listed maximum salary is below the candidate minimum")
        else:
            informed += 1
            points += 1
            notes.append("listed salary overlaps the candidate minimum")
    confidence = "insufficient" if informed < 3 else "compared"
    score = 0 if comparable == 0 else int(round(100 * points / comparable))
    missing_information = [note for note in notes if "missing" in note or "unknown" in note]
    positive = [note for note in notes if "inside" in note or "overlaps" in note or "remote" in note or note.startswith("skills ") and " 0 of " not in note]
    mismatches = [note for note in notes if "outside" in note or "does not" in note or "below" in note]
    prefix = "Incomplete comparison. This is not a high-confidence match. " if confidence == "insufficient" else ""
    return {
        "score": score,
        "comparable_count": comparable,
        "dimensions_evaluated": comparable,
        "confidence": confidence,
        "missing_information": missing_information,
        "positive_matches": positive,
        "mismatches": mismatches,
        "matched_skills": matched,
        "missing_skills": missing,
        "experience_compatibility": experience,
        "location_compatibility": location,
        "education_compatibility": education,
        "explanation": prefix + DISCLAIMER + " " + "; ".join(notes) + f". Engine {ENGINE_VERSION}.",
        "engine_version": ENGINE_VERSION,
    }


def refresh_matches(db: Session, user: User, *, limit: int = 100) -> int:
    from backend.app.core.config import settings
    from backend.app.services import job_ranker_service

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == user.id))
    jobs = db.scalars(
        select(Job)
        .where(
            Job.canonical_job_id.is_(None),
            Job.listing_status.in_(("active", "updated")),
            Job.verification_status != "needs_review",
        )
        .order_by(Job.discovered_at.desc())
        .limit(min(limit, 100))
    ).all()
    now = _now()
    use_learned = settings.JOB_RANKER_ENABLED
    if use_learned:
        job_ranker_service.ensure_bootstrap_model(db)
    for job in jobs:
        baseline = explain_match(profile, search, job)
        if use_learned:
            payload = job_ranker_service.explain_learned(db, user, job, baseline=baseline)
        else:
            payload = baseline
        row = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job.id))
        if row is None:
            row = JobMatch(user_id=user.id, job_id=job.id, matched_at=now)
            db.add(row)
        if use_learned:
            job_ranker_service.apply_learned_to_match_row(row, payload)
        else:
            row.score = payload["score"]
            row.matched_skills = payload["matched_skills"]
            row.missing_skills = payload["missing_skills"]
            row.experience_compatibility = payload["experience_compatibility"]
            row.location_compatibility = payload["location_compatibility"]
            row.education_compatibility = payload["education_compatibility"]
            row.explanation = payload["explanation"]
            row.engine_version = ENGINE_VERSION
            row.detail = {
                "comparable_count": payload["comparable_count"],
                "dimensions_evaluated": payload["dimensions_evaluated"],
                "confidence": payload["confidence"],
                "missing_information": payload["missing_information"],
                "positive_matches": payload["positive_matches"],
                "mismatches": payload["mismatches"],
            }
            row.matched_at = now
    db.flush()
    return len(jobs)


def public_match(row: JobMatch) -> dict:
    detail = row.detail or {}
    return {
        "id": row.id,
        "candidate_id": row.user_id,
        "job_id": row.job_id,
        "score": row.score,
        "comparable_count": detail.get("comparable_count", 0),
        "dimensions_evaluated": detail.get("dimensions_evaluated", 0),
        "confidence": detail.get("confidence", "insufficient"),
        "missing_information": detail.get("missing_information", []),
        "positive_matches": detail.get("positive_matches", []),
        "mismatches": detail.get("mismatches", []),
        "matched_skills": row.matched_skills or [],
        "missing_skills": row.missing_skills or [],
        "experience_compatibility": row.experience_compatibility,
        "location_compatibility": row.location_compatibility,
        "education_compatibility": row.education_compatibility,
        "explanation": row.explanation,
        "engine_version": row.engine_version,
        "matched_at": row.matched_at,
    }


def list_matches(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(JobMatch).where(JobMatch.user_id == user_id).order_by(JobMatch.score.desc()).limit(100)).all()
    return [public_match(row) for row in rows]


def get_match(db: Session, user_id: uuid.UUID, match_id: uuid.UUID) -> dict:
    row = db.get(JobMatch, match_id)
    if row is None or row.user_id != user_id:
        raise AppError("NOT_FOUND", "Match not found", 404)
    return public_match(row)


def refresh_for_staff(db: Session, staff_user_id: uuid.UUID, candidate_id: uuid.UUID) -> int:
    assert_candidate_assignment(db, staff_user_id, candidate_id)
    candidate = db.get(User, candidate_id)
    if candidate is None:
        raise AppError("NOT_FOUND", "Candidate not found", 404)
    return refresh_matches(db, candidate)


def catalogue_query(
    *,
    q: str | None = None,
    company: str | None = None,
    country: str | None = None,
    city: str | None = None,
    skill: str | None = None,
    employment_type: str | None = None,
    work_setting: str | None = None,
    salary_min: int | None = None,
    salary_max: int | None = None,
    source: str | None = None,
    status: str | None = None,
):
    stmt = select(Job).where(Job.canonical_job_id.is_(None), Job.verification_status != "needs_review")
    if status:
        stmt = stmt.where(Job.listing_status == status)
    else:
        stmt = stmt.where(Job.listing_status.in_(("active", "updated")))
    if q:
        pattern = f"%{q.strip()[:200]}%"
        stmt = stmt.where(or_(Job.title.ilike(pattern), Job.description.ilike(pattern)))
    if company:
        stmt = stmt.where(Job.company.ilike(f"%{company.strip()[:255]}%"))
    if country:
        stmt = stmt.where(Job.country == country.strip()[:80])
    if city:
        stmt = stmt.where(Job.city == city.strip()[:120])
    if skill:
        stmt = stmt.where(cast(Job.required_skills, String).ilike(f"%{skill.strip()[:80]}%"))
    if employment_type:
        stmt = stmt.where(Job.employment_type == employment_type)
    if work_setting:
        stmt = stmt.where(Job.work_setting == work_setting)
    if salary_min is not None:
        stmt = stmt.where(Job.salary_max.is_not(None), Job.salary_max >= salary_min)
    if salary_max is not None:
        stmt = stmt.where(Job.salary_min.is_not(None), Job.salary_min <= salary_max)
    if source:
        stmt = stmt.where(Job.platform == source.strip()[:32])
    return stmt.order_by(Job.discovered_at.desc(), Job.id)


def public_job(job: Job) -> dict:
    return {
        "id": job.id,
        "platform": job.platform,
        "external_id": job.external_id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "city": job.city,
        "country": job.country,
        "description": job.description,
        "employment_type": job.employment_type,
        "work_setting": job.work_setting,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "salary_currency": job.salary_currency,
        "salary_period": job.salary_period,
        "experience_min": job.experience_min,
        "experience_max": job.experience_max,
        "required_skills": job.required_skills or [],
        "preferred_skills": job.preferred_skills or [],
        "education": job.education,
        "industry": job.industry,
        "job_url": job.job_url,
        "application_url": job.application_url,
        "listing_status": job.listing_status,
        "verification_status": job.verification_status,
        "completeness": job.completeness,
        "posted_at": job.posted_at,
        "expires_at": job.expires_at,
        "discovered_at": job.discovered_at,
        "last_refreshed_at": job.last_refreshed_at,
    }
