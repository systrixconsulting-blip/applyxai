"""MP-S5.09 persistent workforce schedules — disabled by default; mode-aware at execution."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiWorkforceSchedule
from backend.app.models.base import utcnow
from backend.app.services import ai_workforce_ledger as ledger
from backend.app.services import ai_workforce_mode as mode_svc
from backend.app.services import ai_workforce_router as router
from backend.app.services.ai_workforce_engine import assert_workforce_runtime, create_workflow


def create_schedule(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    template_key: str = "mock_vertical_v1",
    schedule_kind: str = "once",
    interval_minutes: int = 0,
    cron_expr: str = "",
    payload: dict | None = None,
    run_at=None,
) -> AiWorkforceSchedule:
    assert_workforce_runtime(schedules=True)
    cfg = mode_svc.ensure_config(db, candidate_user_id)
    if cfg.operating_mode == "STANDARD":
        raise AppError("INVALID_MODE", "Schedules require HYBRID or WORKFORCE operating mode.", 409)
    if schedule_kind not in {"once", "recurring"}:
        raise AppError("INVALID_SCHEDULE", "schedule_kind must be once or recurring.", 400)
    if schedule_kind == "recurring" and interval_minutes <= 0 and not cron_expr:
        raise AppError("INVALID_SCHEDULE", "Recurring schedules need interval_minutes or cron_expr.", 400)

    row = AiWorkforceSchedule(
        candidate_user_id=candidate_user_id,
        template_key=template_key,
        schedule_kind=schedule_kind,
        cron_expr=cron_expr or "",
        interval_minutes=int(interval_minutes or 0),
        status="active",
        next_run_at=run_at or utcnow(),
        config_revision_required=int(cfg.config_revision or 1),
        payload_json=payload or {},
    )
    db.add(row)
    db.flush()
    return row


def suspend_schedule(db: Session, schedule_id: uuid.UUID, *, candidate_user_id: uuid.UUID) -> AiWorkforceSchedule:
    row = db.get(AiWorkforceSchedule, schedule_id)
    if row is None or row.candidate_user_id != candidate_user_id:
        raise AppError("NOT_FOUND", "Schedule not found.", 404)
    row.status = "suspended"
    db.flush()
    return row


def cancel_schedule(db: Session, schedule_id: uuid.UUID, *, candidate_user_id: uuid.UUID) -> AiWorkforceSchedule:
    row = db.get(AiWorkforceSchedule, schedule_id)
    if row is None or row.candidate_user_id != candidate_user_id:
        raise AppError("NOT_FOUND", "Schedule not found.", 404)
    row.status = "cancelled"
    row.next_run_at = None
    db.flush()
    return row


def due_schedules(db: Session, *, limit: int = 20) -> list[AiWorkforceSchedule]:
    now = utcnow()
    return list(
        db.scalars(
            select(AiWorkforceSchedule)
            .where(
                AiWorkforceSchedule.status == "active",
                AiWorkforceSchedule.next_run_at.is_not(None),
                AiWorkforceSchedule.next_run_at <= now,
            )
            .order_by(AiWorkforceSchedule.next_run_at.asc())
            .limit(limit)
        ).all()
    )


def tick_schedules(db: Session, *, limit: int = 20) -> list[dict]:
    """Execute due schedules under mock isolation; never runs when schedules flag is off."""
    if not settings.AI_WORKFORCE_SCHEDULES_ENABLED:
        raise AppError("WORKFORCE_SCHEDULES_DISABLED", "Scheduled workforce execution is disabled.", 409)
    if mode_svc.is_emergency_suspended(db):
        raise AppError("WORKFORCE_EMERGENCY_SUSPENDED", "Global workforce emergency suspension is active.", 409)

    results: list[dict] = []
    for sched in due_schedules(db, limit=limit):
        run_key = f"{sched.id}:{sched.next_run_at.isoformat() if sched.next_run_at else 'now'}"
        if sched.last_run_key == run_key:
            results.append({"schedule_id": str(sched.id), "status": "duplicate_skipped"})
            continue
        try:
            router.authorize(
                db,
                candidate_user_id=sched.candidate_user_id,
                intent="workforce.task_dispatch",
                expected_config_revision=None,
                require_consent=True,
            )
            claim = ledger.claim(
                db,
                candidate_user_id=sched.candidate_user_id,
                action_kind="scheduled_run",
                resource_key=str(sched.id),
                idempotency_key=run_key,
                owner_system="WORKFORCE",
                owner_ref=f"schedule:{sched.id}",
            )
            wf = create_workflow(
                db,
                candidate_user_id=sched.candidate_user_id,
                goal_summary=f"Scheduled run {sched.template_key}",
                plan_json={"schedule_id": str(sched.id), "payload": sched.payload_json},
                template_key=sched.template_key,
            )
            ledger.complete(db, claim, fencing_token=claim.fencing_token, evidence={"workflow_id": str(wf.id)})
            sched.last_run_at = utcnow()
            sched.last_run_key = run_key
            if sched.schedule_kind == "once":
                sched.status = "cancelled"
                sched.next_run_at = None
            else:
                minutes = max(int(sched.interval_minutes or 60), 1)
                sched.next_run_at = utcnow() + timedelta(minutes=minutes)
            results.append({"schedule_id": str(sched.id), "status": "dispatched", "workflow_id": str(wf.id)})
        except AppError as exc:
            results.append({
                "schedule_id": str(sched.id),
                "status": "rejected",
                "error": exc.code,
                "message": getattr(exc, "message", None) or str(exc),
            })
    db.flush()
    return results
