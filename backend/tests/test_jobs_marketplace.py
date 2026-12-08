"""Marketplace search and candidate self-dismiss."""

from __future__ import annotations

from backend.app.core.security import hash_password
from backend.app.models import CandidateJobDismissal, Job, User
from backend.app.services import pipeline_service
from backend.tests.conftest import PASSWORD, csrf_headers


def _user(db, email="market@example.com"):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    return user


def test_marketplace_search_and_dismiss(api, db, make_user):
    client = make_user("market-alice@example.com")
    job = Job(
        platform="indeed-india",
        external_id="mkt-1",
        title="Marketplace Engineer",
        company="MarketCo",
        city="Bengaluru",
        listing_status="active",
        verification_status="ok",
        required_skills=["python"],
    )
    db.add(job)
    db.commit()

    resp = client.get("/api/jobs/search", params={"q": "Marketplace", "sources": "indeed-india"})
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["total"] >= 1
    assert any(item["title"] == "Marketplace Engineer" for item in data["items"])
    assert "indeed-india" in data["sources"] or data["sources"]

    dismiss = client.post(f"/api/jobs/for-you/{job.id}/dismiss", headers=csrf_headers(client), json={"reason": "Not interested"})
    assert dismiss.status_code == 200, dismiss.text
    assert dismiss.json()["data"]["removed"] is True
    assert db.query(CandidateJobDismissal).filter_by(job_id=job.id).count() == 1

    restore = client.post(f"/api/jobs/for-you/{job.id}/restore", headers=csrf_headers(client))
    assert restore.status_code == 200
    assert restore.json()["data"]["removed"] is False


def test_staff_dismiss_cannot_be_restored_by_candidate(db):
    user = _user(db)
    job = Job(platform="test", external_id="mkt-2", title="X", company="Y", listing_status="active")
    db.add(job)
    db.flush()
    staff = _user(db, "staff-mkt@example.com")
    db.add(CandidateJobDismissal(user_id=user.id, job_id=job.id, staff_user_id=staff.id, reason="Agent removed"))
    db.commit()
    try:
        pipeline_service.candidate_restore_job(db, user.id, job.id)
        assert False, "expected forbidden"
    except Exception as exc:
        assert getattr(exc, "code", "") == "FORBIDDEN" or "agent" in str(exc).lower()
