"""Candidate job-site logins: encrypted at rest, write-only, and status-only for the assigned agent."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.models import JobSiteLogin, StaffCandidateAssignment, StaffMemberRole, User
from backend.app.models.enums import StaffAssignmentStatus
from backend.app.services import staff_service
from backend.tests.conftest import csrf_headers


@pytest.fixture
def alice(app, db, make_user):
    client = make_user("alice@example.com", client=TestClient(app, raise_server_exceptions=False))
    client.user = db.scalar(select(User).where(User.email == "alice@example.com"))
    return client


@pytest.fixture
def agent(app, db, make_user, alice):
    client = make_user("agent@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "agent@example.com"))
    staff_service.create_membership(db, user, role=StaffMemberRole.INTERNAL_AGENT)
    db.add(StaffCandidateAssignment(
        staff_user_id=user.id, candidate_user_id=alice.user.id, status=StaffAssignmentStatus.ACTIVE,
    ))
    db.commit()
    client.user = user
    return client


def _put(client, body):
    return client.put("/api/job-logins", json=body, headers=csrf_headers(client))


def test_every_site_starts_as_not_added(alice):
    items = alice.get("/api/job-logins").json()["data"]["items"]
    keys = {i["site_key"] for i in items}
    # Every admin-approved job source is listed (33 built-in boards today).
    assert {"linkedin", "naukri", "indeed-india", "foundit", "shine", "aicte-internship"} <= keys
    assert len(items) >= 33
    assert all(i["added"] is False for i in items)
    assert all(i["custom"] is False for i in items)
    # Website / career links are staff-only — never on the candidate vault API.
    assert all("website_url" not in i and "career_page_url" not in i for i in items)


def test_disabling_a_source_removes_it_from_the_login_list(alice, db):
    from backend.app.models import JobSource
    from backend.app.services import job_discovery

    job_discovery.ensure_builtin_sources(db)
    job_discovery.set_enabled(db, "shine", False)
    db.commit()
    keys = {i["site_key"] for i in alice.get("/api/job-logins").json()["data"]["items"]}
    assert "shine" not in keys
    job_discovery.set_enabled(db, "shine", True)
    db.commit()
    keys = {i["site_key"] for i in alice.get("/api/job-logins").json()["data"]["items"]}
    assert "shine" in keys


def test_password_is_stored_encrypted_and_never_returned(alice, db):
    saved = _put(alice, {"site_key": "linkedin", "username": "me@example.com", "password": "S3cret!pass"})
    assert saved.status_code == 200, saved.text
    assert "S3cret!pass" not in saved.text
    row = db.scalar(select(JobSiteLogin).where(JobSiteLogin.user_id == alice.user.id))
    assert row.password_ciphertext and "S3cret!pass" not in row.password_ciphertext
    listed = alice.get("/api/job-logins")
    assert "S3cret!pass" not in listed.text and "ciphertext" not in listed.text
    linkedin = {i["site_key"]: i for i in listed.json()["data"]["items"]}["linkedin"]
    assert linkedin["added"] is True and linkedin["username"] == "me@example.com"


def test_username_can_change_without_retyping_the_password(alice, db):
    _put(alice, {"site_key": "naukri", "username": "old@example.com", "password": "pw-one-123"})
    before = db.scalar(select(JobSiteLogin)).password_ciphertext
    assert _put(alice, {"site_key": "naukri", "username": "new@example.com", "password": ""}).status_code == 200
    db.expire_all()
    row = db.scalar(select(JobSiteLogin))
    assert row.username == "new@example.com" and row.password_ciphertext == before
    assert _put(alice, {"site_key": "indeed", "username": "x@example.com", "password": ""}).status_code == 422


def test_other_sites_and_removal(alice):
    items = _put(alice, {"site_key": "custom", "site_name": "Acme Careers", "username": "u", "password": "pw-123456"}).json()["data"]["items"]
    custom = [i for i in items if i["custom"]]
    assert custom and custom[0]["site_name"] == "Acme Careers" and custom[0]["added"] is True
    assert _put(alice, {"site_key": "custom", "username": "u", "password": "pw"}).status_code == 422
    removed = alice.delete(f"/api/job-logins/{custom[0]['site_key']}", headers=csrf_headers(alice))
    assert removed.status_code == 200 and not [i for i in removed.json()["data"]["items"] if i["custom"]]


def test_agent_sees_status_only(alice, agent):
    _put(alice, {"site_key": "linkedin", "username": "me@example.com", "password": "S3cret!pass"})
    resp = agent.get(f"/api/staff/candidates/{alice.user.id}/logins")
    assert resp.status_code == 200
    body = resp.text
    assert "S3cret!pass" not in body and "me@example.com" not in body and "ciphertext" not in body
    items = {i["site_key"]: i for i in resp.json()["data"]["items"]}
    assert items["linkedin"]["added"] is True and items["naukri"]["added"] is False


def test_agent_cannot_see_an_unassigned_candidates_logins(app, db, make_user, alice):
    other = make_user("other-agent@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "other-agent@example.com"))
    staff_service.create_membership(db, user, role=StaffMemberRole.INTERNAL_AGENT)
    db.commit()
    assert other.get(f"/api/staff/candidates/{alice.user.id}/logins").status_code in {403, 404}


def _agent_put(agent, alice, body):
    return agent.put(f"/api/staff/candidates/{alice.user.id}/logins", json=body, headers=csrf_headers(agent))


def _items(resp):
    return {i["site_key"]: i for i in resp.json()["data"]["items"]}


def test_every_source_is_ready_for_search_and_lists_a_registration_link(agent, alice):
    items = _items(agent.get(f"/api/staff/candidates/{alice.user.id}/logins"))
    assert items["naukri"]["ready_for_search"] is True and items["naukri"]["ready_to_apply"] is False
    assert items["naukri"]["signup_url"] == "https://www.naukri.com/registration/createAccount"
    assert items["naukri"]["signup_exact"] is True
    # A source without a known sign-up page falls back to its home page.
    assert items["jobskar"]["signup_url"] == "https://www.jobskar.com/" and items["jobskar"]["signup_exact"] is False
    # Staff/agent login list includes website (and career page when known).
    assert items["naukri"].get("website_url")
    assert "career_page_url" in items["naukri"]


def test_agent_adds_the_login_it_created_then_tests_it(agent, alice, db, monkeypatch):
    from backend.app.services import job_login_test_service as tester

    saved = _agent_put(agent, alice, {"site_key": "naukri", "username": "new@example.com", "password": "Agent!pw123"})
    assert saved.status_code == 200, saved.text
    assert "Agent!pw123" not in saved.text and "new@example.com" not in saved.text
    naukri = _items(saved)["naukri"]
    assert naukri["added"] and naukri["added_by"] == "agent" and naukri["test_status"] == "untested"
    assert naukri["ready_for_search"] and not naukri["ready_to_apply"]
    row = db.scalar(select(JobSiteLogin).where(JobSiteLogin.user_id == alice.user.id))
    assert row.password_ciphertext and "Agent!pw123" not in row.password_ciphertext

    seen = {}

    def fake(url, username, password, **_kw):
        seen.update(url=url, username=username, password=password)
        return "connected", "Signed in."

    monkeypatch.setattr(tester, "sign_in", fake)
    tested = agent.post(f"/api/staff/candidates/{alice.user.id}/logins/naukri/test", headers=csrf_headers(agent))
    assert tested.status_code == 200, tested.text
    assert seen == {"url": "https://www.naukri.com/nlogin/login", "username": "new@example.com", "password": "Agent!pw123"}
    naukri = _items(tested)["naukri"]
    assert naukri["test_status"] == "connected" and naukri["ready_to_apply"] is True and naukri["tested_at"]
    assert "Agent!pw123" not in tested.text

    # Changing the password sends the site back to "ready for search" until it is tested again.
    again = _agent_put(agent, alice, {"site_key": "naukri", "username": "new@example.com", "password": "Other!pw456"})
    assert _items(again)["naukri"]["test_status"] == "untested"


def test_failed_and_blocked_tests_are_reported_and_can_be_confirmed_by_hand(agent, alice, monkeypatch):
    from backend.app.services import job_login_test_service as tester

    _agent_put(agent, alice, {"site_key": "linkedin", "username": "me@example.com", "password": "pw-123456"})
    monkeypatch.setattr(tester, "sign_in", lambda *a, **k: ("failed", "The site did not accept this user name and password."))
    res = agent.post(f"/api/staff/candidates/{alice.user.id}/logins/linkedin/test", headers=csrf_headers(agent))
    linkedin = _items(res)["linkedin"]
    assert linkedin["test_status"] == "failed" and linkedin["test_error"] and not linkedin["ready_to_apply"]
    confirmed = agent.post(
        f"/api/staff/candidates/{alice.user.id}/logins/linkedin/connected", json={"connected": True}, headers=csrf_headers(agent),
    )
    assert _items(confirmed)["linkedin"]["ready_to_apply"] is True


def test_test_needs_a_saved_login_and_an_approved_source(agent, alice):
    assert agent.post(f"/api/staff/candidates/{alice.user.id}/logins/naukri/test", headers=csrf_headers(agent)).status_code == 404
    assert _agent_put(agent, alice, {"site_key": "custom", "username": "u", "password": "pw-123456"}).status_code == 422


def test_unassigned_agent_cannot_add_or_test_logins(app, db, make_user, alice):
    other = make_user("stranger@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "stranger@example.com"))
    staff_service.create_membership(db, user, role=StaffMemberRole.INTERNAL_AGENT)
    db.commit()
    body = {"site_key": "naukri", "username": "u", "password": "pw-123456"}
    put = other.put(f"/api/staff/candidates/{alice.user.id}/logins", json=body, headers=csrf_headers(other))
    assert put.status_code in {403, 404}
    test = other.post(f"/api/staff/candidates/{alice.user.id}/logins/naukri/test", headers=csrf_headers(other))
    assert test.status_code in {403, 404}
