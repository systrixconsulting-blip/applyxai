"""MP-S5.06–12 engine, provider, memory, QC, account, vertical workflow tests."""

from __future__ import annotations

import uuid

import pytest

from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiTask
from backend.app.services import ai_workforce_account as account
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_memory as memory
from backend.app.services import ai_workforce_provider as provider
from backend.app.services import ai_workforce_vertical as vertical
from backend.app.services.ai_workforce_registry import ensure_registry


@pytest.fixture
def workforce_on(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    monkeypatch.setattr(config_module.settings, "JOB_SIGNUP_AUTOMATION_ENABLED", False)


def _user(db, email: str = "wf@example.com", *, workforce_mode: bool = True):
    from backend.app.models import User
    from backend.app.core.security import hash_password
    from backend.app.services import ai_workforce_mode as mode_svc

    user = User(email=email, password_hash=hash_password("correct horse battery"), is_active=True, is_verified=True)
    db.add(user)
    db.flush()
    if workforce_mode:
        mode_svc.assign_operating_mode(
            db,
            candidate_user_id=user.id,
            operating_mode="WORKFORCE",
            assigned_by_user_id=user.id,
            reason="test harness",
            enabled_workers=None,
            workforce_eligible=True,
        )
        mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    return user


def test_provider_mock_never_silent_live(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module

    user = _user(db)
    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_manager_plan",
            messages=[{"role": "user", "content": "I want a DevOps role"}],
            response_schema={"required": ["tasks", "target_titles"], "properties": {"tasks": {"type": "array"}, "target_titles": {"type": "array"}}},
            candidate_user_id=user.id,
        ),
    )
    assert resp.mode == provider.ProviderMode.MOCK
    assert resp.billable is False
    assert resp.content["tasks"]

    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    with pytest.raises(AppError) as err:
        provider.resolve_mode()
    assert err.value.code == "BUDGET_EXHAUSTED"


def test_budget_zero_blocks_live_even_if_flag_on(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(task_key="x", messages=[{"role": "user", "content": "hi"}]),
        )
    assert err.value.code in {"BUDGET_EXHAUSTED", "LIVE_PROVIDER_UNAVAILABLE"}


def test_invalid_model_output_rejected(db, workforce_on):
    user = _user(db, "schema@example.com")
    with pytest.raises(AppError) as err:
        # Force validate_schema failure by calling internal helper via empty required field after mock
        provider._validate_schema({"a": 1}, {"required": ["missing"], "properties": {}})
    assert err.value.code == "INVALID_MODEL_OUTPUT"


def test_cyclic_dependency_rejected(db, workforce_on):
    user = _user(db, "cycle@example.com")
    ensure_registry(db)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="x")
    a = engine.create_task(db, workflow=wf, worker_key="profile_analyst", task_type="a", idempotency_key="a")
    b = engine.create_task(db, workflow=wf, worker_key="job_discovery", task_type="b", idempotency_key="b")
    engine.add_dependency(db, task=b, depends_on=a)
    with pytest.raises(AppError) as err:
        engine.add_dependency(db, task=a, depends_on=b)
    assert err.value.code == "CYCLIC_DEPENDENCY"


def test_cross_candidate_dependency_rejected(db, workforce_on):
    u1 = _user(db, "c1@example.com")
    u2 = _user(db, "c2@example.com")
    ensure_registry(db)
    w1 = engine.create_workflow(db, candidate_user_id=u1.id, goal_summary="a")
    w2 = engine.create_workflow(db, candidate_user_id=u2.id, goal_summary="b")
    t1 = engine.create_task(db, workflow=w1, worker_key="profile_analyst", task_type="a", idempotency_key="a")
    t2 = engine.create_task(db, workflow=w2, worker_key="job_discovery", task_type="b", idempotency_key="b")
    with pytest.raises(AppError) as err:
        engine.add_dependency(db, task=t2, depends_on=t1)
    assert err.value.code == "ISOLATION_VIOLATION"


def test_task_claim_and_stale_worker(db, workforce_on):
    user = _user(db, "lease@example.com")
    ensure_registry(db)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="lease")
    task = engine.create_task(db, workflow=wf, worker_key="profile_analyst", task_type="build_profile_context", idempotency_key="p")
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="w1", candidate_user_id=user.id)
    assert claimed is not None and claimed.status == "RUNNING"
    with pytest.raises(AppError) as err:
        engine.complete_task(db, claimed, worker_name="other", fencing_token=claimed.fencing_token, output_json={"ok": True})
    assert err.value.code == "STALE_WORKER"
    engine.complete_task(db, claimed, worker_name="w1", fencing_token=claimed.fencing_token, output_json={"ok": True})
    assert claimed.status == "COMPLETED"


def test_memory_inference_cannot_become_verified_fact(db, workforce_on):
    user = _user(db, "mem@example.com")
    with pytest.raises(AppError) as err:
        memory.upsert_memory(
            db,
            candidate_user_id=user.id,
            memory_key="skill",
            memory_kind="verified_fact",
            value={"skill": "Python"},
            provenance="ai_inference",
        )
    assert err.value.code == "PROVENANCE_FORBIDDEN"


def test_account_guest_and_approval_matrix(db, workforce_on):
    user = _user(db, "acct@example.com")
    guest = account.prepare_registration(
        db, candidate_user_id=user.id, portal_key="mock-guest.applyxai.test",
        workflow_id=None, idempotency_key="g1", profile_fields={"email": user.email, "full_name": "A"},
    )
    assert guest["account_state"] == "NOT_REQUIRED"
    unsupported = account.prepare_registration(
        db, candidate_user_id=user.id, portal_key="workday.example",
        workflow_id=None, idempotency_key="u1", profile_fields={"email": user.email, "full_name": "A"},
    )
    assert unsupported["account_state"] == "MANUAL_REQUIRED"
    prep = account.prepare_registration(
        db, candidate_user_id=user.id, portal_key="mock.applyxai.test",
        workflow_id=None, idempotency_key="n1", profile_fields={"email": user.email, "full_name": "A"},
    )
    assert prep["approval_required"] is True
    approval = account.request_signup_approval(db, candidate_user_id=user.id, workflow_id=None, preview=prep["field_preview"])
    with pytest.raises(AppError):
        account.execute_mock_registration(
            db, candidate_user_id=user.id, workflow_id=None, portal_key="mock.applyxai.test",
            idempotency_key="n1", approval_id=None,
        )
    account.decide_approval(db, approval_id=approval.id, candidate_user_id=user.id, approve=True)
    attempt = account.execute_mock_registration(
        db, candidate_user_id=user.id, workflow_id=None, portal_key="mock.applyxai.test",
        idempotency_key="n1", approval_id=approval.id,
    )
    assert attempt.account_state == "VERIFICATION_REQUIRED"
    assert "password" not in str(attempt.evidence_json).lower()
    ready = account.complete_mock_verification(db, attempt_id=attempt.id, candidate_user_id=user.id, otp_present=True)
    assert ready.account_state == "READY"
    assert ready.evidence_json.get("live_ready") is False


def test_full_mock_vertical_workflow(db, workforce_on):
    user = _user(db, "vertical@example.com")
    result = vertical.start_and_run_vertical(db, user=user, objective="Seeking a DevOps Engineer role in Bengaluru")
    assert result["workflow_id"]
    statuses = {t["type"]: t["status"] for t in result["tasks"]}
    assert statuses.get("build_profile_context") == "COMPLETED"
    assert statuses.get("discover_jobs") == "COMPLETED"
    assert statuses.get("rank_jobs") == "COMPLETED"
    assert statuses.get("qc_eligibility") == "COMPLETED"
    assert statuses.get("resolve_account") == "COMPLETED"
    assert statuses.get("tailor_resume") == "COMPLETED"
    assert statuses.get("draft_cover_letter") == "COMPLETED"
    assert statuses.get("qc_documents") == "COMPLETED"
    assert statuses.get("prepare_application") == "COMPLETED"
    assert statuses.get("classify_recruiter_mail") == "COMPLETED"
    assert "Verified workflow status" in result["analyst_body"]
    # No fabricated live outcomes
    app_task = next(t for t in result["tasks"] if t["type"] == "prepare_application")
    assert app_task["output"].get("live") is False


def test_workforce_flag_blocks_engine(db, monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", False)
    user = _user(db, "off@example.com", workforce_mode=False)
    with pytest.raises(AppError) as err:
        engine.create_workflow(db, candidate_user_id=user.id, goal_summary="x")
    assert err.value.code == "WORKFORCE_DISABLED"


def test_qc_fail_blocks_dependents(db, workforce_on):
    user = _user(db, "qcblock@example.com")
    ensure_registry(db)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="qc")
    qc_task = engine.create_task(db, workflow=wf, worker_key="quality_control", task_type="qc_eligibility", idempotency_key="qc")
    nxt = engine.create_task(db, workflow=wf, worker_key="account_creation", task_type="resolve_account", idempotency_key="acc")
    engine.add_dependency(db, task=nxt, depends_on=qc_task, kind="quality_gate")
    engine.transition(db, qc_task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="w", candidate_user_id=user.id)
    engine.fail_task(
        db, claimed, worker_name="w", fencing_token=claimed.fencing_token,
        error_code="QC_FAIL", error_summary="fail", failure_class="quality", retry=False,
    )
    db.refresh(nxt)
    assert nxt.status == "BLOCKED"
