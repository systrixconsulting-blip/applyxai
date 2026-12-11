"""Candidate-facing MP-S5 workforce routes (gated; no fabricated activity)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.models.ai_workforce import AiTask, AiWorkflow
from backend.app.services import ai_workforce_career as career
from backend.app.services import ai_workforce_engine as engine
from backend.app.services import ai_workforce_memory as memory
from backend.app.services import ai_workforce_registry as registry
from backend.app.services import ai_workforce_vertical as vertical

router = APIRouter(prefix="/ai", tags=["ai-workforce"])


class ObjectiveIn(BaseModel):
    text: str = Field(min_length=3, max_length=4000)


class ApprovalIn(BaseModel):
    approve: bool = True


class ConsentIn(BaseModel):
    granted: bool = True


@router.get("/service-mode", summary="Candidate operating mode (STANDARD / HYBRID / WORKFORCE)")
def get_service_mode(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_provider as provider

    cfg = mode_svc.ensure_config(db, user.id)
    snap = provider.provider_runtime_snapshot(db)
    # Candidate-safe: never surface decrypted secrets; clarify mock vs live execution.
    ai_execution = {
        "execution_mode": snap.get("execution_mode"),
        "distinguisher": (
            "ACTUAL_OPENAI"
            if snap.get("execution_mode") == "LIVE"
            else ("TEST_FIXTURE" if snap.get("execution_mode") == "TEST" else "DETERMINISTIC_MOCK")
        ),
        "platform_provider": snap.get("platform_provider"),
        "platform_model": snap.get("platform_model"),
        "live_flag": snap.get("live_flag"),
        "workforce_compatible": snap.get("workforce_compatible"),
    }
    return ok(
        {
            "config": mode_svc.config_snapshot(cfg),
            "flags": registry.workforce_flag_snapshot(),
            "ai_execution": ai_execution,
        }
    )


@router.post("/service-mode/consent", summary="Grant or decline workforce consent")
def set_service_consent(body: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_mode as mode_svc

    cfg = mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=body.granted)
    db.commit()
    return ok(mode_svc.config_snapshot(cfg))


@router.get("/workers", summary="List the eleven logical AI workforce workers")
def list_workers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_mode as mode_svc

    registry.assert_workforce_enabled()
    cfg = mode_svc.ensure_config(db, user.id)
    items = registry.list_workers(db)
    if cfg.operating_mode == "STANDARD":
        # Flag on, but candidate remains on existing system — registry visible for transparency.
        return ok({"items": items, "count": len(items), "operating_mode": "STANDARD", "flags": registry.workforce_flag_snapshot()})
    if cfg.operating_mode == "HYBRID":
        allowed = set(cfg.enabled_workers or [])
        items = [w for w in items if w.get("worker_key") in allowed]
    return ok({"items": items, "count": len(items), "operating_mode": cfg.operating_mode, "flags": registry.workforce_flag_snapshot()})


@router.get("/workforce", summary="Candidate workforce overview (persisted activity only)")
def workforce_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_mode as mode_svc

    registry.assert_workforce_enabled()
    cfg = mode_svc.ensure_config(db, user.id)
    items = registry.list_workers(db)
    if cfg.operating_mode == "HYBRID":
        allowed = set(cfg.enabled_workers or [])
        items = [w for w in items if w.get("worker_key") in allowed]
    elif cfg.operating_mode == "STANDARD":
        # Existing system path: show registry for honesty, but no fabricated activity.
        pass
    workflows = db.scalars(
        select(AiWorkflow).where(AiWorkflow.candidate_user_id == user.id).order_by(AiWorkflow.created_at.desc())
    ).all()
    tasks = engine.tasks_for_candidate(db, user.id)
    return ok(
        {
            "candidate_user_id": str(user.id),
            "operating_mode": cfg.operating_mode,
            "config": mode_svc.config_snapshot(cfg),
            "workers": items if cfg.operating_mode != "STANDARD" else items,
            "workflows": [
                {
                    "id": str(w.id),
                    "status": w.status,
                    "goal_summary": w.goal_summary,
                    "template_key": w.template_key,
                }
                for w in workflows
            ],
            "tasks": [
                {
                    "id": str(t.id),
                    "workflow_id": str(t.workflow_id),
                    "task_type": t.task_type,
                    "status": t.status,
                }
                for t in tasks
            ],
            "flags": registry.workforce_flag_snapshot(),
            "message": (
                "Candidate is on the existing ApplyX AI system (STANDARD)."
                if cfg.operating_mode == "STANDARD"
                else None
            ),
        }
    )


@router.post("/goals", summary="Create a candidate career objective via Career Analyst")
def create_goal(body: ObjectiveIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    registry.assert_workforce_enabled()
    result = career.analyst_handle_objective(db, user=user, objective_text=body.text)
    db.commit()
    return ok(result)


@router.post("/workflows/{workflow_id}/run-mock-vertical", summary="Advance mock vertical workflow until approval gates")
def run_mock_vertical(workflow_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    registry.assert_workforce_enabled()
    wf = db.get(AiWorkflow, workflow_id)
    if wf is None or wf.candidate_user_id != user.id:
        from backend.app.core.errors import AppError

        raise AppError("NOT_FOUND", "Workflow not found.", 404)
    result = vertical.run_vertical_until_blocked(db, workflow_id=workflow_id)
    db.commit()
    return ok(result)


@router.post("/tasks/{task_id}/approve", summary="Approve or reject an exact-action workforce approval")
def approve_task(task_id: uuid.UUID, body: ApprovalIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    registry.assert_workforce_enabled()
    task = vertical.resume_after_approval(db, task_id=task_id, candidate_user_id=user.id, approve=body.approve)
    mid = vertical.run_vertical_until_blocked(db, workflow_id=task.workflow_id)
    report = career.analyst_report_verified(db, candidate_user_id=user.id, workflow_id=task.workflow_id)
    db.commit()
    return ok({"task_id": str(task.id), "task_status": task.status, "workflow": mid, "analyst_report": report.body})


@router.get("/memory", summary="List candidate-scoped workforce memory")
def list_memory(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    registry.assert_workforce_enabled()
    return ok(memory.memory_context_for_candidate(db, user.id))


class FeedbackIn(BaseModel):
    feedback_kind: str = Field(min_length=3, max_length=64)
    rating: int = Field(default=0, ge=0, le=5)
    comment: str = Field(default="", max_length=4000)
    target_ref: str = Field(default="", max_length=255)
    evidence_class: str = Field(default="preference", max_length=32)
    workflow_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None


@router.post("/feedback", summary="Persist candidate workforce feedback")
def post_feedback(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_feedback as feedback

    registry.assert_workforce_enabled()
    row = feedback.record_feedback(
        db,
        candidate_user_id=user.id,
        feedback_kind=body.feedback_kind,
        rating=body.rating,
        comment=body.comment,
        target_ref=body.target_ref,
        evidence_class=body.evidence_class,
        workflow_id=body.workflow_id,
        task_id=body.task_id,
        provenance="candidate",
    )
    db.commit()
    return ok(feedback.feedback_out(row))


@router.get("/feedback", summary="List candidate workforce feedback")
def get_feedback(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import ai_workforce_feedback as feedback

    registry.assert_workforce_enabled()
    return ok({"items": [feedback.feedback_out(r) for r in feedback.list_feedback(db, user.id)]})


@router.get("/approvals", summary="List candidate workforce approvals")
def list_approvals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.models.ai_workforce import AiApproval

    registry.assert_workforce_enabled()
    rows = db.scalars(
        select(AiApproval).where(AiApproval.candidate_user_id == user.id).order_by(AiApproval.created_at.desc()).limit(50)
    ).all()
    return ok(
        {
            "items": [
                {
                    "id": str(r.id),
                    "action_type": r.action_type,
                    "status": r.status,
                    "artifact_hash": r.artifact_hash,
                    "workflow_id": str(r.workflow_id) if r.workflow_id else None,
                }
                for r in rows
            ]
        }
    )


@router.get("/quality", summary="List candidate quality findings")
def list_quality(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.models.ai_workforce import AiQualityReview

    registry.assert_workforce_enabled()
    rows = db.scalars(
        select(AiQualityReview)
        .where(AiQualityReview.candidate_user_id == user.id)
        .order_by(AiQualityReview.created_at.desc())
        .limit(50)
    ).all()
    return ok(
        {
            "items": [
                {
                    "id": str(r.id),
                    "decision": r.decision,
                    "stage": r.stage,
                    "warnings": r.warnings,
                    "blocking": r.blocking,
                }
                for r in rows
            ]
        }
    )


@router.get("/portals/matrix", summary="Portal capability matrix (mock vs deferred live)")
def portals_matrix(user: User = Depends(get_current_user)):
    from backend.app.services import ai_workforce_account as account

    registry.assert_workforce_enabled()
    return ok(account.portal_capability_matrix())


@router.get("/cover-letters", summary="List candidate-owned cover letter documents")
def list_cover_letters(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.models.ai_workforce import AiCoverLetterDocument

    registry.assert_workforce_enabled()
    rows = db.scalars(
        select(AiCoverLetterDocument)
        .where(AiCoverLetterDocument.candidate_user_id == user.id)
        .order_by(AiCoverLetterDocument.created_at.desc())
        .limit(50)
    ).all()
    return ok(
        {
            "items": [
                {
                    "id": str(r.id),
                    "title": r.title,
                    "company": r.company,
                    "job_title": r.job_title,
                    "version": r.version,
                    "status": r.status,
                    "artifact_hash": r.artifact_hash,
                    "job_id": str(r.job_id) if r.job_id else None,
                    "quality_review_id": str(r.quality_review_id) if r.quality_review_id else None,
                    "body_preview": (r.body or "")[:240],
                    "fabricated": r.fabricated,
                }
                for r in rows
            ]
        }
    )


@router.get("/cover-letters/{document_id}", summary="Retrieve one candidate-owned cover letter document")
def get_cover_letter(document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.core.errors import AppError
    from backend.app.models.ai_workforce import AiCoverLetterDocument

    registry.assert_workforce_enabled()
    row = db.get(AiCoverLetterDocument, document_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Cover letter document not found.", 404)
    return ok(
        {
            "id": str(row.id),
            "title": row.title,
            "company": row.company,
            "job_title": row.job_title,
            "body": row.body,
            "version": row.version,
            "status": row.status,
            "artifact_hash": row.artifact_hash,
            "resume_ref": row.resume_ref,
            "job_id": str(row.job_id) if row.job_id else None,
            "workflow_id": str(row.workflow_id) if row.workflow_id else None,
            "quality_review_id": str(row.quality_review_id) if row.quality_review_id else None,
            "content_json": row.content_json,
            "fabricated": row.fabricated,
        }
    )


@router.post("/cover-letters/{document_id}/review", summary="Candidate approve/reject cover letter document")
def review_cover_letter(
    document_id: uuid.UUID,
    body: ApprovalIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from backend.app.core.errors import AppError
    from backend.app.models.ai_workforce import AiCoverLetterDocument

    registry.assert_workforce_enabled()
    row = db.get(AiCoverLetterDocument, document_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Cover letter document not found.", 404)
    row.status = "approved" if body.approve else "draft"
    db.commit()
    return ok({"id": str(row.id), "status": row.status, "version": row.version})
