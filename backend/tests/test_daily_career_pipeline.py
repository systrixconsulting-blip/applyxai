"""Listings-first daily career pipeline: cap 100, interval boards, catalogue search, hired stop."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models import (
    CandidateOffer, JobBrief, JobSource, StaffAssignmentStatus, StaffCandidateAssignment, StaffMemberRole, User,
)
from backend.app.models.career_automation import CareerWorkflow
from backend.app.services import career_automation_service, job_brief_service as svc, job_discovery, staff_service
from backend.tests.conftest import csrf_headers, grant_catalogue_plan
from backend.tests.test_automation_api import verify_brief_for


NOW = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)

BOARD_HTML = """<html><body>
<a href="/viewjob?jk=abc1">Python Developer - Acme Labs - Bengaluru</a>
<a href="/viewjob?jk=abc2">Backend Engineer - Globex - Bengaluru</a>
</body></html>"""

BRIEF = {
    "role_titles": ["Python Developer"],
    "must_have_skills": ["Python"],
    "locations": ["Bengaluru"],
    "sources": ["catalogue"],
}


@pytest.fixture(autouse=True)
def _discovery_flags(monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", True)
    monkeypatch.setattr(settings, "JOB_DISCOVERY_BOARD_DEFAULT_QUERY", "python developer")
    monkeypatch.setattr(settings, "JOB_DISCOVERY_BOARD_DEFAULT_LOCATION", "Bengaluru")
    monkeypatch.setattr(settings, "JOB_DISCOVERY_BOARD_BATCH_SIZE", 10)
    monkeypatch.setattr(svc, "profile_status", lambda db, user: {"percent": 100, "required": 90, "done": True, "missing": []})
    monkeypatch.setattr(settings, "JOB_RANKER_ENABLED", False)


def _pair(app, db, make_user, cand_email: str, agent_email: str):
    cand = make_user(cand_email, client=TestClient(app, raise_server_exceptions=False))
    cand.user = db.scalar(select(User).where(User.email == cand_email))
    grant_catalogue_plan(db, cand.user, "unlimited")
    agent = make_user(agent_email, client=TestClient(app, raise_server_exceptions=False))
    agent_user = db.scalar(select(User).where(User.email == agent_email))
    staff_service.create_membership(db, agent_user, role=StaffMemberRole.INTERNAL_AGENT)
    db.add(StaffCandidateAssignment(
        staff_user_id=agent_user.id, candidate_user_id=cand.user.id, status=StaffAssignmentStatus.ACTIVE,
    ))
    db.commit()
    agent.user = agent_user
    return cand, agent


def _put(client, path, body):
    return client.put(path, json=body, headers=csrf_headers(client))


def _post(client, path, body=None):
    return client.post(path, json=body or {}, headers=csrf_headers(client))


def test_auto_apply_daily_cap_rejects_over_100(app, db, make_user):
    cand, _agent = _pair(app, db, make_user, "cap-reject@example.com", "cap-reject-agent@example.com")
    assert _post(cand, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(cand, "/api/job-brief", BRIEF).status_code == 200
    assert _post(cand, "/api/job-brief/submit").status_code == 200
    bad = _put(
        cand,
        "/api/job-brief/auto-apply",
        {"enabled": True, "consent": svc.STANDING_CONSENT, "min_score": 75, "daily_cap": 101},
    )
    assert bad.status_code == 422
    ok = _put(
        cand,
        "/api/job-brief/auto-apply",
        {"enabled": True, "consent": svc.STANDING_CONSENT, "min_score": 75, "daily_cap": 100},
    )
    assert ok.status_code == 200
    assert ok.json()["data"]["brief"]["daily_cap"] == 100


def test_browser_search_interval_scrape_ingests_and_schedules(db):
    source = JobSource(
        key="test-board-interval",
        name="Test Board Interval",
        access_method="browser_search",
        permission_status="operator_recorded",
        authorization_status="approved",
        robots_decision="allow",
        enabled=True,
        crawl_tier="normal",
        next_crawl_at=NOW - timedelta(minutes=1),
        review_due_at=NOW + timedelta(days=30),
        authorized_url="https://jobs.example.com/search",
        settings={
            "default_query": "python",
            "default_location": "Bengaluru",
            "search_url": "https://jobs.example.com/search?q=python",
        },
        capabilities={"discover": True},
    )
    db.add(source)
    db.commit()

    run = job_discovery.run_source(
        db,
        source,
        idempotency_key="board-interval-1",
        fetcher=lambda _url: BOARD_HTML,
        now=NOW,
        force=True,
    )
    db.commit()
    assert run.status == "completed"
    assert (run.jobs_discovered or 0) + (run.jobs_updated or 0) + (run.duplicates or 0) >= 1
    db.refresh(source)
    assert source.next_crawl_at is not None
    assert source.next_crawl_at > NOW


def test_approve_and_run_catalogue_first_skips_board_scrape(app, db, make_user, monkeypatch):
    called = {"boards": 0}

    def _fake_scrape(*_a, **_k):
        called["boards"] += 1
        return {
            "boards_total": 0, "boards_checked": 0, "boards_succeeded": 0, "boards_blocked": 0,
            "jobs_ingested": 0, "jobs_found": 0, "companies": [], "per_source": [],
        }

    monkeypatch.setattr(
        "backend.app.services.board_scraper_service.scrape_all_enabled_boards",
        _fake_scrape,
    )
    cand, agent = _pair(app, db, make_user, "cat-first@example.com", "cat-first-agent@example.com")
    assert _post(cand, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(cand, "/api/job-brief", BRIEF).status_code == 200
    assert _post(cand, "/api/job-brief/submit").status_code == 200

    run = svc.approve_and_run(db, agent.user, cand.user.id, scrape_boards=False)
    assert run["status"] == "completed"
    assert called["boards"] == 0
    assert not any("Searched" in n and "job board" in n for n in (run.get("notes") or []))


def test_hired_offer_stops_scheduled_search(app, db, make_user, monkeypatch):
    monkeypatch.setattr(settings, "BRIEF_SEARCH_INTERVAL_HOURS", 24)
    cand, agent = _pair(app, db, make_user, "hired-stop@example.com", "hired-stop-agent@example.com")
    assert _post(cand, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(cand, "/api/job-brief", BRIEF).status_code == 200
    assert _post(cand, "/api/job-brief/submit").status_code == 200
    _put(cand, "/api/job-brief/auto-apply", {
        "enabled": True, "consent": svc.STANDING_CONSENT, "min_score": 75, "daily_cap": 100,
    })
    _post(agent, f"/api/staff/candidates/{cand.user.id}/brief/review", {"decision": "verify"})

    brief = db.scalar(select(JobBrief).where(JobBrief.user_id == cand.user.id))
    assert brief is not None
    brief.last_search_at = NOW - timedelta(hours=48)
    brief.verified_by_user_id = agent.user.id
    db.add(
        CandidateOffer(
            user_id=cand.user.id,
            job_title="Python Developer",
            company="Acme",
            status="accepted",
        )
    )
    db.commit()

    summary = svc.run_scheduled_searches(db, now=NOW, scrape_boards=False)
    assert summary["stopped_hired"] >= 1
    assert summary["started"] == 0
    db.refresh(brief)
    assert brief.agent_paused is True
    assert any(h.get("event") == "hired_stop" for h in (brief.history or []))


def test_career_daily_apply_window_resets(db, make_user, app):
    make_user("daily-cap@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="daily-cap@example.com").one()
    brief = verify_brief_for(db, "daily-cap@example.com")
    brief.daily_cap = 100
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    wf.applied_count = 40
    wf.meta = {"apply_day": "2026-12-11"}
    db.commit()

    career_automation_service.ensure_daily_apply_window(wf, now=NOW)
    assert wf.applied_count == 0
    assert (wf.meta or {}).get("apply_day") == "2026-12-12"

    career_automation_service.ensure_daily_apply_window(wf, now=NOW)
    assert wf.applied_count == 0


def test_career_workflow_default_daily_cap_100(db, make_user, app):
    make_user("cap100@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="cap100@example.com").one()
    brief = verify_brief_for(db, "cap100@example.com")
    brief.daily_cap = 100
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    db.commit()
    assert wf.daily_cap == 100
    assert db.get(CareerWorkflow, wf.id).daily_cap == 100
