"""Build labelled rows for the learned job ranker from applications, dismissals, and matches."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import (
    Application,
    ApplicationPreparation,
    CandidateJobDismissal,
    Job,
    JobMatch,
    SearchConfig,
    UserProfile,
)
from backend.app.models.enums import ApplicationStatus
from backend.app.services import job_match as baseline_match


FEATURE_NAMES = [
    "baseline_score",
    "skills_overlap",
    "exp_compatible",
    "loc_compatible",
    "edu_compatible",
    "has_salary_overlap",
    "candidate_years",
    "job_exp_min",
    "required_skill_count",
    "matched_skill_count",
    "embedding_cosine",
]


@dataclass
class RankerRow:
    user_id: str
    job_id: str
    label: int  # 1 positive, 0 negative
    weight: float
    features: dict[str, float]
    source: str


def _norm(values) -> set[str]:
    return {str(item).strip().lower() for item in (values or []) if str(item).strip()}


def feature_vector(
    profile: UserProfile | None,
    search: SearchConfig | None,
    job: Job,
    *,
    baseline: dict | None = None,
    embedding_cosine: float = 0.0,
) -> dict[str, float]:
    payload = baseline or baseline_match.explain_match(profile, search, job)
    required = _norm(job.required_skills)
    skills = _norm(profile.skills if profile is not None else [])
    matched = len(required & skills) if required else 0
    exp_ok = 1.0 if payload.get("experience_compatibility") == "compatible" else 0.0
    loc_ok = 1.0 if payload.get("location_compatibility") == "compatible" else 0.0
    edu_ok = 1.0 if payload.get("education_compatibility") == "compatible" else 0.0
    salary_ok = 0.0
    if search is not None and search.salary_min is not None and job.salary_max is not None:
        salary_ok = 1.0 if job.salary_max >= search.salary_min else 0.0
    years = float(profile.experience_years) if profile is not None and profile.experience_years is not None else 0.0
    return {
        "baseline_score": float(payload.get("score") or 0) / 100.0,
        "skills_overlap": (matched / len(required)) if required else 0.0,
        "exp_compatible": exp_ok,
        "loc_compatible": loc_ok,
        "edu_compatible": edu_ok,
        "has_salary_overlap": salary_ok,
        "candidate_years": min(years / 30.0, 1.0),
        "job_exp_min": min(float(job.experience_min or 0) / 20.0, 1.0),
        "required_skill_count": min(len(required) / 20.0, 1.0),
        "matched_skill_count": min(matched / 20.0, 1.0),
        "embedding_cosine": max(0.0, min(float(embedding_cosine), 1.0)),
    }


def features_as_list(feat: dict[str, float]) -> list[float]:
    return [float(feat.get(name, 0.0)) for name in FEATURE_NAMES]


def collect_labelled_rows(db: Session, *, limit_per_user: int = 200) -> list[RankerRow]:
    """Positive: applied / prep approved. Negative: dismissals. Soft bootstrap from JobMatch scores."""
    rows: list[RankerRow] = []
    seen: set[tuple[uuid.UUID, uuid.UUID]] = set()

    applied = db.scalars(
        select(Application).where(Application.status == ApplicationStatus.APPLIED).limit(5000)
    ).all()
    for app in applied:
        key = (app.user_id, app.job_id)
        if key in seen:
            continue
        seen.add(key)
        job = db.get(Job, app.job_id)
        if job is None:
            continue
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == app.user_id))
        search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == app.user_id))
        feat = feature_vector(profile, search, job)
        rows.append(RankerRow(str(app.user_id), str(app.job_id), 1, 1.0, feat, "applied"))

    preps = db.scalars(
        select(ApplicationPreparation).where(
            ApplicationPreparation.candidate_approval_status == "approved",
        ).limit(3000)
    ).all()
    for prep in preps:
        key = (prep.user_id, prep.job_id)
        if key in seen:
            continue
        seen.add(key)
        job = db.get(Job, prep.job_id)
        if job is None:
            continue
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == prep.user_id))
        search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == prep.user_id))
        feat = feature_vector(profile, search, job)
        rows.append(RankerRow(str(prep.user_id), str(prep.job_id), 1, 0.7, feat, "preparation"))

    dismissals = db.scalars(select(CandidateJobDismissal).limit(5000)).all()
    for d in dismissals:
        key = (d.user_id, d.job_id)
        if key in seen:
            continue
        seen.add(key)
        job = db.get(Job, d.job_id)
        if job is None:
            continue
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == d.user_id))
        search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == d.user_id))
        feat = feature_vector(profile, search, job)
        rows.append(RankerRow(str(d.user_id), str(d.job_id), 0, 1.0, feat, "dismissal"))

    # Bootstrap soft labels from existing match scores when few hard labels exist.
    if len(rows) < 40:
        matches = db.scalars(select(JobMatch).order_by(JobMatch.score.desc()).limit(800)).all()
        for m in matches:
            key = (m.user_id, m.job_id)
            if key in seen:
                continue
            seen.add(key)
            job = db.get(Job, m.job_id)
            if job is None:
                continue
            profile = db.scalar(select(UserProfile).where(UserProfile.user_id == m.user_id))
            search = db.scalar(select(SearchConfig).where(SearchConfig.user_id == m.user_id))
            feat = feature_vector(profile, search, job, baseline={
                "score": m.score,
                "experience_compatibility": m.experience_compatibility,
                "location_compatibility": m.location_compatibility,
                "education_compatibility": m.education_compatibility,
            })
            label = 1 if m.score >= 70 else 0
            rows.append(RankerRow(str(m.user_id), str(m.job_id), label, 0.35, feat, "match_bootstrap"))
            if sum(1 for r in rows if r.user_id == str(m.user_id)) >= limit_per_user:
                continue

    return rows


def rows_as_dicts(rows: list[RankerRow]) -> list[dict]:
    return [asdict(r) for r in rows]
