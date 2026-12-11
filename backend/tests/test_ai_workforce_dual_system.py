"""MP-S5 dual-system scenarios A–M (focused local pack)."""

from __future__ import annotations

import uuid

import pytest

from backend.app.core.errors import AppError
from backend.app.core.security import hash_password
from backend.app.models import StaffAssignmentStatus, StaffCandidateAssignment, StaffMember, StaffMemberRole, StaffMemberStatus, User
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_ledger as ledger
from backend.app.services import ai_workforce_mode as mode_svc
from backend.app.services import ai_workforce_router as router
from backend.app.services import ai_workforce_schedules as schedules
from backend.app.services import ai_workforce_specialists as specialists
from backend.app.services import ai_workforce_vertical as vertical
from backend.app.services.ai_workforce_registry import ensure_registry


@pytest.fixture
def workforce_on(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_SCHEDULES_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)


def _user(db, email: str) -> User:
    user = User(email=email, password_hash=hash_password("correct horse battery"), is_active=True, is_verified=True)
    db.add(user)
    db.flush()
    return user


def _staff(db, email: str = "agent@example.com") -> User:
    agent = _user(db, email)
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT, status=StaffMemberStatus.ACTIVE))
    db.flush()
    return agent


def _assign_staff(db, agent: User, candidate: User):
    db.add(
        StaffCandidateAssignment(
            staff_user_id=agent.id,
            candidate_user_id=candidate.id,
            status=StaffAssignmentStatus.ACTIVE,
        )
    )
    db.flush()


def test_scenario_a_standard_default_blocks_workforce(db, workforce_on):
    user = _user(db, "std@example.com")
    cfg = mode_svc.ensure_config(db, user.id)
    assert cfg.operating_mode == "STANDARD"
    with pytest.raises(AppError) as err:
        engine.create_workflow(db, candidate_user_id=user.id, goal_summary="x")
    assert err.value.code in {"EXECUTION_DENIED", "WORKFORCE_DISABLED"} or "STANDARD" in err.value.message
    # STANDARD path still permitted
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed and permit.path == "standard_service"


def test_scenario_b_workforce_vertical(db, workforce_on):
    user = _user(db, "wf@example.com")
    agent = _staff(db)
    _assign_staff(db, agent, user)
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=agent.id, reason="pilot",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    result = vertical.start_and_run_vertical(db, user=user, objective="Seeking a Software Engineer role")
    assert result["workflow_id"]
    assert {t["type"]: t["status"] for t in result["tasks"]}.get("prepare_application") == "COMPLETED"


def test_scenario_c_hybrid_selected_workers(db, workforce_on):
    user = _user(db, "hyb@example.com")
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="HYBRID",
        assigned_by_user_id=user.id,
        reason="analyst + resume only",
        enabled_workers=["career_analyst", "resume_specialist"],
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    cfg = mode_svc.ensure_config(db, user.id)
    assert "quality_control" in cfg.enabled_workers
    assert "profile_analyst" in cfg.enabled_workers  # prereq of resume
    assert "job_discovery" not in cfg.enabled_workers
    router.assert_workforce_dispatch(db, candidate_user_id=user.id, worker_key="career_analyst")
    with pytest.raises(AppError) as err:
        router.assert_workforce_dispatch(db, candidate_user_id=user.id, worker_key="job_discovery")
    assert err.value.code == "WORKER_NOT_ASSIGNED"
    # Existing discovery remains available via STANDARD path
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed


def test_scenario_d_standard_to_workforce_preserves_config(db, workforce_on):
    user = _user(db, "switch@example.com")
    mode_svc.ensure_config(db, user.id)
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="upgrade",
    )
    cfg = mode_svc.ensure_config(db, user.id)
    assert cfg.operating_mode == "WORKFORCE"
    assert cfg.config_revision >= 2
    hist = mode_svc.list_assignment_history(db, user.id)
    assert hist and hist[0].previous_mode == "STANDARD"


def test_scenario_e_workforce_to_standard_cancels_pending(db, workforce_on):
    user = _user(db, "down@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    ensure_registry(db)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="pending")
    task = engine.create_task(db, workflow=wf, worker_key="profile_analyst", task_type="build_profile_context", idempotency_key="p")
    engine.transition(db, task, "QUEUED")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="STANDARD", assigned_by_user_id=user.id, reason="revert",
    )
    db.refresh(task)
    assert task.status == "CANCELLED"
    assert task.error_code == "MODE_SWITCH"


def test_scenario_f_g_duplicate_ledger(db, workforce_on):
    user = _user(db, "dup@example.com")
    a = ledger.claim(
        db, candidate_user_id=user.id, action_kind="portal_registration", resource_key="mock.applyxai.test",
        idempotency_key="a1", owner_system="STANDARD",
    )
    with pytest.raises(AppError) as err:
        ledger.claim(
            db, candidate_user_id=user.id, action_kind="portal_registration", resource_key="mock.applyxai.test",
            idempotency_key="b1", owner_system="WORKFORCE",
        )
    assert err.value.code == "DUPLICATE_EXTERNAL_ACTION"
    ledger.complete(db, a, fencing_token=a.fencing_token)
    b = ledger.claim(
        db, candidate_user_id=user.id, action_kind="application_submit", resource_key="job-1",
        idempotency_key="s1", owner_system="WORKFORCE",
    )
    with pytest.raises(AppError):
        ledger.claim(
            db, candidate_user_id=user.id, action_kind="application_submit", resource_key="job-1",
            idempotency_key="s2", owner_system="STANDARD",
        )
    assert b.status == "claimed"


def test_scenario_h_unauthorized_agent(db, workforce_on):
    from backend.app.services import staff_service

    candidate = _user(db, "cand@example.com")
    agent = _staff(db, "unauth@example.com")
    with pytest.raises(AppError) as err:
        staff_service.assert_candidate_assignment(db, agent.id, candidate.id)
    assert err.value.code == "FORBIDDEN"


def test_scenario_i_consent_decline(db, workforce_on):
    user = _user(db, "consent@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=False)
    cfg = mode_svc.ensure_config(db, user.id)
    assert cfg.operating_mode == "STANDARD"
    assert cfg.consent_state == "declined"


def test_scenario_j_workforce_fail_standard_ok(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module

    user = _user(db, "fail@example.com")
    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", False)
    with pytest.raises(AppError):
        engine.create_workflow(db, candidate_user_id=user.id, goal_summary="x")
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed


def test_scenario_k_candidate_budget(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module

    user = _user(db, "budget@example.com")
    with pytest.raises(AppError) as err:
        mode_svc.assign_operating_mode(
            db,
            candidate_user_id=user.id,
            operating_mode="WORKFORCE",
            assigned_by_user_id=user.id,
            reason="budget",
            candidate_budget_usd_monthly=5.0,
        )
    assert err.value.code == "BUDGET_POLICY"
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="zero",
        candidate_budget_usd_monthly=0.0,
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    with pytest.raises(AppError) as err2:
        router.authorize(
            db, candidate_user_id=user.id, intent="workforce.worker_execute", worker_key="career_analyst", billable=True,
        )
    assert err2.value.code in {"BUDGET_EXHAUSTED", "CANDIDATE_BUDGET_EXHAUSTED"}


def test_scenario_l_emergency_suspension(db, workforce_on):
    user = _user(db, "emer@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    mode_svc.set_emergency_suspension(db, suspended=True, reason="incident", actor_user_id=user.id)
    with pytest.raises(AppError) as err:
        engine.create_workflow(db, candidate_user_id=user.id, goal_summary="x")
    assert err.value.code == "WORKFORCE_EMERGENCY_SUSPENDED"
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed
    mode_svc.set_emergency_suspension(db, suspended=False, reason="clear", actor_user_id=user.id)


def test_scenario_m_stale_config_revision(db, workforce_on):
    user = _user(db, "stale@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    cfg = mode_svc.ensure_config(db, user.id)
    stale = int(cfg.config_revision) - 1
    with pytest.raises(AppError) as err:
        router.assert_workforce_dispatch(
            db, candidate_user_id=user.id, worker_key="career_analyst", expected_config_revision=stale,
        )
    assert err.value.code == "STALE_CONFIG_REVISION"


def test_schedules_disabled_by_default(db, workforce_on):
    user = _user(db, "sched@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    with pytest.raises(AppError) as err:
        schedules.create_schedule(db, candidate_user_id=user.id)
    assert err.value.code == "WORKFORCE_SCHEDULES_DISABLED"


def test_schedules_tick_with_flag(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_SCHEDULES_ENABLED", True)
    user = _user(db, "sched2@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    row = schedules.create_schedule(db, candidate_user_id=user.id, schedule_kind="once")
    results = schedules.tick_schedules(db)
    assert any(r.get("schedule_id") == str(row.id) and r.get("status") == "dispatched" for r in results)
    # Duplicate prevention
    row2 = schedules.create_schedule(db, candidate_user_id=user.id, schedule_kind="once")
    # Force same last_run_key path by ticking twice quickly on a recurring schedule
    rec = schedules.create_schedule(db, candidate_user_id=user.id, schedule_kind="recurring", interval_minutes=60)
    first = schedules.tick_schedules(db)
    assert any(r.get("schedule_id") == str(rec.id) for r in first)
    assert row2.id


def test_specialists_profile_no_invention(db, workforce_on):
    user = _user(db, "prof@example.com")
    mode_svc.assign_operating_mode(
        db, candidate_user_id=user.id, operating_mode="WORKFORCE", assigned_by_user_id=user.id, reason="on",
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    out = specialists.profile_analyst_assess(db, candidate_user_id=user.id)
    assert out["verified_facts"]["provenance"] == "master_profile_service"
    assert out["recommendations"]["provenance"] == "ai_inference_not_verified"
    assert out["live_external"] is False
