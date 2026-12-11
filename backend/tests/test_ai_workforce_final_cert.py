"""MP-S5 final local certification — security, transitions, ledger cross-path, feedback."""

from __future__ import annotations

import pytest

from backend.app.core.errors import AppError
from backend.app.core.security import hash_password
from backend.app.models import User
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_feedback as feedback
from backend.app.services import ai_workforce_ledger as ledger
from backend.app.services import ai_workforce_mode as mode_svc
from backend.app.services import ai_workforce_router as router
from backend.app.services import ai_workforce_specialists as specialists
from backend.app.services.ai_workforce_registry import ensure_registry


@pytest.fixture
def workforce_on(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)


def _user(db, email: str) -> User:
    user = User(email=email, password_hash=hash_password("correct horse battery"), is_active=True, is_verified=True)
    db.add(user)
    db.flush()
    return user


def _workforce_ready(db, user: User):
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="cert",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)


@pytest.mark.parametrize(
    "start,end",
    [
        ("STANDARD", "HYBRID"),
        ("STANDARD", "WORKFORCE"),
        ("HYBRID", "STANDARD"),
        ("HYBRID", "WORKFORCE"),
        ("WORKFORCE", "STANDARD"),
        ("WORKFORCE", "HYBRID"),
    ],
)
def test_all_mode_transitions(db, workforce_on, start, end):
    user = _user(db, f"{start.lower()}-{end.lower()}@example.com")
    if start != "STANDARD":
        mode_svc.assign_operating_mode(
            db,
            candidate_user_id=user.id,
            operating_mode=start,
            assigned_by_user_id=user.id,
            reason="start",
            enabled_workers=["career_analyst"] if start == "HYBRID" else None,
        )
        mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode=end,
        assigned_by_user_id=user.id,
        reason="transition",
        enabled_workers=["career_analyst", "resume_specialist"] if end == "HYBRID" else None,
    )
    cfg = mode_svc.ensure_config(db, user.id)
    assert cfg.operating_mode == end
    assert cfg.config_revision >= 2


def test_transition_cancels_waiting_approval(db, workforce_on):
    user = _user(db, "wait@example.com")
    _workforce_ready(db, user)
    ensure_registry(db)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="wait")
    task = engine.create_task(db, workflow=wf, worker_key="account_creation", task_type="resolve_account", idempotency_key="a")
    engine.transition(db, task, "QUEUED")
    engine.transition(db, task, "RUNNING")
    engine.transition(db, task, "WAITING_FOR_APPROVAL")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="STANDARD", assigned_by_user_id=user.id, reason="revert",
    )
    db.refresh(task)
    assert task.status == "CANCELLED"


def test_ledger_normalization_blocks_url_bypass(db, workforce_on):
    user = _user(db, "norm@example.com")
    ledger.claim(
        db,
        candidate_user_id=user.id,
        action_kind="portal_registration",
        resource_key="https://www.Mock.ApplyXAI.test/signup",
        idempotency_key="a",
        owner_system="STANDARD",
    )
    with pytest.raises(AppError) as err:
        ledger.claim(
            db,
            candidate_user_id=user.id,
            action_kind="portal_registration",
            resource_key="mock.applyxai.test",
            idempotency_key="b",
            owner_system="WORKFORCE",
        )
    assert err.value.code == "DUPLICATE_EXTERNAL_ACTION"


def test_ledger_claim_expiry_allows_reclaim(db, workforce_on):
    from datetime import timedelta

    from backend.app.models.base import utcnow

    user = _user(db, "expire@example.com")
    claim = ledger.claim(
        db,
        candidate_user_id=user.id,
        action_kind="application_submit",
        resource_key="job-expire",
        idempotency_key="e1",
        owner_system="WORKFORCE",
        ttl_minutes=1,
    )
    claim.expires_at = utcnow() - timedelta(minutes=1)
    db.flush()
    again = ledger.claim(
        db,
        candidate_user_id=user.id,
        action_kind="application_submit",
        resource_key="job-expire",
        idempotency_key="e2",
        owner_system="STANDARD",
    )
    assert again.id != claim.id


def test_cross_candidate_isolation_router(db, workforce_on):
    a = _user(db, "iso-a@example.com")
    b = _user(db, "iso-b@example.com")
    _workforce_ready(db, a)
    with pytest.raises(AppError):
        router.assert_workforce_dispatch(db, candidate_user_id=b.id, worker_key="career_analyst")


def test_feedback_rejects_fabricated_outcomes(db, workforce_on):
    user = _user(db, "fb@example.com")
    _workforce_ready(db, user)
    with pytest.raises(AppError) as err:
        feedback.record_feedback(
            db,
            candidate_user_id=user.id,
            feedback_kind="application_outcome",
            evidence_class="inference",
            comment="pretend success",
        )
    assert err.value.code == "FABRICATED_OUTCOME_FORBIDDEN"
    row = feedback.record_feedback(
        db,
        candidate_user_id=user.id,
        feedback_kind="job_relevance",
        rating=4,
        evidence_class="preference",
        comment="relevant",
    )
    assert row.rating == 4


def test_resume_specialist_persists_artifact(db, workforce_on):
    user = _user(db, "resume@example.com")
    _workforce_ready(db, user)
    out = specialists.resume_specialist_prepare(
        db, candidate_user_id=user.id, job_context={"title": "Engineer", "company": "Acme"},
    )
    assert out["persisted"] is True
    assert out["resume_id"]
    assert out["variant"]["fabricated"] is False


def test_standard_services_available_during_emergency(db, workforce_on):
    user = _user(db, "std-emer@example.com")
    mode_svc.set_emergency_suspension(db, suspended=True, reason="drill", actor_user_id=user.id)
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed
    mode_svc.set_emergency_suspension(db, suspended=False, reason="clear", actor_user_id=user.id)


def test_hybrid_qc_cannot_be_disabled(db, workforce_on):
    user = _user(db, "qc-force@example.com")
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="HYBRID",
        assigned_by_user_id=user.id,
        reason="no qc attempt",
        enabled_workers=["career_analyst"],
    )
    cfg = mode_svc.ensure_config(db, user.id)
    assert "quality_control" in cfg.enabled_workers
