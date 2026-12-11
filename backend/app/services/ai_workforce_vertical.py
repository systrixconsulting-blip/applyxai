"""First mock vertical workforce workflow — real adapters over existing services where available."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiApproval, AiTask, AiWorkflow
from backend.app.models.user import User, UserProfile
from backend.app.services import ai_workforce_account as account
from backend.app.services import ai_workforce_career as career
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_ledger as ledger
from backend.app.services import ai_workforce_qc as qc
from backend.app.services import ai_workforce_router as router
from backend.app.services import ai_workforce_specialists as specialists
from backend.app.services.ai_workforce_provider import artifact_hash
from backend.app.services.ai_workforce_registry import assert_workforce_enabled, ensure_registry


def _profile_context(db: Session, user: User) -> dict[str, Any]:
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    full_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email.split("@")[0]
    return {
        "email": user.email,
        "full_name": full_name,
        "phone": (profile.phone if profile else "") or "",
        "source": "user_profile",
        "service": "master_profile_reuse",
    }


def _discover_jobs(titles: list[str]) -> dict[str, Any]:
    """Fixture discovery — does not call live feeds. Distinct from silent success placeholders."""
    fixtures = []
    for i, title in enumerate(titles or ["Software Engineer"]):
        fixtures.append(
            {
                "job_id": f"mock-job-{i+1}",
                "title": title,
                "company": "Mock ApplyX Employer",
                "url": "https://mock.applyxai.test/jobs/" + str(i + 1),
                "portal_key": "mock.applyxai.test",
                "freshness": "fixture",
                "source": "approved_test_fixture",
            }
        )
    return {"jobs": fixtures, "engine": "fixture_discovery", "live": False}


def _rank_jobs(profile: dict, jobs: list[dict]) -> dict[str, Any]:
    ranked = []
    for j in jobs:
        score = 0.55
        name = (profile.get("full_name") or "").lower()
        if "engineer" in (j.get("title") or "").lower():
            score += 0.2
        if name:
            score += 0.05
        ranked.append({**j, "score": round(min(score, 0.99), 3), "evidence": ["title_overlap", "fixture_ranker"]})
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return {"ranked_jobs": ranked, "engine": "fixture_ranker", "disclaimer": "Not a guarantee of eligibility."}


def _run_one(db: Session, task: AiTask, worker_name: str) -> AiTask:
    fencing = task.fencing_token
    worker_rows = {w.id: w for w in ensure_registry(db)}
    worker = worker_rows.get(task.worker_id)
    key = worker.worker_key if worker else ""
    inp = dict(task.input_json or {})
    if key:
        router.assert_workforce_dispatch(db, candidate_user_id=task.candidate_user_id, worker_key=key)

    if task.task_type == "build_profile_context":
        out = specialists.profile_analyst_assess(db, candidate_user_id=task.candidate_user_id)
        # Keep full_name alias for downstream account preview compatibility.
        facts = out.get("verified_facts") or {}
        out = {**out, "full_name": facts.get("name") or "", "email": facts.get("email") or "", "source": "master_profile_service"}
        return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing, output_json=out, output_ref="profile:context")

    if task.task_type == "discover_jobs":
        out = specialists.job_discovery_run(
            db,
            candidate_user_id=task.candidate_user_id,
            criteria={"target_titles": list(inp.get("target_titles") or [])},
            use_fixtures=True,
        )
        return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing, output_json=out, output_ref="discovery:fixtures")

    if task.task_type == "rank_jobs":
        jobs: list[dict] = []
        profile: dict = {}
        siblings = db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()
        for s in siblings:
            if s.task_type == "discover_jobs" and s.status == "COMPLETED":
                jobs = list((s.output_json or {}).get("jobs") or [])
            if s.task_type == "build_profile_context" and s.status == "COMPLETED":
                profile = dict(s.output_json or {})
        out = specialists.job_matching_rank(db, candidate_user_id=task.candidate_user_id, jobs=jobs, profile=profile)
        return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing, output_json=out, output_ref="match:ranked")

    if task.task_type == "qc_eligibility":
        siblings = db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()
        match_payload = {}
        for s in siblings:
            if s.task_type == "rank_jobs" and s.status == "COMPLETED":
                match_payload = dict(s.output_json or {})
        review = qc.evaluate_eligibility(db, task=task, match_payload=match_payload)
        return qc.apply_qc_to_task(db, task=task, worker_name=worker_name, fencing_token=fencing, review=review)

    if task.task_type == "resolve_account":
        siblings = {s.task_type: s for s in db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()}
        ranked = (siblings.get("rank_jobs").output_json if siblings.get("rank_jobs") else {}) or {}
        top = (ranked.get("ranked_jobs") or [{}])[0]
        portal_key = top.get("portal_key") or "mock.applyxai.test"
        profile = (siblings.get("build_profile_context").output_json if siblings.get("build_profile_context") else {}) or {}
        prepared = account.prepare_registration(
            db,
            candidate_user_id=task.candidate_user_id,
            portal_key=portal_key,
            workflow_id=task.workflow_id,
            idempotency_key=f"reg:{task.workflow_id}:{portal_key}",
            profile_fields=profile,
        )
        if prepared["account_state"] == "NOT_REQUIRED":
            attempt = account.execute_mock_registration(
                db,
                candidate_user_id=task.candidate_user_id,
                workflow_id=task.workflow_id,
                portal_key=portal_key,
                idempotency_key=f"reg:{task.workflow_id}:{portal_key}",
                approval_id=None,
            )
            return engine.complete_task(
                db, task, worker_name=worker_name, fencing_token=fencing,
                output_json={"account_state": attempt.account_state, "attempt_id": str(attempt.id), "mock": True},
                output_ref=f"account:{attempt.id}",
            )
        if prepared["account_state"] == "MANUAL_REQUIRED":
            return engine.complete_task(
                db, task, worker_name=worker_name, fencing_token=fencing,
                output_json={"account_state": "MANUAL_REQUIRED", "mock": True},
                output_ref="account:manual",
            )
        # Need approval then mock register + verify
        approval = account.request_signup_approval(
            db,
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            preview=prepared.get("field_preview") or {},
        )
        task.approval_id = approval.id
        engine.transition(db, task, "WAITING_FOR_APPROVAL")
        return task

    if task.task_type == "tailor_resume":
        siblings = {s.task_type: s for s in db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()}
        ranked = (siblings.get("rank_jobs").output_json if siblings.get("rank_jobs") else {}) or {}
        top = (ranked.get("ranked_jobs") or [{}])[0]
        out = specialists.resume_specialist_prepare(db, candidate_user_id=task.candidate_user_id, job_context=top)
        out["artifact_ref"] = out.get("output_ref") or f"resume:variant:{task.workflow_id}"
        return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing, output_json=out, output_ref=out["artifact_ref"])

    if task.task_type == "draft_cover_letter":
        siblings = {s.task_type: s for s in db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()}
        ranked = (siblings.get("rank_jobs").output_json if siblings.get("rank_jobs") else {}) or {}
        top = (ranked.get("ranked_jobs") or [{}])[0]
        resume = (siblings.get("tailor_resume").output_json if siblings.get("tailor_resume") else {}) or {}
        out = specialists.cover_letter_specialist_prepare(
            db,
            candidate_user_id=task.candidate_user_id,
            job_context=top,
            resume_ref=str(resume.get("output_ref") or resume.get("artifact_ref") or ""),
            workflow_id=task.workflow_id,
        )
        out["artifact_ref"] = out.get("output_ref") or f"cover:variant:{task.workflow_id}"
        out["skipped"] = False
        return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing, output_json=out, output_ref=out["artifact_ref"])

    if task.task_type == "qc_documents":
        siblings = {s.task_type: s for s in db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()}
        docs = {
            "resume": (siblings.get("tailor_resume").output_json if siblings.get("tailor_resume") else {}) or {},
            "cover_letter": (siblings.get("draft_cover_letter").output_json if siblings.get("draft_cover_letter") else {}) or {},
        }
        review = qc.evaluate_documents(db, task=task, docs=docs)
        return qc.apply_qc_to_task(db, task=task, worker_name=worker_name, fencing_token=fencing, review=review)

    if task.task_type == "prepare_application":
        siblings = {s.task_type: s for s in db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()}
        ranked = (siblings.get("rank_jobs").output_json if siblings.get("rank_jobs") else {}) or {}
        top = (ranked.get("ranked_jobs") or [{}])[0]
        resume = (siblings.get("tailor_resume").output_json if siblings.get("tailor_resume") else {}) or {}
        cover = (siblings.get("draft_cover_letter").output_json if siblings.get("draft_cover_letter") else {}) or {}
        prep = specialists.application_manager_prepare(
            db,
            candidate_user_id=task.candidate_user_id,
            job_context=top,
            resume_ref=str(resume.get("artifact_ref") or ""),
            cover_ref=str(cover.get("artifact_ref") or ""),
        )
        payload = {
            "package": prep.get("package") or {},
            "destination": top.get("portal_key") or "mock.applyxai.test",
            "requires_separate_approval": True,
            "ledger_id": prep.get("ledger_id"),
            "submit_resource": str(top.get("job_id") or top.get("url") or f"wf:{task.workflow_id}"),
        }
        approval = AiApproval(
            candidate_user_id=task.candidate_user_id,
            workflow_id=task.workflow_id,
            action_type="application",
            status="pending",
            artifact_hash=artifact_hash(payload),
            payload_json=payload,
        )
        db.add(approval)
        db.flush()
        task.approval_id = approval.id
        engine.transition(db, task, "WAITING_FOR_APPROVAL")
        return task

    if task.task_type == "classify_recruiter_mail":
        out = specialists.mail_manager_process_mock(db, candidate_user_id=task.candidate_user_id)
        return engine.complete_task(db, task, worker_name=worker_name, fencing_token=fencing, output_json=out, output_ref="mail:mock-1")

    return engine.fail_task(
        db, task, worker_name=worker_name, fencing_token=fencing,
        error_code="HANDLER_MISSING", error_summary=f"No handler for {task.task_type} ({key}).",
        failure_class="not_implemented", retry=False,
    )


def resume_after_approval(db: Session, *, task_id: uuid.UUID, candidate_user_id: uuid.UUID, approve: bool) -> AiTask:
    task = db.get(AiTask, task_id)
    if task is None or task.candidate_user_id != candidate_user_id:
        raise AppError("NOT_FOUND", "Task not found.", 404)
    if task.status != "WAITING_FOR_APPROVAL" or not task.approval_id:
        raise AppError("INVALID_STATE", "Task is not waiting for approval.", 409)
    approval = account.decide_approval(db, approval_id=task.approval_id, candidate_user_id=candidate_user_id, approve=approve)
    if not approve:
        return engine.transition(db, task, "CANCELLED", error_code="APPROVAL_REJECTED", error_summary="Candidate rejected.")
    if task.task_type == "resolve_account":
        engine.transition(db, task, "QUEUED")
        claimed = engine.claim_next(db, worker_name="vertical-approval", candidate_user_id=candidate_user_id)
        if claimed is None or claimed.id != task.id:
            task.status = "RUNNING"
            task.lease_owner = "vertical-approval"
            task.fencing_token += 1
            task.attempt_count += 1
            db.flush()
            claimed = task
        siblings = {s.task_type: s for s in db.scalars(select(AiTask).where(AiTask.workflow_id == task.workflow_id)).all()}
        ranked = (siblings.get("rank_jobs").output_json if siblings.get("rank_jobs") else {}) or {}
        top = (ranked.get("ranked_jobs") or [{}])[0]
        portal_key = top.get("portal_key") or "mock.applyxai.test"
        reg_claim = ledger.claim(
            db,
            candidate_user_id=candidate_user_id,
            action_kind="portal_registration",
            resource_key=portal_key,
            idempotency_key=f"reg:{task.workflow_id}:{portal_key}",
            owner_system="WORKFORCE",
            owner_ref=str(task.id),
        )
        attempt = account.execute_mock_registration(
            db,
            candidate_user_id=candidate_user_id,
            workflow_id=task.workflow_id,
            portal_key=portal_key,
            idempotency_key=f"reg:{task.workflow_id}:{portal_key}",
            approval_id=approval.id,
        )
        attempt = account.complete_mock_verification(
            db, attempt_id=attempt.id, candidate_user_id=candidate_user_id, otp_present=True,
        )
        ledger.complete(db, reg_claim, fencing_token=reg_claim.fencing_token, evidence={"attempt_id": str(attempt.id)})
        return engine.complete_task(
            db, claimed, worker_name=claimed.lease_owner, fencing_token=claimed.fencing_token,
            output_json={
                "account_state": attempt.account_state,
                "attempt_id": str(attempt.id),
                "mock": True,
                "live_ready": False,
                "ledger_id": str(reg_claim.id),
            },
            output_ref=f"account:{attempt.id}",
        )
    if task.task_type == "prepare_application":
        engine.transition(db, task, "QUEUED")
        claimed = engine.claim_next(db, worker_name="vertical-apply", candidate_user_id=candidate_user_id)
        if claimed is None or claimed.id != task.id:
            task.status = "RUNNING"
            task.lease_owner = "vertical-apply"
            task.fencing_token += 1
            task.attempt_count += 1
            db.flush()
            claimed = task
        submit_resource = str((approval.payload_json or {}).get("submit_resource") or f"wf:{task.workflow_id}")
        submit_claim = ledger.claim(
            db,
            candidate_user_id=candidate_user_id,
            action_kind="application_submit",
            resource_key=submit_resource,
            idempotency_key=f"submit:{task.workflow_id}",
            owner_system="WORKFORCE",
            owner_ref=str(task.id),
        )
        out = {
            "status": "mock_submitted",
            "destination": "mock.applyxai.test",
            "confirmation_ref": f"mock-app-{task.workflow_id}",
            "live": False,
            "approval_id": str(approval.id),
            "ledger_id": str(submit_claim.id),
        }
        ledger.complete(db, submit_claim, fencing_token=submit_claim.fencing_token, evidence=out)
        return engine.complete_task(
            db, claimed, worker_name=claimed.lease_owner, fencing_token=claimed.fencing_token,
            output_json=out, output_ref=out["confirmation_ref"],
        )
    raise AppError("INVALID_STATE", "Unsupported approval task type.", 409)


def run_vertical_until_blocked(db: Session, *, workflow_id: uuid.UUID, max_steps: int = 40) -> dict[str, Any]:
    assert_workforce_enabled()
    wf = db.get(AiWorkflow, workflow_id)
    if wf is None:
        raise AppError("NOT_FOUND", "Workflow not found.", 404)
    steps = 0
    blocked = []
    while steps < max_steps:
        engine.recover_expired_leases(db)
        engine.promote_retries(db)
        engine.enqueue_ready(db, workflow_id)
        claimed = engine.claim_next(db, worker_name="vertical-runner", candidate_user_id=wf.candidate_user_id)
        if claimed is None:
            waiting = db.scalars(
                select(AiTask).where(
                    AiTask.workflow_id == workflow_id,
                    AiTask.status.in_(["WAITING_FOR_APPROVAL", "WAITING_FOR_VERIFICATION"]),
                )
            ).all()
            blocked = [{"id": str(t.id), "type": t.task_type, "status": t.status} for t in waiting]
            break
        _run_one(db, claimed, "vertical-runner")
        steps += 1
    tasks = [
        {"id": str(t.id), "type": t.task_type, "status": t.status, "output": t.output_json}
        for t in db.scalars(select(AiTask).where(AiTask.workflow_id == workflow_id).order_by(AiTask.created_at.asc())).all()
    ]
    return {"workflow_id": str(workflow_id), "steps": steps, "blocked": blocked, "tasks": tasks}


def start_and_run_vertical(db: Session, *, user: User, objective: str) -> dict[str, Any]:
    """End-to-end helper for tests: analyst → manager → execute until approval gates."""
    started = career.analyst_handle_objective(db, user=user, objective_text=objective)
    workflow_id = uuid.UUID(started["workflow_id"])
    mid = run_vertical_until_blocked(db, workflow_id=workflow_id)
    # Auto-approve signup + application gates in the test harness until the chain completes.
    for _ in range(8):
        blocked = list(mid.get("blocked") or [])
        if not blocked:
            break
        for item in blocked:
            resume_after_approval(db, task_id=uuid.UUID(item["id"]), candidate_user_id=user.id, approve=True)
        mid = run_vertical_until_blocked(db, workflow_id=workflow_id)
    report = career.analyst_report_verified(db, candidate_user_id=user.id, workflow_id=workflow_id)
    return {**started, **mid, "analyst_report_id": str(report.id), "analyst_body": report.body}
