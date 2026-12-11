"""MP-S5.28 persisted feedback — observed outcomes vs preferences vs inferences."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiCandidateFeedback
from backend.app.services.ai_workforce_registry import assert_workforce_enabled

ALLOWED_KINDS = frozenset({
    "job_relevance",
    "match_quality",
    "resume_quality",
    "cover_letter_quality",
    "preference",
    "career_analyst",
    "application_outcome",
    "satisfaction",
    "worker_task_quality",
})
ALLOWED_EVIDENCE = frozenset({"observed_outcome", "preference", "inference"})


def record_feedback(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    feedback_kind: str,
    rating: int = 0,
    comment: str = "",
    target_ref: str = "",
    provenance: str = "candidate",
    evidence_class: str = "preference",
    workflow_id: uuid.UUID | None = None,
    task_id: uuid.UUID | None = None,
    payload: dict | None = None,
) -> AiCandidateFeedback:
    assert_workforce_enabled()
    if feedback_kind not in ALLOWED_KINDS:
        raise AppError("INVALID_FEEDBACK_KIND", f"Unsupported feedback kind: {feedback_kind}", 400)
    if evidence_class not in ALLOWED_EVIDENCE:
        raise AppError("INVALID_EVIDENCE_CLASS", "evidence_class must be observed_outcome, preference, or inference.", 400)
    if evidence_class == "inference" and feedback_kind == "application_outcome":
        raise AppError(
            "FABRICATED_OUTCOME_FORBIDDEN",
            "AI inferences cannot be stored as application outcomes.",
            409,
        )
    if rating < 0 or rating > 5:
        raise AppError("INVALID_RATING", "Rating must be 0–5.", 400)
    row = AiCandidateFeedback(
        candidate_user_id=candidate_user_id,
        workflow_id=workflow_id,
        task_id=task_id,
        feedback_kind=feedback_kind,
        rating=int(rating),
        comment=(comment or "")[:4000],
        target_ref=(target_ref or "")[:255],
        provenance=(provenance or "candidate")[:64],
        evidence_class=evidence_class,
        payload_json=payload or {},
    )
    db.add(row)
    db.flush()
    return row


def list_feedback(db: Session, candidate_user_id: uuid.UUID, *, limit: int = 100) -> list[AiCandidateFeedback]:
    return list(
        db.scalars(
            select(AiCandidateFeedback)
            .where(AiCandidateFeedback.candidate_user_id == candidate_user_id)
            .order_by(AiCandidateFeedback.created_at.desc())
            .limit(limit)
        ).all()
    )


def feedback_out(row: AiCandidateFeedback) -> dict:
    return {
        "id": str(row.id),
        "feedback_kind": row.feedback_kind,
        "rating": row.rating,
        "comment": row.comment,
        "target_ref": row.target_ref,
        "provenance": row.provenance,
        "evidence_class": row.evidence_class,
        "payload": row.payload_json or {},
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
