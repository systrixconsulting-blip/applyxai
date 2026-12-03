"""Phase 13.1 cancellation, revocation, and event history."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.application_execution import (
    ApplicationExecutionAttempt,
    ApplicationExecutionAuthorization,
    ApplicationExecutionEvent,
    ApplicationExecutionIntervention,
)
from backend.app.models.base import utcnow
from backend.app.services import application_execution_service as execution
from backend.app.services import playwright_runtime as runtime
from backend.app.services.execution_orchestrator import AdapterResult, _finish, resume
from backend.tests.test_application_execution import _ready, _user


def _queue(db, monkeypatch, email):
    user, agent, row, resume_id = _ready(db, monkeypatch, email=email)
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, f"cancel-{uuid.uuid4().hex[:12]}")
    return user, agent, granted, request


def _events(db, request_id):
    return list(db.scalars(select(ApplicationExecutionEvent).where(
        ApplicationExecutionEvent.request_id == request_id
    ).order_by(ApplicationExecutionEvent.created_at.asc())).all())


def _mark(db, request, status, owner="worker-a"):
    request.status = status
    request.lease_owner = owner
    request.lease_expires_at = utcnow() + timedelta(seconds=60)
    db.add(ApplicationExecutionAttempt(
        request_id=request.id, attempt_number=1, status=status, worker_name=owner,
        started_at=utcnow(), lease_token=owner,
    ))
    db.flush()


def test_queued_cancel_records_previous_status(db, monkeypatch):
    user, _agent, granted, request = _queue(db, monkeypatch, "q-cancel@example.com")
    stopped = execution.cancel_execution(db, user, request.id)
    assert stopped.status == "cancelled"
    assert stopped.lease_owner == ""
    assert stopped.simulated_confirmation is False
    history = _events(db, request.id)
    cancelled = [item for item in history if item.to_status == "cancelled"]
    assert cancelled[-1].from_status == "queued"
    assert cancelled[-1].actor_type == "candidate"
    assert cancelled[-1].correlation_id
    again = execution.cancel_execution(db, user, request.id)
    assert again.status == "cancelled"
    assert len([item for item in _events(db, request.id) if item.to_status == "cancelled"]) == 1
    auth = db.get(ApplicationExecutionAuthorization, granted.id)
    assert auth.status == "consumed"
    other = _user(db, "other-cancel@example.com")
    with pytest.raises(AppError) as denied:
        execution.cancel_execution(db, other, request.id)
    assert denied.value.status_code == 404


def test_claimed_cancel_blocks_navigation(db, monkeypatch):
    user, _agent, _granted, request = _queue(db, monkeypatch, "claimed-cancel@example.com")
    _mark(db, request, "claimed")
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", True)
    stopped = execution.cancel_execution(db, user, request.id)
    assert stopped.status == "cancelled"
    assert stopped.lease_owner == ""
    assert runtime.context_for(str(request.id)) is None
    with pytest.raises(AppError) as lost:
        from backend.app.services import playwright_worker_service as workers
        workers.execute(db, "worker-a", request.id, "http://127.0.0.1:9", "success")
    assert lost.value.code == "LEASE_LOST"
    assert db.get(type(request), request.id).simulated_confirmation is False


def test_cancel_after_navigation_is_uncertain(db, monkeypatch):
    user, _agent, _granted, request = _queue(db, monkeypatch, "nav-cancel@example.com")
    _mark(db, request, "navigating")
    stopped = execution.cancel_execution(db, user, request.id)
    assert stopped.status == "outcome_uncertain"
    assert stopped.outcome_uncertain is True
    assert stopped.simulated_confirmation is False
    assert stopped.lease_owner == ""
    event = _events(db, request.id)[-1]
    assert event.from_status == "navigating"
    assert event.to_status == "outcome_uncertain"
    attempt = db.scalar(select(ApplicationExecutionAttempt).where(ApplicationExecutionAttempt.request_id == request.id))
    assert attempt.status == "outcome_uncertain"


def test_assigned_agent_and_admin_can_cancel_unassigned_cannot(db, monkeypatch):
    user, agent, _granted, request = _queue(db, monkeypatch, "agent-cancel@example.com")
    stranger = _user(db, "stranger-agent@example.com")
    from backend.app.models import StaffMember, StaffMemberRole
    db.add(StaffMember(user_id=stranger.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.flush()
    with pytest.raises(AppError) as denied:
        execution.cancel_assigned(db, stranger, request.id)
    assert denied.value.status_code == 403
    stopped = execution.cancel_assigned(db, agent, request.id)
    assert stopped.status == "cancelled"
    assert _events(db, request.id)[-1].actor_type == "internal_agent"
    user2, _agent2, _granted2, request2 = _queue(db, monkeypatch, "admin-cancel@example.com")
    admin = _user(db, "super-cancel@example.com")
    admin.is_admin = True
    db.flush()
    emergency = execution.cancel_assigned(db, admin, request2.id)
    assert emergency.status == "cancelled"
    assert _events(db, request2.id)[-1].actor_type == "super_admin"
    assert user2.id == request2.candidate_user_id


def test_revocation_before_and_after_claim_and_during_navigation(db, monkeypatch):
    user, _agent, granted, request = _queue(db, monkeypatch, "revoke-queue@example.com")
    revoked = execution.revoke_authorization(db, user, granted.id)
    assert revoked.status == "revoked"
    assert db.get(type(request), request.id).status == "cancelled"
    user2, _agent2, granted2, request2 = _queue(db, monkeypatch, "revoke-claim@example.com")
    _mark(db, request2, "claimed", owner="worker-b")
    execution.revoke_authorization(db, user2, granted2.id)
    fresh = db.get(type(request2), request2.id)
    assert fresh.status == "cancelled"
    assert fresh.lease_owner == ""
    assert db.get(type(granted2), granted2.id).status == "revoked"
    user3, _agent3, granted3, request3 = _queue(db, monkeypatch, "revoke-nav@example.com")
    _mark(db, request3, "navigating", owner="worker-c")
    execution.revoke_authorization(db, user3, granted3.id)
    navigating = db.get(type(request3), request3.id)
    assert navigating.status == "outcome_uncertain"
    assert navigating.simulated_confirmation is False
    assert db.get(type(granted3), granted3.id).status == "revoked"


def test_revocation_during_intervention_rejects_resume(db, monkeypatch):
    user, _agent, granted, request = _queue(db, monkeypatch, "revoke-pause@example.com")
    paused = execution.run_mock(db, user, request.id, "intervention")
    assert paused.status == "human_intervention_required"
    execution.revoke_authorization(db, user, granted.id)
    fresh = db.get(type(request), request.id)
    assert fresh.status == "outcome_uncertain"
    open_rows = db.scalar(select(func.count()).select_from(ApplicationExecutionIntervention).where(
        ApplicationExecutionIntervention.request_id == request.id,
        ApplicationExecutionIntervention.status == "open",
    ))
    assert open_rows == 0
    with pytest.raises(AppError):
        resume(db, user, fresh)
    assert fresh.simulated_confirmation is False


def test_confirmation_and_cancellation_cannot_both_win(db, monkeypatch):
    user, _agent, granted, request = _queue(db, monkeypatch, "race-cancel@example.com")
    _mark(db, request, "executing", owner="owner-1")
    execution.cancel_execution(db, user, request.id)
    with pytest.raises(AppError) as lost:
        _finish(db, request, "owner-1", AdapterResult(outcome="simulated"))
    assert lost.value.code == "LEASE_LOST"
    assert db.get(type(request), request.id).simulated_confirmation is False
    user2, _agent2, granted2, request2 = _queue(db, monkeypatch, "race-confirm@example.com")
    _mark(db, request2, "executing", owner="owner-2")
    finished = _finish(db, request2, "owner-2", AdapterResult(outcome="simulated"))
    assert finished.status == "submission_pending_confirmation"
    assert finished.simulated_confirmation is True
    late = execution.cancel_execution(db, user2, request2.id)
    assert late.status == "submission_pending_confirmation"
    assert late.simulated_confirmation is True
    assert late.outcome_uncertain is False
    event = [item for item in _events(db, request2.id) if item.to_status == "submission_pending_confirmation"][-1]
    assert event.from_status == "executing"
    assert event.worker_name == "owner-2"
    user3, _agent3, granted3, request3 = _queue(db, monkeypatch, "race-revoke@example.com")
    _mark(db, request3, "executing", owner="owner-3")
    execution.revoke_authorization(db, user3, granted3.id)
    with pytest.raises(AppError):
        _finish(db, request3, "owner-3", AdapterResult(outcome="simulated"))
    assert db.get(type(request3), request3.id).status == "outcome_uncertain"
    assert db.get(type(request3), request3.id).simulated_confirmation is False
    del granted
