"""Job-search journey: gating, brief, agent cross-check, scoring, standing-consent auto-apply."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.models import (
    ApplicationDestination, ApplicationPreparation, Job, JobBrief, JobMatch, JobSearchRun, Notification,
    StaffCandidateAssignment, StaffMemberRole, SupportMessage, User, UserProfile,
)
from backend.app.models.enums import StaffAssignmentStatus
from backend.app.services import job_brief_service as svc
from backend.app.services import staff_service
from backend.tests.conftest import csrf_headers

BRIEF = {
    "role_titles": ["Python Developer"],
    "must_have_skills": ["Python"],
    "locations": ["Bengaluru"],
    "job_types": ["Full-time"],
    "sources": ["catalogue"],
    "notice_period_days": 30,
}


@pytest.fixture
def alice(app, db, make_user):
    from backend.tests.conftest import grant_catalogue_plan

    client = make_user("alice@example.com", client=TestClient(app, raise_server_exceptions=False))
    client.user = db.scalar(select(User).where(User.email == "alice@example.com"))
    grant_catalogue_plan(db, client.user, "unlimited")
    db.commit()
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


@pytest.fixture
def ready(monkeypatch):
    """Skip the real completion score: the gate itself is tested separately.

    Brief search assertions expect the deterministic brief-1 scorer (not learned-1).
    """
    monkeypatch.setattr(svc, "profile_status", lambda db, user: {"percent": 100, "required": 90, "done": True, "missing": []})
    monkeypatch.setattr("backend.app.core.config.settings.JOB_RANKER_ENABLED", False)
    monkeypatch.setattr("backend.app.services.job_brief_service.settings.JOB_RANKER_ENABLED", False)


def _put(client, path, body):
    return client.put(path, json=body, headers=csrf_headers(client))


def _post(client, path, body=None):
    return client.post(path, json=body or {}, headers=csrf_headers(client))


def test_steps_are_locked_in_order(alice):
    data = alice.get("/api/job-brief").json()["data"]
    assert data["current"] == "profile"
    assert [s["locked"] for s in data["steps"]] == [False, True, False, True, True]
    assert data["profile"]["done"] is False

    # The job requirement is never locked: it can be written and sent to the agent at any time.
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    sent = _post(alice, "/api/job-brief/submit")
    assert sent.status_code == 200 and sent.json()["data"]["brief"]["status"] == "submitted"
    # The questions step still follows the profile.
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 409


def test_questions_must_be_answered_before_confirming(alice, db, ready):
    from backend.app.services import preferences_service

    prefs = preferences_service._application_row(db, alice.user)
    # An employer question the engine met but the candidate has not answered yet.
    prefs.pending_form_questions = [{"id": "p1", "label": "Night shifts?", "question_type": "text", "needs_answer": True}]
    db.commit()
    blocked = _post(alice, "/api/job-brief/questions/confirm")
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "QUESTIONS_INCOMPLETE"
    prefs.pending_form_questions = []
    # A placeholder is not an answer.
    prefs.human_questions = [{"id": "q1", "pattern": "Are you comfortable with night shifts?", "answer": "select an option"}]
    db.commit()
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 409
    assert _post(alice, "/api/job-brief/questions/confirm", {"leave_unanswered": "maybe"}).status_code == 422
    # Stale employer-specific questions must not trap the candidate: they can continue knowingly.
    skipped = _post(alice, "/api/job-brief/questions/confirm", {"leave_unanswered": True})
    assert skipped.status_code == 200 and skipped.json()["data"]["current"] == "brief"
    row = db.scalar(select(JobBrief).where(JobBrief.user_id == alice.user.id))
    db.refresh(row)
    assert "1 unanswered" in row.history[-1]["note"]
    row.questions_confirmed_at = None
    db.commit()
    prefs.human_questions = [{"id": "q1", "pattern": "Are you comfortable with night shifts?", "answer": "Yes"}]
    db.commit()
    done = _post(alice, "/api/job-brief/questions/confirm")
    assert done.status_code == 200, done.text
    assert done.json()["data"]["current"] == "brief"


def test_brief_review_cycle_with_clarification_and_versions(alice, agent, db, ready):
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    # Drafts may be partial but cannot be submitted.
    assert _put(alice, "/api/job-brief", {"role_titles": ["Python Developer"]}).status_code == 200
    incomplete = _post(alice, "/api/job-brief/submit")
    assert incomplete.status_code == 422 and incomplete.json()["error"]["code"] == "BRIEF_INCOMPLETE"
    assert _put(alice, "/api/job-brief", {**BRIEF, "sources": ["nope"]}).status_code == 422
    assert _put(alice, "/api/job-brief", {**BRIEF, "work_settings": ["Moon"]}).status_code == 422

    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    submitted = _post(alice, "/api/job-brief/submit")
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["data"]["brief"]["status"] == "submitted"
    assert db.scalar(select(Notification).where(Notification.user_id == agent.user.id, Notification.link.like("%tab=brief")))

    # Only an assigned agent can see or review it.
    base = f"/api/staff/candidates/{alice.user.id}/brief"
    assert alice.get(base).status_code == 403
    seen = agent.get(base).json()["data"]
    assert seen["can_review"] is True and seen["can_search"] is False
    assert _post(agent, f"{base}/review", {"decision": "clarify"}).status_code == 422
    asked = _post(agent, f"{base}/review", {"decision": "clarify", "note": "Which cities exactly?"})
    assert asked.status_code == 200, asked.text
    assert asked.json()["data"]["brief"]["status"] == "clarification"
    thread = alice.get("/api/support/thread").json()["data"]["messages"]
    assert any("Which cities exactly?" in m["body"] and m["sender"] == "agent" for m in thread)

    # The candidate answers by editing. That is a new version, so the old review no longer counts.
    edited = _put(alice, "/api/job-brief", {**BRIEF, "locations": ["Bengaluru", "Pune"]})
    brief = edited.json()["data"]["brief"]
    assert brief["status"] == "draft" and brief["version"] == 2
    assert _post(alice, "/api/job-brief/submit").status_code == 200

    stale = _post(agent, f"{base}/review", {"decision": "verify", "expected_version": 1})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "OUTDATED_VERSION"
    verified = _post(agent, f"{base}/review", {"decision": "verify", "note": "Looks right", "expected_version": 2})
    assert verified.status_code == 200, verified.text
    assert verified.json()["data"]["can_search"] is True

    # Verification points the existing search settings at the brief.
    config = alice.get("/api/preferences/search").json()["data"]
    assert config["keywords"] == ["Python Developer"] and config["location"] == "Bengaluru"
    assert db.scalar(select(Notification).where(Notification.user_id == alice.user.id, Notification.title == "Your job brief was verified"))


def test_standing_consent_is_exact_and_ends_on_edit(alice, agent, db, ready):
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    early = _put(alice, "/api/job-brief/auto-apply", {"enabled": True, "consent": svc.STANDING_CONSENT})
    assert early.status_code == 409  # brief not submitted yet
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    wrong = _put(alice, "/api/job-brief/auto-apply", {"enabled": True, "consent": "yes"})
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert _put(alice, "/api/job-brief/auto-apply", {"enabled": True, "consent": svc.STANDING_CONSENT, "min_score": 20}).status_code == 422
    granted = _put(alice, "/api/job-brief/auto-apply", {
        "enabled": True, "consent": svc.STANDING_CONSENT, "min_score": 80, "daily_cap": 3,
    })
    brief = granted.json()["data"]["brief"]
    assert brief["auto_apply_enabled"] is True and brief["min_score"] == 80 and brief["daily_cap"] == 3
    assert brief["auto_apply_active"] is False  # not verified yet

    base = f"/api/staff/candidates/{alice.user.id}/brief"
    verified = _post(agent, f"{base}/review", {"decision": "verify"}).json()["data"]["brief"]
    assert verified["auto_apply_active"] is True
    paused = _post(agent, f"{base}/review", {"decision": "pause", "note": "Hold on"}).json()["data"]["brief"]
    assert paused["auto_apply_active"] is False
    assert _post(agent, f"{base}/review", {"decision": "resume"}).json()["data"]["brief"]["auto_apply_active"] is True

    edited = _put(alice, "/api/job-brief", {**BRIEF, "must_have_skills": ["Python", "FastAPI"]}).json()["data"]["brief"]
    assert edited["status"] == "draft" and edited["auto_apply_enabled"] is False and edited["verified"] is False
    row = db.scalar(select(JobBrief).where(JobBrief.user_id == alice.user.id))
    db.refresh(row)
    assert row.consent_revoked_at is not None

    # Revoking is always allowed.
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    _put(alice, "/api/job-brief/auto-apply", {"enabled": True, "consent": svc.STANDING_CONSENT})
    off = _put(alice, "/api/job-brief/auto-apply", {"enabled": False})
    assert off.json()["data"]["brief"]["auto_apply_enabled"] is False


def _job(db, title, *, skills, host="mock.applyxai.test", city="Bengaluru"):
    job = Job(
        platform="board", external_id=uuid.uuid4().hex[:12], title=title, company="Mock Employer", city=city,
        job_url=f"https://{host}/jobs/{uuid.uuid4().hex[:6]}", required_skills=skills, employment_type="Full-time",
        description=f"{title} role", listing_status="active",
    )
    db.add(job)
    return job


def _verified_setup(alice, agent, db, *, consent: bool, cap: int = 5, sources=("catalogue",)):
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", {**BRIEF, "sources": list(sources)}).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    if consent:
        resp = _put(alice, "/api/job-brief/auto-apply", {
            "enabled": True, "consent": svc.STANDING_CONSENT, "min_score": 75, "daily_cap": cap,
        })
        assert resp.status_code == 200, resp.text
    base = f"/api/staff/candidates/{alice.user.id}/brief"
    assert _post(agent, f"{base}/review", {"decision": "verify"}).status_code == 200
    return base


def test_search_requires_a_verified_current_brief(alice, agent, ready):
    base = f"/api/staff/candidates/{alice.user.id}/brief"
    assert _post(agent, f"{base}/search").status_code == 404  # no brief yet
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    blocked = _post(agent, f"{base}/search")
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "BRIEF_NOT_VERIFIED"


def test_search_scores_without_consent_and_prepares_nothing(alice, agent, db, ready):
    db.add(UserProfile(user_id=alice.user.id, skills=["Python"], experience_years=4)) if not db.scalar(
        select(UserProfile).where(UserProfile.user_id == alice.user.id)) else None
    good = _job(db, "Python Developer", skills=["Python"])
    bad = _job(db, "Head Chef", skills=["Cooking"], city="Mumbai")
    db.commit()
    base = _verified_setup(alice, agent, db, consent=False)
    # Pause automatic preparing so this test verifies score-only mode.
    assert _post(agent, f"{base}/review", {"decision": "pause"}).status_code == 200
    run = _post(agent, f"{base}/search")
    assert run.status_code == 200, run.text
    data = run.json()["data"]
    assert data["auto_apply"] is False and data["scanned"] == 2 and data["matched"] == 1
    assert data["applied"] == 0 and data["prepared"] == 0
    assert any("paused" in note.lower() for note in data["notes"])
    assert data["results"][0]["title"] == "Python Developer"
    matches = {m.job_id: m for m in db.scalars(select(JobMatch).where(JobMatch.user_id == alice.user.id)).all()}
    assert matches[good.id].score >= 75 and matches[bad.id].score < 40
    assert matches[good.id].engine_version == "brief-1"
    assert db.scalar(select(ApplicationPreparation).where(ApplicationPreparation.user_id == alice.user.id)) is None
    # The candidate can see what the agent did.
    assert alice.get("/api/job-brief").json()["data"]["runs"][0]["matched"] == 1


def _approve_mock_destination(db):
    db.add(ApplicationDestination(
        host="mock.applyxai.test", employer_name="Mock Employer", capability="authorized_browser", mock_only=True,
        automation_allowed=False, permission_status="approved", enabled=True, integration_method="local_mock",
        operations="validate_destination,prepare_application", data_categories="job_reference,resume_reference",
    ))


def test_standing_consent_prepares_every_match_without_a_daily_cap(alice, agent, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id))
    if profile is None:
        profile = UserProfile(user_id=alice.user.id)
        db.add(profile)
    profile.skills = ["Python"]
    profile.experience_years = 4
    profile.master_data = {"common_answers": [
        {"key": "work_auth", "answer": "Yes"}, {"key": "when_join", "answer": "2026-12-20"},
    ]}
    _approve_mock_destination(db)
    first = _job(db, "Python Developer", skills=["Python"])
    second = _job(db, "Senior Python Developer", skills=["Python"])
    blocked = _job(db, "Python Developer", skills=["Python"], host="unapproved.example.org")
    db.commit()
    # Even with a small daily_cap saved, searching prepares every match (no daily limit).
    base = _verified_setup(alice, agent, db, consent=True, cap=2)

    run = _post(agent, f"{base}/search").json()["data"]
    assert run["auto_apply"] is True and run["matched"] == 3
    by_outcome = {}
    for item in run["results"]:
        by_outcome.setdefault(item["outcome"], []).append(item)
        assert item["reason"] != "Daily limit reached."
    # Mock destination packages are prepared/confirmed locally — never counted as live "applied".
    assert run["prepared"] == 2 and run["applied"] == 0 and len(by_outcome["prepared"]) == 2
    assert all("mock confirmation" in (item.get("reason") or "").lower() for item in by_outcome["prepared"])
    # The job on an unknown employer host is doubtful: it gets no resume until the agent approves it.
    assert len(by_outcome["needs_approval"]) == 1
    waiting = by_outcome["needs_approval"][0]
    assert waiting["preparation_id"] is None
    approved = _post(agent, f"/api/staff/candidates/{alice.user.id}/jobs/{waiting['job_id']}/approve", {"note": "checked"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["data"]["result"]["outcome"] in {"prepared", "applied"}  # every match now has a package
    assert "matched" not in by_outcome or all(item["reason"] != "Daily limit reached." for item in by_outcome.get("matched", []))

    applied = db.scalars(select(ApplicationPreparation).where(
        ApplicationPreparation.user_id == alice.user.id, ApplicationPreparation.idempotency_key.like("auto-%"),
    )).all()
    assert len(applied) == 3
    done = [p for p in applied if p.status == "agent_approved"]
    assert done, "packages are approved by the candidate (standing) and the agent"
    from backend.app.models import ApplicationPreparationApproval
    approvals = db.scalars(select(ApplicationPreparationApproval).where(
        ApplicationPreparationApproval.preparation_id == done[0].id)).all()
    assert {a.role for a in approvals} == {"candidate", "agent"}
    assert any(a.consent_text.startswith("standing-consent:") for a in approvals)
    from backend.app.models import ApplicationExecutionAuthorization
    auth = db.scalars(select(ApplicationExecutionAuthorization).where(
        ApplicationExecutionAuthorization.candidate_user_id == alice.user.id)).all()
    assert auth and all(a.statement.startswith("standing-consent:") for a in auth)
    assert all(a.status == "consumed" for a in auth)
    # Prefilled answers are labelled as such, not as typed by the candidate.
    answers = {item["key"]: item for item in done[0].answers}
    assert answers["work_authorization"]["answer"] == "yes"
    assert answers["notice_period"]["answer"] == "30 days"
    assert answers["notice_period"]["source"] == "master_profile_standing_consent"

    # A second run starts nothing new: every job already has an application in progress.
    again = _post(agent, f"{base}/search").json()["data"]
    assert again["applied"] == 0 and again["prepared"] == 0
    assert not any("daily limit" in n.lower() for n in again["notes"])
    assert db.scalars(select(JobSearchRun).where(JobSearchRun.user_id == alice.user.id)).all().__len__() == 2
    del first, second, blocked


def test_missing_required_answers_stop_auto_apply_for_that_job(alice, agent, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id))
    if profile is None:
        db.add(UserProfile(user_id=alice.user.id, skills=["Python"]))
    _approve_mock_destination(db)
    _job(db, "Python Developer", skills=["Python"])
    db.commit()
    base = _verified_setup(alice, agent, db, consent=True)
    run = _post(agent, f"{base}/search").json()["data"]
    assert run["applied"] == 0 and run["prepared"] == 1
    item = run["results"][0]
    assert item["outcome"] == "needs_input" and "work authorization" in item["reason"]
    row = db.scalar(select(ApplicationPreparation).where(ApplicationPreparation.user_id == alice.user.id))
    assert row.candidate_approval_status != "approved"  # nothing is approved on guessed answers


def test_sending_the_brief_approves_packages_waiting_for_the_candidate(alice, agent, db, ready, monkeypatch):
    from backend.app.services import application_preparation_service as prep
    from backend.app.models import ApplicationPreparationApproval

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    if db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id)) is None:
        db.add(UserProfile(user_id=alice.user.id, skills=["Python"]))
    job = _job(db, "Python Developer", skills=["Python"])
    db.commit()
    row = prep.create_draft(db, alice.user, job.id, "manual-key-0001")
    row = prep.prepare(db, alice.user, row.id)
    open_keys = [i["key"] for i in row.answers if i["required"] and not i["answer"]]
    if open_keys:
        kinds = {i["key"]: i["answer_type"] for i in row.answers}
        row = prep.save_answers(
            db, alice.user, row.id, [{"key": k, "answer": "yes" if kinds[k] == "yes_no" else "30"} for k in open_keys],
        )
    db.commit()
    assert row.status == "ready_for_candidate_review" and row.candidate_approval_status == "none"

    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200

    db.refresh(row)
    assert row.candidate_approval_status == "approved" and row.status == "agent_review_pending"
    approval = db.scalar(select(ApplicationPreparationApproval).where(
        ApplicationPreparationApproval.preparation_id == row.id, ApplicationPreparationApproval.role == "candidate"))
    assert approval.consent_text.startswith("standing-consent:brief:")
    # The agent can now review it; approving the package is not the same as submitting it.
    reviewed = prep.agent_review(db, agent.user, row.id, decision="approve", expected_version=row.version)
    assert reviewed.status == "agent_approved" and reviewed.agent_approval_status == "approved"


def test_a_package_with_open_required_answers_is_not_approved_by_the_brief(alice, agent, db, ready, monkeypatch):
    from backend.app.services import application_preparation_service as prep

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    if db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id)) is None:
        db.add(UserProfile(user_id=alice.user.id, skills=["Python"]))
    job = _job(db, "Python Developer", skills=["Python"])
    db.commit()
    row = prep.create_draft(db, alice.user, job.id, "manual-key-0002")
    row = prep.prepare(db, alice.user, row.id)
    db.commit()
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    db.refresh(row)
    assert row.candidate_approval_status != "approved"


def _selected_package(db, alice, key):
    from backend.app.services import application_preparation_service as prep

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id))
    if profile is None:
        profile = UserProfile(user_id=alice.user.id)
        db.add(profile)
    profile.skills = ["Python"]
    job = _job(db, "Python Developer", skills=["Python"])
    db.commit()
    row = prep.create_draft(db, alice.user, job.id, key)
    db.commit()
    return row


def test_agent_applies_the_sent_brief_to_a_package_that_was_only_selected(alice, agent, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0001")
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id))
    profile.master_data = {"common_answers": [{"key": "work_auth", "answer": "Yes"}, {"key": "when_join", "answer": "2026-12-20"}]}
    db.commit()
    url = f"/api/staff/application-preparations/{row.id}/use-brief"
    assert _post(agent, url).json()["error"]["code"] == "BRIEF_NOT_SENT"

    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    detail = agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]
    assert detail["brief_can_approve"] is True and detail["candidate_approval_status"] == "none"

    done = _post(agent, url)
    assert done.status_code == 200, done.text
    assert done.json()["data"]["candidate_approval_status"] == "approved"
    assert done.json()["data"]["status"] == "agent_review_pending"
    db.refresh(row)
    assert {a["key"]: a["answer"] for a in row.answers}["work_authorization"] == "yes"
    assert agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]["brief_can_approve"] is False


def test_unprepared_package_shows_the_candidates_master_resume_and_all_resumes(alice, agent, db, ready):
    from backend.app.models import Resume

    row = _selected_package(db, alice, "selected-key-0003")
    for name, default in (("Master", True), ("Backup", False)):
        db.add(Resume(
            user_id=alice.user.id, name=name, filename=f"{name}.pdf", storage_path=f"x/{uuid.uuid4().hex}.pdf",
            file_type="pdf", file_size=10, is_default=default,
        ))
    db.commit()
    data = agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]
    assert data["original_resume"]["name"] == "Master" and data["original_resume"]["fallback"] is True
    assert [r["name"] for r in data["candidate_resumes"]] == ["Master", "Backup"]
    assert data["candidate_resumes"][0]["is_default"] is True


def test_agent_asks_for_missing_answers_in_chat_and_the_reply_is_saved(alice, agent, db, ready, monkeypatch):
    from backend.app.services import application_preparation_service as prep

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0004")
    row = prep.prepare(db, alice.user, row.id)
    db.commit()
    ask = _post(agent, f"/api/staff/application-preparations/{row.id}/ask-candidate")
    assert ask.status_code == 200, ask.text
    message = ask.json()["data"]["message"]
    request = message["meta"]["answer_request"]
    assert request["status"] == "open"
    assert [q["key"] for q in request["questions"]] == ["notice_period", "work_authorization", "availability"]

    seen = {m["id"]: m for m in alice.get("/api/support/thread").json()["data"]["messages"]}
    assert message["id"] in seen
    url = f"/api/support/answer-requests/{message['id']}"
    assert _post(alice, url, {"answers": [{"key": "notice_period", "answer": "30 days"}]}).status_code == 422
    answered = _post(alice, url, {"answers": [
        {"key": "notice_period", "answer": "30 days"}, {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-20"},
    ]})
    assert answered.status_code == 200, answered.text
    db.refresh(row)
    saved = {a["key"]: a for a in row.answers}
    assert saved["notice_period"]["answer"] == "30 days" and saved["availability"]["answer"] == "2026-12-20"
    assert all(saved[k]["verification_status"] == "candidate_confirmed" for k in ("notice_period", "work_authorization", "availability"))
    assert row.status == "ready_for_candidate_review"

    thread = agent.get(f"/api/staff/candidates/{alice.user.id}/chat").json()["data"]["messages"]
    assert any(m["sender"] == "user" and "30 days" in m["body"] for m in thread)
    assert _post(alice, url, {"answers": [{"key": "notice_period", "answer": "x"}]}).status_code == 409
    nothing = _post(agent, f"/api/staff/application-preparations/{row.id}/ask-candidate")
    assert nothing.status_code == 409 and nothing.json()["error"]["code"] == "NOTHING_TO_ASK"


def test_answers_the_candidate_already_stated_in_their_profile_are_not_flagged_as_unconfirmed(alice, agent, db, ready, monkeypatch):
    from sqlalchemy.orm.attributes import flag_modified
    from backend.app.services import application_preparation_service as prep

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0005")
    row = prep.prepare(db, alice.user, row.id)
    answers = [dict(item) for item in row.answers]
    for item in answers:
        if item["required"]:
            item.update(answer="yes", source="master_profile_standing_consent", verification_status="profile_prefilled")
    row.answers = answers
    flag_modified(row, "answers")
    db.commit()
    data = agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]
    assert data["unsupported"] == []
    nothing = _post(agent, f"/api/staff/application-preparations/{row.id}/ask-candidate")
    assert nothing.status_code == 409 and nothing.json()["error"]["code"] == "NOTHING_TO_ASK"


def test_a_stale_invalidated_package_is_approved_from_the_brief_and_keeps_its_answers(alice, agent, db, ready, monkeypatch):
    from backend.app.services import application_preparation_service as prep

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0005")
    row = prep.prepare(db, alice.user, row.id)
    row = prep.save_answers(db, alice.user, row.id, [
        {"key": "notice_period", "answer": "45"}, {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-31"},
    ])
    # The state an earlier version left behind: approval invalidated, package sent back to the candidate.
    row.status, row.candidate_approval_status, row.version = "candidate_changes_requested", "invalidated", 2
    db.commit()
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    detail = agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]
    assert detail["brief_can_approve"] is True
    done = _post(agent, f"/api/staff/application-preparations/{row.id}/use-brief")
    assert done.status_code == 200, done.text
    assert done.json()["data"]["candidate_approval_status"] == "approved"
    db.refresh(row)
    assert {a["key"]: a["answer"] for a in row.answers}["notice_period"] == "45"


def test_agent_can_run_only_after_both_approvals_and_the_readiness_checks(alice, agent, db, ready, monkeypatch):
    from backend.app.services import application_preparation_service as prep

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0006")
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == alice.user.id))
    profile.master_data = {"common_answers": [{"key": "work_auth", "answer": "Yes"}, {"key": "when_join", "answer": "2026-12-20"}]}
    db.commit()
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    assert _post(agent, f"/api/staff/application-preparations/{row.id}/use-brief").status_code == 200

    def readiness():
        return agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]["run_readiness"]

    run = lambda: _post(agent, "/api/staff/application-executions/run", {"preparation_id": str(row.id)})  # noqa: E731
    assert readiness()["ready"] is False and "both" in readiness()["reason"]
    assert run().json()["error"]["code"] == "NOT_READY"

    db.refresh(row)
    prep.agent_review(db, agent.user, row.id, decision="approve", expected_version=row.version)
    db.commit()
    # Both approved, but the employer destination is not approved yet.
    state = readiness()
    assert state["ready"] is False and state["manual_only"] is True and "by hand" in state["reason"].lower()
    assert run().json()["error"]["code"] == "NOT_READY"

    _approve_mock_destination(db)
    db.commit()
    assert readiness()["ready"] is True
    done = run()
    assert done.status_code == 200, done.text
    assert done.json()["data"]["status"] in {"submission_pending_confirmation", "submitted"}
    after = readiness()
    assert after["ready"] is False and after["run_id"]
    detail = agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]
    assert detail["stage"] == "simulated"  # a mock destination never counts as applied
    assert detail["pipeline"]["stages"][4]["state"] == "attention"
    assert run().json()["error"]["code"] == "NOT_READY"


def test_agent_cannot_run_without_the_candidates_sent_brief(alice, agent, db, ready, monkeypatch):
    from backend.app.services import application_preparation_service as prep

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0007")
    row = prep.prepare(db, alice.user, row.id)
    row = prep.save_answers(db, alice.user, row.id, [
        {"key": "notice_period", "answer": "30"}, {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-31"},
    ])
    prep.candidate_approve(db, alice.user, row.id, prep.CONSENT, expected_version=row.version)
    prep.send_to_agent(db, alice.user, row.id)
    prep.agent_review(db, agent.user, row.id, decision="approve", expected_version=row.version)
    _approve_mock_destination(db)
    db.commit()
    state = agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]["run_readiness"]
    assert state["ready"] is False and "job brief" in state["reason"]


def test_agent_cannot_apply_the_brief_when_the_candidate_has_not_stated_an_answer(alice, agent, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0002")
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    blocked = _post(agent, f"/api/staff/application-preparations/{row.id}/use-brief")
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "NEEDS_CANDIDATE"
    db.refresh(row)
    assert row.candidate_approval_status != "approved"


def test_approve_and_run_verifies_scrapes_and_prepares_without_candidate_approval(alice, agent, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    # Candidate does NOT give standing consent or approve packages individually.
    html = """<html><head><script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Python Developer",
     "hiringOrganization":{"@type":"Organization","name":"Acme Labs"},
     "jobLocation":{"@type":"Place","address":{"addressLocality":"Bengaluru","addressCountry":"India"}},
     "description":"Python FastAPI Postgres backend engineer","url":"https://in.indeed.com/viewjob?jk=abc123"}
    </script></head><body></body></html>"""
    from backend.app.models import JobSource
    from backend.app.services import job_discovery
    # Keep only indeed-india enabled for a fast deterministic test.
    job_discovery.ensure_builtin_sources(db)
    for src in db.scalars(select(JobSource)).all():
        src.enabled = (src.key == "indeed-india")
    db.commit()
    run = svc.approve_and_run(db, agent.user, alice.user.id, scrape_boards=True, board_fetcher=lambda _url: html)
    assert run["status"] == "completed"
    assert run["scanned"] >= 1 and run["matched"] >= 1
    assert any("Searched 1 enabled job board" in n for n in run["notes"])
    brief = db.scalar(select(JobBrief).where(JobBrief.user_id == alice.user.id))
    assert brief.status == "verified"


def test_manual_board_sources_are_selectable(alice, agent, db, ready):
    keys = {item["key"] for item in svc.available_sources(db)}
    assert {"naukri", "indeed-india", "foundit", "shine", "linkedin", "aicte-internship"} <= keys


def test_excluded_companies_never_score(alice, db):
    brief = JobBrief(user_id=alice.user.id, role_titles=["Python Developer"], must_have_skills=["Python"],
                     companies_exclude=["Mock"], sources=["catalogue"], history=[])
    job = Job(platform="board", external_id="x1", title="Python Developer", company="Mock Employer",
              required_skills=["Python"])
    scored = svc.score_job(brief, None, None, job)
    assert scored["score"] == 0 and scored["confidence"] == "insufficient"


def _profile(db, user):
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
    profile.skills = ["Python", "FastAPI", "SQL"]
    profile.preferred_roles = ["Backend Engineer"]
    profile.preferred_locations = ["Pune"]
    profile.experience_years = 4
    db.commit()


def test_suggest_works_before_the_earlier_steps(alice):
    assert _post(alice, "/api/job-brief/suggest").status_code == 200


def test_suggest_falls_back_to_the_profile_without_ai(alice, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.ai_service.ai_available", lambda *a, **k: False)
    _profile(db, alice.user)
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    data = _post(alice, "/api/job-brief/suggest").json()["data"]
    assert data["source"] == "profile"
    sug = data["suggestion"]
    assert sug["role_titles"] == ["Backend Engineer"] and sug["locations"] == ["Pune"]
    assert sug["must_have_skills"] == ["Python", "FastAPI", "SQL"]
    assert (sug["experience_min"], sug["experience_max"]) == (3, 6)
    assert "salary_min" not in sug and "companies_include" not in sug
    # Nothing is saved until the candidate saves the form.
    assert alice.get("/api/job-brief").json()["data"]["brief"]["role_titles"] == []


def test_suggest_uses_ai_but_keeps_only_valid_values(alice, db, ready, monkeypatch):
    monkeypatch.setattr("backend.app.services.ai_service.ai_available", lambda *a, **k: True)
    monkeypatch.setattr("backend.app.services.application_context.build_context", lambda *a, **k: "Resume text")
    monkeypatch.setattr(
        "backend.app.services.ai_service.complete",
        lambda *a, **k: '```json\n{"role_titles": ["Platform Engineer"], "work_settings": ["remote", "Moon"], '
                        '"experience_min": 9, "experience_max": 2, "salary_min": 5000000, "notice_period_days": 45, '
                        '"description": "I want to build platforms."}\n```',
    )
    _profile(db, alice.user)
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    data = _post(alice, "/api/job-brief/suggest").json()["data"]
    sug = data["suggestion"]
    assert data["source"] == "ai"
    assert sug["role_titles"] == ["Platform Engineer"]  # the model wins over the profile
    assert sug["work_settings"] == ["Remote"]  # invalid option dropped, case fixed
    assert "salary_min" not in sug  # never suggested
    assert sug["notice_period_days"] == 45 and sug["description"] == "I want to build platforms."
    assert (sug["experience_min"], sug["experience_max"]) == (3, 6)  # inverted model range rejected, profile kept
    assert sug["must_have_skills"] == ["Python", "FastAPI", "SQL"]


def test_package_shows_five_stages_and_asks_the_agent_for_a_required_portal_login(alice, agent, db, ready, monkeypatch):
    from backend.app.models import EmployerPortal, PortalAccountTask

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *a, **k: False)
    row = _selected_package(db, alice, "selected-key-0008")
    portal = EmployerPortal(host="careers.acme.example", account_policy="required")
    db.add(portal)
    db.flush()
    task = PortalAccountTask(candidate_user_id=alice.user.id, portal_id=portal.id, job_ids=[str(row.job_id)], status="needed")
    db.add(task)
    db.commit()

    def pipeline():
        return agent.get(f"/api/staff/application-preparations/{row.id}").json()["data"]["pipeline"]

    state = pipeline()
    assert [s["key"] for s in state["stages"]] == ["searched", "verified", "matched", "resume", "applied"]
    assert state["stages"][0]["state"] == "done"
    assert state["stages"][4]["state"] == "attention" and "careers.acme.example" in state["stages"][4]["detail"]
    assert state["stages"][4]["label"] == "Apply"
    assert state.get("submitted") is False
    assert state["credentials"]["blocking"] is True and state["credentials"]["task_id"] == str(task.id)
    assert state["apply_url"] and state["register_url"]

    done = _post(agent, f"/api/internal/portals/tasks/{task.id}/complete", {"username": "cand@example.com", "password": "s3cret-pass"})
    assert done.status_code == 200, done.text
    assert pipeline()["credentials"] is None


def _verified_brief_with_jobs(alice, agent, db):
    db.add(UserProfile(user_id=alice.user.id, skills=["Python"], experience_years=4)) if not db.scalar(
        select(UserProfile).where(UserProfile.user_id == alice.user.id)) else None
    _job(db, "Python Developer", skills=["Python"])
    db.commit()
    return _verified_setup(alice, agent, db, consent=False)


def test_verifying_a_brief_starts_the_first_search_for_the_agent(alice, agent, db, ready, monkeypatch):
    from backend.app.core.config import settings
    started = []
    monkeypatch.setattr(settings, "BRIEF_AUTO_SEARCH_ON_VERIFY", True)
    monkeypatch.setattr(svc, "_background_search_worker", lambda *args: started.append(args))
    assert _post(alice, "/api/job-brief/questions/confirm").status_code == 200
    assert _put(alice, "/api/job-brief", BRIEF).status_code == 200
    assert _post(alice, "/api/job-brief/submit").status_code == 200
    base = f"/api/staff/candidates/{alice.user.id}/brief"
    assert _post(agent, f"{base}/review", {"decision": "verify"}).status_code == 200
    assert len(started) == 1
    assert db.scalar(select(JobSearchRun).where(JobSearchRun.user_id == alice.user.id)).status == "running"


def test_scheduled_search_runs_when_due_and_not_when_paused_or_recent(alice, agent, db, ready):
    from datetime import timedelta
    _verified_brief_with_jobs(alice, agent, db)
    brief = db.scalar(select(JobBrief).where(JobBrief.user_id == alice.user.id))
    first = svc.run_scheduled_searches(db, scrape_boards=False)
    assert first["started"] == 1
    # Just searched: not due again.
    assert svc.run_scheduled_searches(db, scrape_boards=False)["started"] == 0
    db.refresh(brief)
    brief.last_search_at = svc._now() - timedelta(hours=30)
    brief.agent_paused = True
    db.commit()
    assert svc.run_scheduled_searches(db, scrape_boards=False)["started"] == 0
    brief.agent_paused = False
    db.commit()
    assert svc.run_scheduled_searches(db, scrape_boards=False)["started"] == 1
    assert len(db.scalars(select(JobSearchRun).where(JobSearchRun.user_id == alice.user.id)).all()) == 2


def test_failed_scheduled_search_alerts_the_agent_and_stops_after_repeated_failures(alice, agent, db, ready, monkeypatch):
    from datetime import timedelta
    from backend.app.models import Notification
    _verified_brief_with_jobs(alice, agent, db)

    def boom(*_a, **_k):
        raise RuntimeError("board unreachable")

    monkeypatch.setattr(svc, "_execute_search_run", boom)
    now = svc._now()
    for n in range(3):
        result = svc.run_scheduled_searches(db, now=now + timedelta(hours=2 * n), scrape_boards=False)
        assert result["failed"] == 1, result
    runs = db.scalars(select(JobSearchRun).where(JobSearchRun.user_id == alice.user.id)).all()
    assert [r.status for r in runs] == ["failed"] * 3
    alerts = db.scalars(select(Notification).where(Notification.user_id == agent.user.id, Notification.type == "job_search_failed")).all()
    assert len(alerts) == 3 and "board unreachable" in alerts[0].body
    # Three failures in a row: it is left alone and the agent is told once.
    later = now + timedelta(hours=10)
    assert svc.run_scheduled_searches(db, now=later, scrape_boards=False)["given_up"] == 1
    assert svc.run_scheduled_searches(db, now=later, scrape_boards=False)["given_up"] == 1
    stopped = db.scalars(select(Notification).where(Notification.user_id == agent.user.id, Notification.title == "Scheduled searches stopped")).all()
    assert len(stopped) == 1
