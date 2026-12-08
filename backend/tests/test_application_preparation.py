"""Phase 10 preparation workflow. No application is submitted."""

import uuid
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from backend.app.core.database import build_engine
from backend.app.core.security import hash_password
from backend.app.models import (
    AssignmentStatus, Institute, InstituteAssignment, InstituteStatus, Job, Resume, StaffAssignmentScope,
    StaffAssignmentStatus, StaffCandidateAssignment, StaffMember, StaffMemberRole, User, UserProfile,
)
from backend.app.services import application_preparation_service as prep
from backend.tests.conftest import PASSWORD

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def _user(db, email):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    return user


def _job(db, experience_min=2, required_skills=None):
    job = Job(
        platform="board", external_id=uuid.uuid4().hex[:12], title="Backend Engineer", company="Acme",
        required_skills=["Python"] if required_skills is None else required_skills,
        experience_min=experience_min, city="Bengaluru",
    )
    db.add(job)
    db.flush()
    return job


def test_duplicate_prevention_eligibility_and_manual_preparation(db, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    user = _user(db, "ada@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=4, summary="Backend engineer",
                       education=["B.Tech"], work_history=["Acme intern"], preferred_locations=["Bengaluru"]))
    resume = Resume(user_id=user.id, name="Original", filename="cv.pdf", storage_path=f"resumes/{uuid.uuid4().hex}.pdf",
                    file_type="pdf", file_size=10, is_default=True)
    db.add(resume)
    db.flush()
    job = _job(db)
    first = prep.create_draft(db, user, job.id, "prep-key-0001")
    again = prep.create_draft(db, user, job.id, "prep-key-0001")
    other_key = prep.create_draft(db, user, job.id, "prep-key-0002")
    assert first.id == again.id == other_key.id
    assert first.status == "job_selected"
    missing = _user(db, "blank@example.com")
    bare = prep.create_draft(db, missing, job.id, "prep-key-blank")
    assessed_blank = prep.assess(db, missing, bare.id)
    experience = next(item for item in assessed_blank.assessment["items"] if item["dimension"] == "experience")
    assert experience["result"] == "unknown"
    row = prep.prepare(db, user, first.id)
    assert row.package["provider"] == "manual"
    assert row.package["ai_live"] is False
    assert row.package["not_submitted"] is True
    assert row.package["relevant_skills"] == ["Python"]
    assert row.package["employment_history"] == ["Acme intern"]
    assert row.source_resume_id == resume.id
    assert resume.storage_path.endswith(".pdf")
    assert "storage_path" not in row.customized_resume
    assert prep.grounded_skills(["Python", "Kubernetes"], ["Python"]) == ["Python"]
    with __import__("pytest").raises(Exception) as bad:
        prep.save_answers(db, user, row.id, [{"key": "work_authorization", "answer": "maybe"}])
    assert bad.value.status_code == 422
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "30 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-20"},
    ])
    with __import__("pytest").raises(Exception) as consent:
        prep.candidate_approve(db, user, row.id, "approve everything")
    assert consent.value.status_code == 422
    approved = prep.candidate_approve(db, user, row.id, prep.CONSENT)
    assert approved.candidate_approval_status == "approved"
    assert approved.status == "candidate_approved"
    stranger = _user(db, "other@example.com")
    with __import__("pytest").raises(Exception) as hidden:
        prep.get_for_candidate(db, stranger, row.id)
    assert hidden.value.status_code == 404
    withdrawn = prep.withdraw_approval(db, user, row.id)
    assert withdrawn.status == "ready_for_candidate_review"
    prep.candidate_approve(db, user, row.id, prep.CONSENT)
    with __import__("pytest").raises(Exception) as no_agent:
        prep.send_to_agent(db, user, row.id)
    assert no_agent.value.status_code == 409


def test_agent_review_is_assignment_bound_and_notes_stay_internal(db, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    user = _user(db, "sam@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=3, summary="Engineer"))
    job = _job(db, experience_min=None, required_skills=[])
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, "agent-flow-01").id)
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "15 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-15"},
    ])
    prep.candidate_approve(db, user, row.id, prep.CONSENT)
    agent = _user(db, "agent@example.com")
    other = _user(db, "agent2@example.com")
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.add(StaffMember(user_id=other.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.flush()
    with __import__("pytest").raises(Exception):
        prep.agent_review(db, agent, row.id, decision="approve")
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=user.id, scope=StaffAssignmentScope.SUPPORT,
        status=StaffAssignmentStatus.ACTIVE,
    ))
    db.flush()
    sent = prep.send_to_agent(db, user, row.id)
    assert sent.staff_user_id == agent.id
    with __import__("pytest").raises(Exception) as denied:
        prep.get_for_agent(db, other, row.id)
    assert denied.value.status_code == 403
    reviewed = prep.agent_review(db, agent, row.id, decision="approve", note="internal only")
    assert reviewed.status == "agent_approved"
    assert reviewed.submitted if False else reviewed.package["not_submitted"] is True
    candidate_events = prep.events_for(db, user, row.id, internal=False)
    assert all(event["action"] != "internal_note" for event in candidate_events)
    agent_events = prep.events_for(db, agent, row.id, internal=True)
    assert any(event["action"] == "internal_note" for event in agent_events)
    changed = prep.save_answers(db, user, row.id, [{"key": "notice_period", "answer": "45 days"}])
    assert changed.version == 2
    # The candidate's own edit is their approval of the new version. The agent has to review it again.
    assert changed.candidate_approval_status == "approved"
    assert changed.agent_approval_status == "none"
    assert changed.status == "agent_review_pending"
    with __import__("pytest").raises(Exception):
        prep.cancel(db, user, prep.cancel(db, user, changed.id).id)


def test_revision_0046_drops_only_preparation_tables(tmp_path):
    url = f"sqlite:///{(tmp_path / 'phase10.db').as_posix()}"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE institutes (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE jobs (id CHAR(32) PRIMARY KEY, title VARCHAR(500) NOT NULL)"))
        conn.execute(text("CREATE TABLE resumes (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("INSERT INTO jobs (id, title) VALUES ('job1', 'Keep me')"))
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = url
    command.stamp(cfg, "0045")
    command.upgrade(cfg, "0046")
    assert "application_preparations" in inspect(engine).get_table_names()
    command.downgrade(cfg, "0045")
    names = set(inspect(engine).get_table_names())
    assert "application_preparations" not in names
    with engine.connect() as conn:
        assert conn.execute(text("SELECT title FROM jobs")).scalar_one() == "Keep me"
    engine.dispose()
    build_engine(url).dispose()


def test_institute_preparation_list_stays_inside_the_institute(db):
    left = Institute(name="Left", email="left@example.com", status=InstituteStatus.ACTIVE)
    right = Institute(name="Right", email="right@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([left, right])
    candidate = _user(db, "student@example.com")
    member = _user(db, "member@example.com")
    job = _job(db)
    db.add(InstituteAssignment(
        institute_id=left.id, candidate_email=candidate.email, student_user_id=candidate.id,
        status=AssignmentStatus.ACTIVE,
    ))
    db.flush()
    row = prep.create_for_assigned_student(db, member, left, candidate.id, job.id, "inst-key-0001")
    assert prep.list_for_institute(db, right) == []
    assert prep.list_for_institute(db, left)[0]["id"] == row.id
    with __import__("pytest").raises(Exception) as missing:
        prep.create_for_assigned_student(db, member, right, candidate.id, job.id, "inst-key-0002")
    assert missing.value.status_code == 404


def test_http_candidate_cannot_read_another_preparation(db, app, make_user):
    from fastapi.testclient import TestClient

    from backend.app.core.cookies import CSRF_COOKIE, CSRF_HEADER

    owner = make_user("owner-prep@example.com", client=TestClient(app))
    other = make_user("other-prep@example.com", client=TestClient(app))
    job = _job(db)
    db.commit()
    created = owner.post(
        "/api/application-preparations",
        json={"job_id": str(job.id), "idempotency_key": "http-key-0001"},
        headers={CSRF_HEADER: owner.cookies.get(CSRF_COOKIE, "")},
    )
    assert created.status_code == 200, created.text
    body = created.json()["data"] if "data" in created.json() else created.json()
    assert body["submitted"] is False
    assert body["status"] == "job_selected"
    hidden = other.get(f"/api/application-preparations/{body['id']}")
    assert hidden.status_code == 404
    review = _job(db, required_skills=[])
    review.verification_status = "needs_review"
    db.commit()
    blocked = owner.post(
        "/api/application-preparations",
        json={"job_id": str(review.id), "idempotency_key": "http-key-review"},
        headers={CSRF_HEADER: owner.cookies.get(CSRF_COOKIE, "")},
    )
    assert blocked.status_code == 404


def test_outdated_version_cannot_be_approved_and_notes_stay_split(db, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    user = _user(db, "version@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=3, summary="Engineer"))
    job = _job(db, experience_min=None, required_skills=[])
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, "version-flow-1").id)
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "15 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-15"},
    ])
    db.commit()
    db.expire_all()
    stored = {item["key"]: item["answer"] for item in prep.get_for_candidate(db, user, row.id)["answers"]}
    assert stored["notice_period"] == "15 days"
    with __import__("pytest").raises(Exception) as stale:
        prep.candidate_approve(db, user, row.id, prep.CONSENT, expected_version=row.version + 1)
    assert stale.value.status_code == 409
    prep.candidate_approve(db, user, row.id, prep.CONSENT, expected_version=row.version)
    agent = _user(db, "version-agent@example.com")
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=user.id, scope=StaffAssignmentScope.SUPPORT,
        status=StaffAssignmentStatus.ACTIVE,
    ))
    db.flush()
    prep.send_to_agent(db, user, row.id)
    with __import__("pytest").raises(Exception) as agent_stale:
        prep.agent_review(db, agent, row.id, decision="approve", expected_version=row.version + 3)
    assert agent_stale.value.status_code == 409
    prep.agent_review(db, agent, row.id, decision="changes", note="Confirm the start date", internal_note="private doubt")
    visible = prep.events_for(db, user, row.id, internal=False)
    assert any(event["detail"].get("correction") == "Confirm the start date" for event in visible)
    assert all("private doubt" not in str(event["detail"]) for event in visible)
    private = prep.events_for(db, agent, row.id, internal=True)
    assert any(event["action"] == "internal_note" and "private doubt" in str(event["detail"]) for event in private)
    overview = prep.admin_overview(db)
    assert overview["submitted"] == 0
    assert "answers" not in overview
    assert all("note" not in event["detail"] for event in overview["recent_events"])


def test_customized_pdf_preserves_the_original_and_stays_private(db, monkeypatch, tmp_path):
    from pypdf import PdfReader

    from backend.app.core.config import get_settings
    from backend.app.services import resume_service

    monkeypatch.setattr(get_settings(), "STORAGE_DIR", tmp_path)
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    user = _user(db, "pdf@example.com")
    other = _user(db, "pdf-other@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=4, summary="Backend engineer", work_history=["Acme intern"]))
    original = resume_service.text_pdf(["Original resume", "Python", "Acme intern"])
    stored = resume_service.save_generated_pdf(
        db, user, filename="original.pdf", data=original, name="Original", metadata={"generated_by": "upload"},
    )
    stored.is_default = True
    before = (tmp_path / stored.storage_path).read_bytes()
    job = _job(db)
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, "pdf-flow-0001").id)
    assert (tmp_path / stored.storage_path).read_bytes() == before
    generated_id = row.customized_resume["customized_resume_id"]
    generated = db.get(Resume, __import__("uuid").UUID(generated_id))
    assert generated.id != stored.id
    assert generated.name.startswith("Original updated for")
    assert "updated for" in generated.filename
    assert "storage_path" not in prep.get_for_candidate(db, user, row.id)["customized_resume"]
    pdf_text = "\n".join(page.extract_text() or "" for page in PdfReader(str(tmp_path / generated.storage_path)).pages)
    assert "Original resume" in pdf_text
    assert "Python" in pdf_text
    assert "Acme intern" in pdf_text
    assert "Kubernetes" not in pdf_text
    assert "Backend Engineer" in pdf_text or "Acme" in pdf_text
    assert generated.file_size > 500
    assert generated.ai_metadata["preparation_id"] == str(row.id)
    assert generated.ai_metadata["version"] == row.version
    assert "Original resume" in (row.customized_resume.get("customized_text") or "")
    payload = prep.public_row(row, include_internal=False)
    rendered = __import__("json").dumps(payload, default=str)
    assert generated.storage_path not in rendered
    assert "storage_path" not in payload["customized_resume"]
    with __import__("pytest").raises(Exception) as other_candidate:
        prep.get_for_candidate(db, other, row.id)
    assert other_candidate.value.status_code == 404
    with __import__("pytest").raises(Exception) as hidden:
        from backend.app.services.resume_service import get_resume
        get_resume(db, other, generated.id)
    assert hidden.value.status_code == 404


def test_monitoring_counts_follow_the_versioned_workflow(db, monkeypatch):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    user = _user(db, "monitor@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=3, summary="Engineer"))
    job = _job(db, experience_min=None, required_skills=[])
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, "monitor-flow-1").id)
    assert row.status == "validation_required"
    assert prep.admin_overview(db)["validation_required"] == 1
    assert prep.admin_overview(db)["submitted"] == 0
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "15 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-20"},
    ])
    prep.candidate_approve(db, user, row.id, prep.CONSENT, expected_version=row.version)
    agent = _user(db, "monitor-agent@example.com")
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=user.id, scope=StaffAssignmentScope.SUPPORT,
        status=StaffAssignmentStatus.ACTIVE,
    ))
    db.flush()
    prep.send_to_agent(db, user, row.id)
    assert prep.admin_overview(db)["agent_review_pending"] == 1
    prep.agent_review(db, agent, row.id, decision="changes", note="Confirm the date", internal_note="private", expected_version=row.version)
    prep.prepare(db, user, row.id)
    changed = prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "20 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-21"},
    ])
    assert changed.version == 2
    # No second approval is asked for: the candidate's edit approved the new version and sent it to the agent.
    assert changed.candidate_approval_status == "approved"
    assert changed.status == "agent_review_pending"
    assert prep.admin_overview(db)["invalidated_approvals"] == 0
    approved = prep.agent_review(db, agent, row.id, decision="approve", expected_version=changed.version)
    overview = prep.admin_overview(db)
    assert approved.status == "agent_approved"
    assert overview["submitted"] == 0
    assert overview["invalidated_approvals"] == 0
    history = prep.get_for_candidate(db, user, row.id)["approvals"]
    assert any(item["invalidated"] and item["role"] == "candidate" for item in history)
    assert overview["ai_live_results"] == 0
    assert overview["manual_preparations"] >= 1
    assert overview["total"] == 1
    blob = str(overview)
    assert "private" not in blob
    assert "20 days" not in blob
    assert "storage_path" not in blob


def test_concurrent_candidate_approval_has_one_winner(tmp_path, monkeypatch):
    from threading import Thread
    from sqlalchemy.orm import sessionmaker

    from backend.app.core.database import build_engine
    from backend.app.models import Base

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    engine = build_engine(f"sqlite:///{(tmp_path / 'race.db').as_posix()}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = Session()
    user = _user(db, "race@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=3, summary="Engineer"))
    job = _job(db, experience_min=None, required_skills=[])
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, "race-flow-0001").id)
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "15 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-20"},
    ])
    db.commit()
    preparation_id, user_id, version = row.id, user.id, row.version
    db.close()
    results = []

    def once():
        session = Session()
        try:
            actor = session.get(User, user_id)
            prep.candidate_approve(session, actor, preparation_id, prep.CONSENT, expected_version=version)
            session.commit()
            results.append(200)
        except Exception as exc:
            session.rollback()
            results.append(getattr(exc, "status_code", f"{type(exc).__name__}:{exc}"))
        finally:
            session.close()

    workers = [Thread(target=once), Thread(target=once)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    assert sorted(item for item in results if item == 200) == [200], results
    check = Session()
    saved = prep.get_for_candidate(check, check.get(User, user_id), preparation_id)
    check.close()
    engine.dispose()
    assert sum(1 for item in saved["approvals"] if item["role"] == "candidate" and item["current"]) == 1


def test_ai_gateway_retries_records_usage_and_falls_back(db, monkeypatch):
    import httpx

    from backend.app.core.errors import AppError
    from backend.app.services import ai_service
    from backend.app.services.platform_settings_service import EffectiveAi

    cfg = EffectiveAi(True, "openai", "https://example.test/v1", "synthetic-key", {"fast": "m", "strong": "m"}, {"applications": True})
    monkeypatch.setattr(ai_service, "_retry_pause", lambda attempt: None)
    monkeypatch.setattr(ai_service, "assert_ai_base_url_safe", lambda url, provider="openai": url)

    def timeout_post(*args, **kwargs):
        raise httpx.TimeoutException("slow")

    monkeypatch.setattr(ai_service._http, "post", timeout_post)
    with __import__("pytest").raises(AppError) as timed_out:
        ai_service._openai_messages(cfg, "m", [{"role": "user", "content": "skill Python"}], 0, 20)
    assert timed_out.value.code == "AI_TIMEOUT"
    assert ai_service.last_call().attempts == 3
    assert ai_service.last_call().cost_recorded is False
    assert ai_service.last_call().cost_usd is None

    calls = {"n": 0}

    def unavailable_post(*args, **kwargs):
        calls["n"] += 1
        class Response:
            status_code = 503
            text = "unavailable"
            def json(self):
                return {}
        return Response()

    monkeypatch.setattr(ai_service._http, "post", unavailable_post)
    with __import__("pytest").raises(AppError) as unavailable:
        ai_service._openai_messages(cfg, "m", [{"role": "user", "content": "skill Python"}], 0, 20)
    assert unavailable.value.code == "AI_UNAVAILABLE"
    assert calls["n"] == 3

    def invalid_post(*args, **kwargs):
        class Response:
            status_code = 200
            text = "{}"
            def json(self):
                return {"choices": []}
        return Response()

    monkeypatch.setattr(ai_service._http, "post", invalid_post)
    with __import__("pytest").raises(AppError) as invalid:
        ai_service._openai_messages(cfg, "m", [{"role": "user", "content": "skill Python"}], 0, 20)
    assert invalid.value.code == "AI_ERROR"
    assert ai_service.last_call().attempts == 1

    def valid_post(*args, **kwargs):
        class Response:
            status_code = 200
            text = "{}"
            def json(self):
                return {"choices": [{"message": {"content": "Python"}}], "usage": {"prompt_tokens": 4, "completion_tokens": 1}}
        return Response()

    monkeypatch.setattr(ai_service._http, "post", valid_post)
    assert ai_service._openai_messages(cfg, "m", [{"role": "user", "content": "skill Python"}], 0, 20) == "Python"
    assert ai_service.last_call().prompt_tokens == 4
    assert ai_service.last_call().completion_tokens == 1
    assert ai_service.last_call().cost_recorded is True
    assert ai_service.last_call().cost_usd is not None
    assert ai_service.last_call().cost_usd >= 0

    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "backend.app.services.application_preparation_service.complete",
        lambda *args, **kwargs: "Invented employer Northwind for 9 years",
    )
    user = _user(db, "ai-fallback@example.com")
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=3, summary="Engineer"))
    job = _job(db, experience_min=None, required_skills=[])
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, "ai-fallback-01").id)
    assert row.package["provider"] == "manual"
    assert row.package["ai_live"] is False
    assert row.package["not_submitted"] is True
    assert "Northwind" not in row.package["profile_summary"]


def test_revision_0047_adds_only_the_approval_index(tmp_path):
    url = f"sqlite:///{(tmp_path / 'phase102.db').as_posix()}"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE users (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE institutes (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE jobs (id CHAR(32) PRIMARY KEY, title VARCHAR(500) NOT NULL)"))
        conn.execute(text("CREATE TABLE resumes (id CHAR(32) PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE applications (id CHAR(32) PRIMARY KEY, title VARCHAR(100))"))
        conn.execute(text("INSERT INTO jobs (id, title) VALUES ('job1', 'Keep me')"))
        conn.execute(text("INSERT INTO applications (id, title) VALUES ('app1', 'Automation')"))
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = url
    command.stamp(cfg, "0045")
    command.upgrade(cfg, "0047")
    command.downgrade(cfg, "0046")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT title FROM jobs")).scalar_one() == "Keep me"
        assert conn.execute(text("SELECT title FROM applications")).scalar_one() == "Automation"
    command.upgrade(cfg, "0047")
    engine.dispose()
