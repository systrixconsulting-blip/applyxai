"""Learned-1 ranker: scoring, bootstrap artifact, refresh engine_version."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models import Job, JobMatch, User, UserProfile
from backend.app.services import job_match, job_ranker_service
from backend.app.services.ranker_dataset import FEATURE_NAMES, feature_vector, features_as_list
from backend.tests.conftest import PASSWORD


@pytest.fixture(autouse=True)
def ranker_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "JOB_RANKER_ENABLED", True)
    monkeypatch.setattr(settings, "JOB_RANKER_MODEL_PATH", str(tmp_path / "job_ranker_v1"))
    monkeypatch.setattr(settings, "JOB_RANKER_BLEND", 0.7)
    monkeypatch.setattr(job_ranker_service.settings, "JOB_RANKER_ENABLED", True)
    monkeypatch.setattr(job_ranker_service.settings, "JOB_RANKER_MODEL_PATH", str(tmp_path / "job_ranker_v1"))
    monkeypatch.setattr(job_ranker_service.settings, "JOB_RANKER_BLEND", 0.7)
    return tmp_path


def _user(db, email="ranker@example.com"):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, skills=["python", "sql"], experience_years=4))
    db.flush()
    return user


def test_feature_vector_shape(db):
    user = _user(db)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    job = Job(
        platform="test",
        external_id="ranker-1",
        title="Python Developer",
        company="Acme",
        required_skills=["python", "sql"],
        listing_status="active",
        verification_status="ok",
    )
    db.add(job)
    db.commit()
    feat = feature_vector(profile, None, job)
    assert set(FEATURE_NAMES) <= set(feat.keys())
    assert len(features_as_list(feat)) == len(FEATURE_NAMES)


def test_bootstrap_model_and_score_ordering(ranker_tmp, db):
    artifact = job_ranker_service.ensure_bootstrap_model(db)
    assert (Path(ranker_tmp) / "job_ranker_v1" / "model.json").is_file()
    assert artifact["version"] == "learned-1"

    high = {name: 0.0 for name in FEATURE_NAMES}
    high["baseline_score"] = 0.95
    high["skills_overlap"] = 0.9
    high["exp_compatible"] = 1.0
    high["loc_compatible"] = 1.0
    high["embedding_cosine"] = 0.8

    low = {name: 0.0 for name in FEATURE_NAMES}
    low["baseline_score"] = 0.1
    low["skills_overlap"] = 0.0

    assert job_ranker_service.score_features(high, artifact) > job_ranker_service.score_features(low, artifact)


def test_refresh_matches_writes_learned_engine(ranker_tmp, db):
    job_ranker_service.ensure_bootstrap_model(db)
    user = _user(db, "ranker-refresh@example.com")

    job = Job(
        platform="test",
        external_id="ranker-refresh",
        title="Backend Engineer",
        company="Beta",
        required_skills=["python"],
        listing_status="active",
        verification_status="ok",
    )
    db.add(job)
    db.commit()

    count = job_match.refresh_matches(db, user, limit=10)
    db.commit()
    assert count >= 1
    row = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job.id))
    assert row is not None
    assert row.engine_version == "learned-1"
    assert 0 <= row.score <= 100
    assert (row.detail or {}).get("model_score") is not None


def test_fallback_weights_when_artifact_missing(ranker_tmp, monkeypatch):
    monkeypatch.setattr(job_ranker_service.settings, "JOB_RANKER_MODEL_PATH", str(ranker_tmp / "missing"))
    feat = {name: 0.5 for name in FEATURE_NAMES}
    score = job_ranker_service.score_features(feat, None)
    assert 0.0 <= score <= 1.0
