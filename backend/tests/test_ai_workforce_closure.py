"""MP-S5 final closure packs: cover letters, semantic QC, recovery, ledger, provider matrix."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from backend.app.core.errors import AppError
from backend.app.core.security import hash_password
from backend.app.models import StaffAssignmentStatus, StaffCandidateAssignment, StaffMember, StaffMemberRole, StaffMemberStatus, User
from backend.app.models.ai_workforce import AiCoverLetterDocument, AiSharedExecutionLedger
from backend.app.models.base import utcnow
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_ledger as ledger
from backend.app.services import ai_workforce_mode as mode_svc
from backend.app.services import ai_workforce_provider as provider
from backend.app.services import ai_workforce_qc as qc
from backend.app.services import ai_workforce_specialists as specialists
from backend.app.services import ai_workforce_vertical as vertical
from backend.app.services import staff_service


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


def _staff(db, email: str = "closure-agent@example.com") -> User:
    agent = _user(db, email)
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT, status=StaffMemberStatus.ACTIVE))
    db.flush()
    return agent


def _enable_workforce(db, user: User, agent: User):
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="WORKFORCE",
        assigned_by_user_id=agent.id,
        reason="closure cert",
        workforce_eligible=True,
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    db.add(
        StaffCandidateAssignment(
            staff_user_id=agent.id,
            candidate_user_id=user.id,
            status=StaffAssignmentStatus.ACTIVE,
        )
    )
    db.flush()


def test_cover_letter_persists_document_artifact(db, workforce_on):
    user = _user(db, "cover-doc@example.com")
    agent = _staff(db)
    _enable_workforce(db, user, agent)
    out = specialists.cover_letter_specialist_prepare(
        db,
        candidate_user_id=user.id,
        job_context={"title": "Software Engineer", "company": "Acme"},
        resume_ref="resume:variant:test",
    )
    assert out["persisted"] is True
    assert out["document_id"]
    doc = db.get(AiCoverLetterDocument, uuid.UUID(out["document_id"]))
    assert doc is not None
    assert doc.candidate_user_id == user.id
    assert doc.version == 1
    assert doc.status == "pending_review"
    assert doc.fabricated is False

    out2 = specialists.cover_letter_specialist_prepare(
        db,
        candidate_user_id=user.id,
        job_context={"title": "Software Engineer", "company": "Acme"},
        resume_ref="resume:variant:test",
    )
    doc = db.get(AiCoverLetterDocument, uuid.UUID(out["document_id"]))
    assert doc.status == "superseded"
    doc2 = db.get(AiCoverLetterDocument, uuid.UUID(out2["document_id"]))
    assert doc2.version == 2


def test_provider_capability_matrix_honest(workforce_on):
    matrix = provider.provider_capability_matrix()
    assert "IMPLEMENTED" in matrix["live_status"] or matrix["live_status"].startswith("DEFERRED")
    assert matrix["capabilities"]["semantic_quality_control"]["validated_live"] is False
    assert matrix["capabilities"]["cover_letter_generation"]["class"] in {
        "PROVIDER_READY",
        "LIVE_INTEGRATED",
    }
    assert "platform_settings" in matrix.get("credential_source", "")


def test_semantic_qc_uses_mock_provider_fixture(db, workforce_on):
    user = _user(db, "sem-qc@example.com")
    agent = _staff(db, "sem-agent@example.com")
    _enable_workforce(db, user, agent)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="semantic qc")
    task = engine.create_task(
        db,
        workflow=wf,
        worker_key="quality_control",
        task_type="qc_documents",
        idempotency_key=f"qc-docs-{wf.id}",
    )
    review = qc.evaluate_documents(
        db,
        task=task,
        docs={
            "resume": {"artifact_ref": "resume:variant:1", "fabricated": False},
            "cover_letter": {"document_id": str(uuid.uuid4()), "artifact_ref": "cover:document:1", "fabricated": False},
        },
    )
    assert review.decision in {"PASS", "PASS_WITH_WARNINGS"}
    evidence = review.evidence_json or {}
    assert evidence.get("semantic", {}).get("tested_with") == "mock_provider_fixture"
    assert evidence.get("source_refs", {}).get("resume")


def test_authorization_qc_cannot_be_overridden(db, workforce_on):
    user = _user(db, "auth-qc@example.com")
    agent = _staff(db, "auth-agent@example.com")
    _enable_workforce(db, user, agent)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="auth qc")
    task = engine.create_task(
        db,
        workflow=wf,
        worker_key="quality_control",
        task_type="qc_authorization",
        idempotency_key=f"qc-auth-{wf.id}",
    )
    review = qc.evaluate_authorization(
        db,
        task=task,
        consent_granted=False,
        approval_valid=True,
        external_flag_enabled=False,
    )
    assert review.decision == "FAIL"
    assert review.blocking is True


def test_recovery_expired_lease_and_stale_completion(db, workforce_on):
    user = _user(db, "recover@example.com")
    agent = _staff(db, "recover-agent@example.com")
    _enable_workforce(db, user, agent)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="recovery")
    task = engine.create_task(
        db,
        workflow=wf,
        worker_key="job_discovery",
        task_type="discover_jobs",
        idempotency_key=f"discover-{wf.id}",
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    token = claimed.fencing_token
    claimed.lease_expires_at = utcnow() - timedelta(minutes=5)
    db.flush()
    recovered = engine.recover_expired_leases(db)
    assert recovered >= 1
    db.refresh(claimed)
    assert claimed.status in {"RETRY_SCHEDULED", "FAILED"}
    # Stale fencing must fail even if we force RUNNING again
    claimed.status = "RUNNING"
    claimed.lease_owner = "job_discovery"
    claimed.fencing_token = token + 5
    db.flush()
    with pytest.raises(AppError) as err:
        engine.complete_task(db, claimed, worker_name="job_discovery", fencing_token=token, output_json={"ok": True})
    assert err.value.code == "STALE_WORKER"


def test_duplicate_queue_delivery_does_not_double_complete(db, workforce_on):
    user = _user(db, "dup-q@example.com")
    agent = _staff(db, "dup-agent@example.com")
    _enable_workforce(db, user, agent)
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="dup")
    task = engine.create_task(
        db,
        workflow=wf,
        worker_key="job_discovery",
        task_type="discover_jobs",
        idempotency_key=f"dup-discover-{wf.id}",
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    engine.complete_task(
        db, claimed, worker_name="job_discovery", fencing_token=claimed.fencing_token, output_json={"ok": True}
    )
    with pytest.raises(AppError):
        engine.complete_task(
            db, claimed, worker_name="job_discovery", fencing_token=claimed.fencing_token, output_json={"ok": True}
        )


def test_concurrent_ledger_claims_across_modes(db, workforce_on):
    user = _user(db, "ledger@example.com")
    agent = _staff(db, "ledger-agent@example.com")
    _enable_workforce(db, user, agent)
    c1 = ledger.claim(
        db,
        candidate_user_id=user.id,
        action_kind="portal_registration",
        resource_key="mock:naukri",
        idempotency_key="reg:naukri:1",
        owner_system="WORKFORCE",
    )
    with pytest.raises(AppError) as err:
        ledger.claim(
            db,
            candidate_user_id=user.id,
            action_kind="portal_registration",
            resource_key="mock:naukri",
            idempotency_key="reg:naukri:1",
            owner_system="STANDARD",
        )
    assert err.value.code == "DUPLICATE_EXTERNAL_ACTION"
    ledger.complete(db, c1, fencing_token=c1.fencing_token, evidence={"mock": True})
    rows = db.scalars(select(AiSharedExecutionLedger).where(AiSharedExecutionLedger.candidate_user_id == user.id)).all()
    assert len(rows) == 1
    assert rows[0].status == "completed"


def test_emergency_suspend_blocks_workforce_not_standard(db, workforce_on):
    from backend.app.services import ai_workforce_router as router

    user = _user(db, "suspend@example.com")
    agent = _staff(db, "suspend-agent@example.com")
    admin = _user(db, "suspend-admin@example.com")
    admin.is_admin = True
    db.flush()
    _enable_workforce(db, user, agent)
    mode_svc.set_emergency_suspension(db, suspended=True, reason="closure drill", actor_user_id=admin.id)
    with pytest.raises(AppError):
        router.assert_workforce_dispatch(db, candidate_user_id=user.id, worker_key="career_analyst")
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed
    mode_svc.set_emergency_suspension(db, suspended=False, reason="clear", actor_user_id=admin.id)


def test_vertical_creates_cover_letter_document(db, workforce_on):
    user = _user(db, "vert-cover@example.com")
    agent = _staff(db, "vert-cover-agent@example.com")
    _enable_workforce(db, user, agent)
    result = vertical.start_and_run_vertical(db, user=user, objective="Seeking a Software Engineer role")
    assert result["workflow_id"]
    docs = db.scalars(select(AiCoverLetterDocument).where(AiCoverLetterDocument.candidate_user_id == user.id)).all()
    assert len(docs) >= 1
    assert docs[0].artifact_hash


def test_unauthorized_internal_agent_has_no_assignment(db, workforce_on):
    user = _user(db, "unauth-cand@example.com")
    stranger = _staff(db, "stranger-agent@example.com")
    assigned = staff_service.list_assigned_candidates(db, stranger.id)
    assert all(a.candidate_user_id != user.id for a in assigned)
    row = db.scalar(
        select(StaffCandidateAssignment).where(
            StaffCandidateAssignment.staff_user_id == stranger.id,
            StaffCandidateAssignment.candidate_user_id == user.id,
            StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
        )
    )
    assert row is None


def test_mode_change_preserves_records(db, workforce_on):
    user = _user(db, "mode-preserve@example.com")
    agent = _staff(db, "mode-preserve-agent@example.com")
    _enable_workforce(db, user, agent)
    result = vertical.start_and_run_vertical(db, user=user, objective="Seeking a Data Engineer role")
    wf_id = result["workflow_id"]
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="STANDARD",
        assigned_by_user_id=agent.id,
        reason="switch back",
    )
    from backend.app.models.ai_workforce import AiWorkflow

    row = db.get(AiWorkflow, uuid.UUID(wf_id))
    assert row is not None
    assert row.candidate_user_id == user.id
    docs = db.scalars(select(AiCoverLetterDocument).where(AiCoverLetterDocument.candidate_user_id == user.id)).all()
    assert docs  # cover letter records survive mode change
