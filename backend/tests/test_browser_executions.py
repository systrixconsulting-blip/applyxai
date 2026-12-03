"""Phase 8 browser execution foundation. No website is contacted."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models import (
    AssignmentStatus,
    Institute,
    InstituteAssignment,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    StaffAssignmentScope,
    StaffAssignmentStatus,
    StaffCandidateAssignment,
    StaffMember,
    StaffMemberRole,
    User,
)
from backend.app.services import browser_execution_service as executions
from backend.app.services import browser_isolation
from backend.tests.conftest import PASSWORD, csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def secret_key(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)
    browser_isolation.reset_for_tests()


@pytest.fixture
def workers_on(monkeypatch):
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", True)
    monkeypatch.setattr(settings, "BROWSER_WORKER_CONCURRENCY", 2)
    monkeypatch.setattr(settings, "BROWSER_SOURCE_CONCURRENCY", 2)


def _user(db, email: str, *, admin: bool = False) -> User:
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True, is_admin=admin)
    db.add(user)
    db.flush()
    return user


def _candidate(db, email: str = "sam@example.com") -> User:
    user = _user(db, email)
    executions.grant_consent(db, user)
    return user


def test_contexts_and_credentials_stay_isolated(db, workers_on):
    first = _candidate(db, "one@example.com")
    second = _candidate(db, "two@example.com")
    stored = executions.store_credential(db, first, "portal", "secret-one")
    other = executions.list_credentials(db, second)
    assert other == []
    assert "secret-one" not in str(stored)
    left = executions.create_execution(db, first, candidate_id=first.id, idempotency_key="iso-left-001")
    right = executions.create_execution(db, second, candidate_id=second.id, idempotency_key="iso-right-001")
    claimed_left = executions.claim_next(db, "worker-a")
    executions.run_claimed(db, claimed_left)
    claimed_right = executions.claim_next(db, "worker-b")
    context = browser_isolation.open_context(claimed_right.context_id)
    context.cookies["owner"] = "two"
    assert browser_isolation.context_for(left.context_id) is None
    assert context.cookies == {"owner": "two"}
    browser_isolation.close_context(claimed_right.context_id)
    assert browser_isolation.context_for(claimed_right.context_id) is None
    with pytest.raises(Exception):
        executions.credential_for_execution(db, right, __import__("uuid").UUID(stored["id"]))


def test_authorization_and_tenant_boundaries(db, monkeypatch):
    monkeypatch.setattr(settings, "TENANT_ENFORCEMENT", True)
    candidate = _candidate(db)
    stranger = _user(db, "stranger@example.com")
    agent = _user(db, "agent@example.com")
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.flush()
    with pytest.raises(Exception) as denied:
        executions.create_execution(db, agent, candidate_id=candidate.id, idempotency_key="agent-denied-01")
    assert denied.value.status_code == 403
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=candidate.id,
        scope=StaffAssignmentScope.SUPPORT, status=StaffAssignmentStatus.ACTIVE,
    ))
    db.flush()
    created = executions.create_execution(db, agent, candidate_id=candidate.id, idempotency_key="agent-ok-0001")
    assert created.staff_user_id == agent.id
    assignment = db.scalar(
        __import__("sqlalchemy").select(StaffCandidateAssignment).where(
            StaffCandidateAssignment.staff_user_id == agent.id
        )
    )
    assignment.status = StaffAssignmentStatus.REVOKED
    db.flush()
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", True)
    claimed = executions.claim_next(db, "worker-a")
    assert claimed is None
    assert db.get(type(created), created.id).status.value == "cancelled"
    with pytest.raises(Exception) as hidden:
        executions.cancel_execution(db, stranger, created.id)
    assert hidden.value.status_code == 404
    left = Institute(name="Harbor", email="h@example.com", status=InstituteStatus.ACTIVE)
    right = Institute(name="North", email="n@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([left, right])
    db.flush()
    member = _user(db, "dean@example.com")
    db.add(InstituteMember(institute_id=left.id, user_id=member.id, role=InstituteMemberRole.ADMIN, status="active"))
    db.add(InstituteAssignment(
        institute_id=left.id, candidate_email=candidate.email, student_user_id=candidate.id,
        status=AssignmentStatus.ACTIVE,
    ))
    db.flush()
    with pytest.raises(Exception) as wrong_campus:
        executions.create_execution(
            db, member, candidate_id=candidate.id, idempotency_key="campus-wrong-01", institute=right,
        )
    assert wrong_campus.value.status_code == 404
    owned = executions.create_execution(
        db, member, candidate_id=candidate.id, idempotency_key="campus-owned-2", institute=left,
    )
    other = executions.create_execution(
        db, candidate, candidate_id=candidate.id, idempotency_key="campus-other-1",
    )
    visible = {item["id"] for item in executions.list_executions(db, member, institute=left)}
    assert str(owned.id) in visible
    assert str(other.id) not in visible
    assert member.is_admin is False


def test_queue_recovery_retry_timeout_and_cancel(db, workers_on, monkeypatch):
    monkeypatch.setattr(settings, "BROWSER_MAX_ATTEMPTS", 2)
    candidate = _candidate(db)
    first = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="queue-dup-0001")
    again = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="queue-dup-0001")
    assert again.id == first.id
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", False)
    assert executions.claim_next(db, "worker-a") is None
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", True)
    claimed = executions.claim_next(db, "worker-a")
    executions.note_external_attempt(db, claimed)
    claimed.lease_expires_at = NOW - timedelta(seconds=1)
    claimed.started_at = NOW
    claimed.status = claimed.status
    from backend.app.models.browser import BrowserExecutionStatus
    claimed.status = BrowserExecutionStatus.RUNNING
    db.flush()
    assert executions.recover(db, NOW) == 1
    assert claimed.status == BrowserExecutionStatus.FAILED
    assert claimed.failure_category == "uncertain_external"
    assert claimed.outcome_uncertain is True
    second = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="queue-retry-001")
    lost = executions.claim_next(db, "worker-a")
    lost.status = BrowserExecutionStatus.RUNNING
    lost.lease_expires_at = NOW - timedelta(seconds=1)
    lost.started_at = NOW
    lost.external_submitted = False
    db.flush()
    executions.recover(db, NOW)
    assert lost.status == BrowserExecutionStatus.RETRYING
    lost.attempt_count = lost.max_attempts
    lost.status = BrowserExecutionStatus.RUNNING
    lost.lease_expires_at = NOW - timedelta(seconds=1)
    db.flush()
    executions.recover(db, NOW)
    assert lost.status == BrowserExecutionStatus.FAILED
    timed = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="queue-timeout-1")
    running = executions.claim_next(db, "worker-a")
    running.status = BrowserExecutionStatus.RUNNING
    running.started_at = NOW - timedelta(seconds=running.timeout_seconds + 5)
    running.lease_expires_at = NOW + timedelta(minutes=5)
    db.flush()
    executions.recover(db, NOW)
    assert running.status == BrowserExecutionStatus.EXPIRED
    live = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="queue-cancel-01")
    executions.cancel_execution(db, candidate, live.id)
    assert live.status == BrowserExecutionStatus.CANCELLED
    executions.drain_worker(db, "worker-a")
    parked = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="queue-drain-001")
    assert executions.claim_next(db, "worker-a") is None
    assert parked.status == BrowserExecutionStatus.QUEUED
    assert second.id != first.id


def test_human_intervention_pauses_and_does_not_collect_secrets(db, workers_on, caplog):
    caplog.set_level("INFO", logger="applyxai.browser")
    candidate = _candidate(db)
    captcha = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="human-captcha-1")
    executions.claim_next(db, "worker-a")
    paused = executions.pause_for_human(db, captcha, "captcha")
    assert paused["status"] == "waiting_for_human"
    mfa = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="human-mfa-0001")
    assert executions.pause_for_human(db, mfa, "mfa")["status"] == "waiting_for_human"
    otp = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="human-otp-0001")
    executions.pause_for_human(db, otp, "otp")
    resumed = executions.resume_execution(db, candidate, otp.id, "human_confirmed")
    assert resumed["status"] == "queued"
    assert "otp" not in resumed["result_ref"]
    expired = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="human-expire-01")
    executions.pause_for_human(db, expired, "otp")
    from sqlalchemy import select
    from backend.app.models.browser import BrowserIntervention
    row = db.scalar(select(BrowserIntervention).where(BrowserIntervention.execution_id == expired.id))
    row.expires_at = NOW - timedelta(seconds=1)
    db.flush()
    with pytest.raises(Exception) as blocked:
        executions.resume_execution(db, candidate, expired.id, "human_confirmed")
    assert blocked.value.code == "INTERVENTION_EXPIRED"
    blocked_site = executions.create_execution(db, candidate, candidate_id=candidate.id, idempotency_key="human-block-001")
    stopped = executions.pause_for_human(db, blocked_site, "website_prohibits")
    assert stopped["status"] == "failed"
    assert stopped["failure_category"] == "website_prohibits"
    blob = " ".join(record.getMessage() + repr(record.__dict__) for record in caplog.records)
    assert "secret" not in blob


def test_api_hides_secrets_and_workers_stay_disabled(app, db, monkeypatch):
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", False)
    user = _user(db, "sam@example.com")
    db.commit()
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": user.email, "password": PASSWORD}).status_code == 200
    headers = csrf_headers(client)
    stored = client.post(
        "/api/browser-executions/credentials",
        json={"label": "portal", "secret": "secret-value"},
        headers=headers,
    )
    assert stored.status_code == 201
    assert "secret-value" not in stored.text
    listed = client.get("/api/browser-executions/credentials")
    assert "secret-value" not in listed.text
    assert listed.json()["data"]["items"][0]["configured"] is True
    missing = client.post("/api/browser-executions/consent", json={"granted": True}, headers=headers)
    assert missing.status_code == 200
    created = client.post(
        "/api/browser-executions",
        json={"idempotency_key": "api-created-01", "candidate_id": str(user.id)},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    execution_id = created.json()["data"]["id"]
    stranger = _user(db, "other@example.com")
    db.commit()
    other = TestClient(app, raise_server_exceptions=False)
    assert other.post("/api/auth/login", json={"email": stranger.email, "password": PASSWORD}).status_code == 200
    stolen = other.get(f"/api/browser-executions/{execution_id}")
    assert stolen.status_code == 404
    health = client.get("/api/admin/browser-workers/health")
    assert health.status_code == 403
    assert executions.claim_next(db, "worker-a") is None


def test_local_claim_loop_stays_within_the_configured_limit(db, monkeypatch):
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", True)
    monkeypatch.setattr(settings, "BROWSER_WORKER_CONCURRENCY", 4)
    monkeypatch.setattr(settings, "BROWSER_SOURCE_CONCURRENCY", 4)
    candidate = _candidate(db)
    for index in range(8):
        executions.create_execution(
            db, candidate, candidate_id=candidate.id, idempotency_key=f"load-{index:04d}-key",
        )
    started = datetime.now(timezone.utc)
    completed = 0
    while completed < 8:
        claimed = None
        for slot in range(4):
            item = executions.claim_next(db, f"worker-{slot}")
            if item is None:
                continue
            executions.run_claimed(db, item)
            claimed = item
            completed += 1
        if claimed is None and completed < 8:
            break
    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
    assert completed == 8
    assert elapsed < 10
    snapshot = executions.metrics(db)
    assert snapshot["completed"] == 8
    assert snapshot["workers_enabled"] is True
    assert snapshot["concurrency_limit"] == 4
