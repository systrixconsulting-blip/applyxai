"""MP-S5.10 candidate goals and memory — candidate-scoped, provenance-aware."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiCandidateGoal, AiCandidateMemory
from backend.app.services.ai_workforce_registry import assert_workforce_enabled

ALLOWED_KINDS = frozenset({"verified_fact", "preference", "inference", "feedback", "outcome"})


def create_goal(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    title: str,
    summary: str = "",
    structured: dict | None = None,
) -> AiCandidateGoal:
    assert_workforce_enabled()
    goal = AiCandidateGoal(
        candidate_user_id=candidate_user_id,
        title=(title or "")[:255],
        summary=(summary or "")[:5000],
        structured_json=structured or {},
        provenance="candidate",
        status="active",
    )
    db.add(goal)
    db.flush()
    return goal


def list_goals(db: Session, candidate_user_id: uuid.UUID) -> list[AiCandidateGoal]:
    return list(
        db.scalars(
            select(AiCandidateGoal)
            .where(AiCandidateGoal.candidate_user_id == candidate_user_id)
            .order_by(AiCandidateGoal.created_at.desc())
        ).all()
    )


def upsert_memory(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    memory_key: str,
    memory_kind: str,
    value: dict,
    provenance: str,
) -> AiCandidateMemory:
    assert_workforce_enabled()
    if memory_kind not in ALLOWED_KINDS:
        raise AppError("INVALID_MEMORY_KIND", f"Unsupported memory kind '{memory_kind}'.", 400)
    if memory_kind == "verified_fact" and provenance.startswith("ai_"):
        raise AppError(
            "PROVENANCE_FORBIDDEN",
            "AI inferences cannot be stored as verified facts.",
            409,
        )
    row = db.scalar(
        select(AiCandidateMemory).where(
            AiCandidateMemory.candidate_user_id == candidate_user_id,
            AiCandidateMemory.memory_key == memory_key,
        )
    )
    if row is None:
        row = AiCandidateMemory(
            candidate_user_id=candidate_user_id,
            memory_key=memory_key[:128],
            memory_kind=memory_kind,
            value_json=value or {},
            provenance=provenance[:64],
            version=1,
        )
        db.add(row)
    else:
        if row.candidate_user_id != candidate_user_id:
            raise AppError("ISOLATION_VIOLATION", "Memory ownership mismatch.", 403)
        row.memory_kind = memory_kind
        row.value_json = value or {}
        row.provenance = provenance[:64]
        row.version = int(row.version or 1) + 1
    db.flush()
    return row


def get_memory(db: Session, candidate_user_id: uuid.UUID, memory_key: str) -> AiCandidateMemory | None:
    row = db.scalar(
        select(AiCandidateMemory).where(
            AiCandidateMemory.candidate_user_id == candidate_user_id,
            AiCandidateMemory.memory_key == memory_key,
        )
    )
    return row


def list_memory(db: Session, candidate_user_id: uuid.UUID) -> list[AiCandidateMemory]:
    return list(
        db.scalars(
            select(AiCandidateMemory).where(AiCandidateMemory.candidate_user_id == candidate_user_id)
        ).all()
    )


def delete_memory(db: Session, candidate_user_id: uuid.UUID, memory_id: uuid.UUID) -> None:
    row = db.get(AiCandidateMemory, memory_id)
    if row is None or row.candidate_user_id != candidate_user_id:
        raise AppError("NOT_FOUND", "Memory entry not found.", 404)
    db.delete(row)
    db.flush()


def memory_context_for_candidate(db: Session, candidate_user_id: uuid.UUID) -> dict:
    """Build task context without cross-candidate leakage."""
    goals = [
        {"id": str(g.id), "title": g.title, "summary": g.summary, "structured": g.structured_json}
        for g in list_goals(db, candidate_user_id)
        if g.status == "active"
    ]
    memories = [
        {
            "key": m.memory_key,
            "kind": m.memory_kind,
            "value": m.value_json,
            "provenance": m.provenance,
            "version": m.version,
        }
        for m in list_memory(db, candidate_user_id)
    ]
    return {"candidate_user_id": str(candidate_user_id), "goals": goals, "memories": memories}
