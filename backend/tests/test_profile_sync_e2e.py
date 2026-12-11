"""Server LinkedIn profile sync path (desktop no longer claims these runs)."""

import uuid

from sqlalchemy import select

from backend.app.models import AutomationJob, JobSiteLogin, User
from backend.app.services.platform_settings_service import encrypt_secret
from backend.tests.conftest import csrf_headers
from backend.tests.test_automation_api import pair


def test_profile_sync_queued_server_not_claimed_by_desktop(app, db, make_user):
    alice = make_user("profilesync@example.com")
    h = csrf_headers(alice)
    alice.put(
        "/api/profile",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "phone": "9876543210",
            "headline": "Engineer",
            "skills": ["Python", "SQL", "Go"],
            "work_history": [{"title": "Dev", "company": "Acme", "start": "2020"}],
        },
        headers=h,
    )
    alice.patch(
        "/api/profile/sections/career",
        json={"data": {"linkedin_url": "https://www.linkedin.com/in/me/"}},
        headers=h,
    )

    user = db.scalar(select(User).where(User.email == "profilesync@example.com"))
    db.add(JobSiteLogin(
        user_id=user.id,
        site_key="linkedin",
        site_name="LinkedIn",
        username="ada@example.com",
        password_ciphertext=encrypt_secret("secret-pass-1"),
        added_by="candidate",
    ))
    db.commit()

    ready = alice.get("/api/automation/profile-sync/readiness")
    assert ready.status_code == 200
    assert ready.json()["data"]["ready"] is True, ready.json()

    started = alice.post(
        "/api/automation/profile-sync/start",
        json={"dry_run": True},
        headers=h,
    )
    assert started.status_code == 201, started.text
    run_id = started.json()["data"]["id"]

    # Desktop poll must not claim server profile sync.
    agent = pair(app, alice)
    poll = agent.post("/api/agent/poll", json={})
    assert poll.status_code == 200
    data = poll.json()["data"]
    assert data.get("run") is None

    run = db.get(AutomationJob, uuid.UUID(run_id))
    assert run is not None
    assert (run.run_options or {}).get("execution") == "server_playwright"
    assert run.device_id is None
