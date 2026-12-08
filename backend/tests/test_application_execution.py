"""Phase 11 execution authorization. Mock destinations only."""

import threading
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import build_engine
from backend.app.core.errors import AppError
from backend.app.core.security import hash_password
from backend.app.models import (
    ApplicationDestination, ApplicationExecutionRequest, Job, StaffAssignmentScope, StaffAssignmentStatus,
    StaffCandidateAssignment, StaffMember, StaffMemberRole, User, UserProfile,
)
from backend.app.models.base import utcnow
from backend.app.services import application_execution_service as execution
from backend.app.services import application_preparation_service as prep
from backend.app.services import resume_service
from backend.tests.conftest import PASSWORD

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def _user(db, email):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    return user


def _destination(db, host="mock.applyxai.test", capability="authorized_browser"):
    from sqlalchemy import select
    row = db.scalar(select(ApplicationDestination).where(ApplicationDestination.host == host))
    if row is None:
        approved = host == "mock.applyxai.test" and capability == "authorized_browser"
        row = ApplicationDestination(
            host=host, employer_name="Mock Employer", capability=capability, mock_only=True, automation_allowed=False,
            permission_status="approved" if approved else "rejected", enabled=approved, integration_method="local_mock",
            operations="validate_destination,prepare_application" if approved else "",
            data_categories="job_reference,resume_reference" if approved else "",
        )
        db.add(row)
        db.flush()
    return row


def _ready(db, monkeypatch, email="exec@example.com", host="mock.applyxai.test"):
    monkeypatch.setattr("backend.app.services.application_preparation_service.ai_available", lambda *args, **kwargs: False)
    _destination(db, host=host, capability="authorized_browser")
    user = _user(db, email)
    db.add(UserProfile(user_id=user.id, skills=["Python"], experience_years=4, summary="Backend engineer"))
    original = resume_service.save_generated_pdf(
        db, user, filename="original.pdf", data=resume_service.text_pdf(["Python"]), name="Original", metadata={"generated_by": "upload"},
    )
    original.is_default = True
    job = Job(
        platform="board", external_id=uuid.uuid4().hex[:12], title="Platform Engineer", company="Mock Employer",
        city="Bengaluru", job_url=f"https://{host}/jobs/1", experience_min=None, required_skills=[],
    )
    db.add(job)
    db.flush()
    row = prep.prepare(db, user, prep.create_draft(db, user, job.id, uuid.uuid4().hex[:16]).id)
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "30 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-20"},
    ])
    prep.candidate_approve(db, user, row.id, prep.CONSENT, expected_version=row.version)
    agent = _user(db, f"agent-{email}")
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=user.id, scope=StaffAssignmentScope.SUPPORT,
        status=StaffAssignmentStatus.ACTIVE,
    ))
    db.flush()
    prep.send_to_agent(db, user, row.id)
    prep.agent_review(db, agent, row.id, decision="approve", expected_version=row.version)
    resume_id = uuid.UUID(row.customized_resume["customized_resume_id"])
    return user, agent, row, resume_id


def test_candidate_authorization_is_separate_from_approval(db, monkeypatch):
    user, agent, row, resume_id = _ready(db, monkeypatch)
    other = _user(db, "other-exec@example.com")
    authorization = execution.begin_authorization(db, user, row.id, resume_id)
    assert authorization.status == "awaiting_candidate_authorization"
    with pytest.raises(AppError) as other_user:
        execution.begin_authorization(db, other, row.id, resume_id)
    assert other_user.value.status_code == 404
    with pytest.raises(AppError) as agent_grant:
        execution.grant_authorization(db, agent, authorization.id, execution.STATEMENT)
    assert agent_grant.value.status_code == 404
    granted = execution.grant_authorization(db, user, authorization.id, execution.STATEMENT)
    assert granted.status == "authorized"
    request = execution.request_execution(db, user, granted.id, "exec-key-0001")
    finished = execution.run_mock(db, user, request.id, "success")
    assert finished.status == "submission_pending_confirmation"
    assert finished.simulated_confirmation is True
    assert finished.status != "submitted"
    assert finished.confirmation_ref.startswith("simulated:")
    assert finished.browser_execution_id is None
    overview = prep.admin_overview(db)
    assert overview["submitted"] == 0


def test_revoked_expired_and_stale_authorization_cannot_execute(db, monkeypatch):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="stale@example.com")
    waiting = execution.begin_authorization(db, user, row.id, resume_id)
    waiting.expires_at = utcnow() - timedelta(minutes=1)
    with pytest.raises(AppError) as expired:
        execution.grant_authorization(db, user, waiting.id, execution.STATEMENT)
    assert expired.value.code == "AUTHORIZATION_EXPIRED"
    waiting.expires_at = utcnow() + timedelta(hours=1)
    waiting.status = "awaiting_candidate_authorization"
    granted = execution.grant_authorization(db, user, waiting.id, execution.STATEMENT)
    execution.revoke_authorization(db, user, granted.id)
    with pytest.raises(AppError) as revoked:
        execution.request_execution(db, user, granted.id, "revoked-key-01")
    assert revoked.value.code == "AUTHORIZATION_INVALID"


def test_version_change_invalidates_authorization(db, monkeypatch):
    user, agent, row, resume_id = _ready(db, monkeypatch, email="version@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    prep.save_answers(db, user, row.id, [
        {"key": "notice_period", "answer": "45 days"},
        {"key": "work_authorization", "answer": "yes"},
        {"key": "availability", "answer": "2026-12-21"},
    ])
    assert db.get(type(granted), granted.id).status == "expired"
    with pytest.raises(AppError):
        execution.request_execution(db, user, granted.id, "stale-version-01")


def test_blocked_destination_duplicate_and_uncertain_retry(db, monkeypatch):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="block@example.com", host="linkedin.com")
    with pytest.raises(AppError) as blocked:
        execution.begin_authorization(db, user, row.id, resume_id)
    assert blocked.value.code == "DESTINATION_BLOCKED"
    user2, _agent2, row2, resume2 = _ready(db, monkeypatch, email="dup@example.com")
    granted = execution.grant_authorization(
        db, user2, execution.begin_authorization(db, user2, row2.id, resume2).id, execution.STATEMENT,
    )
    first = execution.request_execution(db, user2, granted.id, "dup-key-00001")
    with pytest.raises(AppError) as duplicate:
        execution.request_execution(db, user2, granted.id, "dup-key-00002")
    assert duplicate.value.code == "DUPLICATE_EXECUTION"
    uncertain = execution.run_mock(db, user2, first.id, "uncertain")
    assert uncertain.status == "outcome_uncertain"
    assert uncertain.outcome_uncertain is True
    assert uncertain.simulated_confirmation is False
    with pytest.raises(AppError) as retry:
        execution.run_mock(db, user2, first.id, "success")
    assert retry.value.code == "REVIEW_REQUIRED"
    execution.cancel_execution(db, user2, first.id)
    assert first.cancel_requested is True


def test_cancel_after_progress_is_uncertain(db, monkeypatch):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="cancel-progress@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, "cancel-progress-1")
    paused = execution.run_mock(db, user, request.id, "intervention")
    stopped = execution.cancel_execution(db, user, paused.id)
    assert stopped.status == "outcome_uncertain"
    assert stopped.cancel_requested is True
    assert stopped.simulated_confirmation is False


def test_mock_intervention_and_cancellation(db, monkeypatch):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="pause@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, "pause-key-0001")
    paused = execution.run_mock(db, user, request.id, "intervention")
    assert paused.status == "human_intervention_required"
    resolved = execution.resolve_intervention(db, user, paused.id, "human_confirmed")
    assert resolved.simulated_confirmation is True
    assert resolved.outcome_uncertain is False
    assert resolved.status == "submission_pending_confirmation"
    counts = execution.monitoring(db)
    assert counts["simulated_confirmations"] >= 1
    assert counts["confirmed_submissions"] == 0
    assert "answers" not in counts


def test_concurrent_claim_has_one_winner(tmp_path, monkeypatch):
    engine = build_engine(f"sqlite:///{tmp_path / 'exec.db'}")
    from backend.app.models import Base
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)
    db = Session()
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="race@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, "race-key-00001")
    db.commit()
    user_id, request_id = user.id, request.id
    db.close()
    results = []
    barrier = threading.Barrier(2)

    def claim():
        session = Session()
        try:
            barrier.wait(timeout=10)
            execution.run_mock(session, session.get(User, user_id), request_id, "success")
            session.commit()
            results.append("committed")
        except AppError:
            session.rollback()
            results.append("rejected")
        finally:
            session.close()

    threads = [threading.Thread(target=claim) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = Session()
    final = check.get(ApplicationExecutionRequest, request_id)
    assert results.count("committed") == 1
    assert results.count("rejected") == 1
    assert final.status == "submission_pending_confirmation"
    assert final.simulated_confirmation is True
    assert final.status != "submitted"
    check.close()


def test_revision_0048_upgrades_on_sqlite_from_0047(tmp_path):
    url = f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}"
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = url
    command.stamp(cfg, "0047")
    command.upgrade(cfg, "0048")
    command.downgrade(cfg, "0047")
    command.upgrade(cfg, "0048")


def test_uncertain_outcome_alerts_candidate_and_agent(db, monkeypatch):
    from sqlalchemy import select

    from backend.app.models import Notification

    user, agent, row, resume_id = _ready(db, monkeypatch, email="alert@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, "alert-key-00001")
    assert execution.run_mock(db, user, request.id, "uncertain").status == "outcome_uncertain"
    for who in (user, agent):
        rows = db.scalars(select(Notification).where(
            Notification.user_id == who.id, Notification.type == "application_run_failed")).all()
        assert len(rows) == 1, who.email
