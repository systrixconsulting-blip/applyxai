"""MP-S5-D02/D05/D06 candidate operating modes, hybrid worker assignment, safe switching."""

from __future__ import annotations

import uuid
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import (
    AUTONOMY_LEVELS,
    OPERATING_MODES,
    AiAuditEvent,
    AiCandidateServiceAssignment,
    AiCandidateServiceConfig,
    AiTask,
    AiWorkflow,
    AiWorkforceControlPlane,
)
from backend.app.models.base import utcnow
from backend.app.services.ai_workforce_registry import EXPECTED_WORKER_COUNT, WORKER_SPECS

ALL_WORKER_KEYS = frozenset(spec["worker_key"] for spec in WORKER_SPECS)

# Workers that must always be present when any AI worker executes consequential work.
ALWAYS_REQUIRED = frozenset({"quality_control"})

# Soft prerequisites — auto-include when a dependent worker is selected.
WORKER_PREREQS: dict[str, frozenset[str]] = {
    "job_matching": frozenset({"job_discovery"}),
    "account_creation": frozenset({"job_matching", "quality_control"}),
    "resume_specialist": frozenset({"profile_analyst"}),
    "cover_letter_specialist": frozenset({"resume_specialist"}),
    "application_manager": frozenset({"resume_specialist", "quality_control"}),
    "mail_manager": frozenset({"application_manager"}),
    "career_manager": frozenset({"career_analyst"}),
}


def get_control_plane(db: Session) -> AiWorkforceControlPlane:
    row = db.scalar(select(AiWorkforceControlPlane).where(AiWorkforceControlPlane.control_key == "global"))
    if row is None:
        row = AiWorkforceControlPlane(control_key="global", emergency_suspended=False)
        db.add(row)
        db.flush()
    return row


def is_emergency_suspended(db: Session) -> bool:
    return bool(get_control_plane(db).emergency_suspended)


def set_emergency_suspension(
    db: Session,
    *,
    suspended: bool,
    reason: str,
    actor_user_id: uuid.UUID | None,
) -> AiWorkforceControlPlane:
    row = get_control_plane(db)
    row.emergency_suspended = bool(suspended)
    row.suspend_reason = (reason or "")[:2000]
    row.suspended_by_user_id = actor_user_id
    row.suspended_at = utcnow() if suspended else None
    db.flush()
    db.add(
        AiAuditEvent(
            candidate_user_id=None,
            actor_type="admin",
            event_type="workforce.emergency_suspend" if suspended else "workforce.emergency_resume",
            detail_json={"reason": row.suspend_reason, "actor": str(actor_user_id) if actor_user_id else None},
        )
    )
    return row


def ensure_config(db: Session, candidate_user_id: uuid.UUID) -> AiCandidateServiceConfig:
    """Lazy-create STANDARD default for any candidate. Never upgrades mode automatically."""
    row = db.scalar(
        select(AiCandidateServiceConfig).where(AiCandidateServiceConfig.candidate_user_id == candidate_user_id)
    )
    if row is not None:
        return row
    now = utcnow()
    row = AiCandidateServiceConfig(
        candidate_user_id=candidate_user_id,
        operating_mode="STANDARD",
        workforce_eligible=False,
        enabled_workers=[],
        candidate_budget_usd_monthly=0.0,
        autonomy_level="manual",
        consent_state="pending",
        assignment_status="active",
        execution_paused=False,
        assigned_at=now,
        effective_at=now,
        config_revision=1,
    )
    db.add(row)
    db.flush()
    return row


def config_snapshot(cfg: AiCandidateServiceConfig) -> dict:
    return {
        "candidate_user_id": str(cfg.candidate_user_id),
        "operating_mode": cfg.operating_mode,
        "responsible_internal_agent_id": str(cfg.responsible_internal_agent_id) if cfg.responsible_internal_agent_id else None,
        "workforce_eligible": cfg.workforce_eligible,
        "enabled_workers": list(cfg.enabled_workers or []),
        "candidate_budget_usd_monthly": float(cfg.candidate_budget_usd_monthly or 0),
        "autonomy_level": cfg.autonomy_level,
        "consent_state": cfg.consent_state,
        "assignment_status": cfg.assignment_status,
        "execution_paused": bool(cfg.execution_paused),
        "config_revision": int(cfg.config_revision or 1),
        "assignment_reason": cfg.assignment_reason or "",
        "effective_at": cfg.effective_at.isoformat() if cfg.effective_at else None,
    }


def resolve_enabled_workers(mode: str, requested: Iterable[str] | None) -> list[str]:
    """Validate worker selection; auto-include prerequisites; never allow disabling QC for AI modes."""
    if mode == "STANDARD":
        return []
    requested_set = {str(k).strip() for k in (requested or []) if str(k).strip()}
    unknown = requested_set - ALL_WORKER_KEYS
    if unknown:
        raise AppError("INVALID_WORKERS", f"Unknown worker keys: {sorted(unknown)}", 400)

    if mode == "WORKFORCE":
        # Full eleven-agent set.
        enabled = set(ALL_WORKER_KEYS)
    else:
        # HYBRID — selected workers only, plus prerequisites.
        enabled = set(requested_set)
        if not enabled:
            raise AppError("INVALID_WORKERS", "HYBRID mode requires at least one enabled AI worker.", 400)
        changed = True
        while changed:
            changed = False
            for key in list(enabled):
                for pre in WORKER_PREREQS.get(key, frozenset()):
                    if pre not in enabled:
                        enabled.add(pre)
                        changed = True
        enabled |= ALWAYS_REQUIRED

    # QC cannot be disabled for HYBRID/WORKFORCE.
    enabled |= ALWAYS_REQUIRED
    if len(enabled) > EXPECTED_WORKER_COUNT:
        enabled = set(ALL_WORKER_KEYS)
    order = [spec["worker_key"] for spec in WORKER_SPECS if spec["worker_key"] in enabled]
    return order


def _reconcile_on_mode_change(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    previous_mode: str,
    new_mode: str,
    config_revision: int,
) -> dict:
    """Stop incompatible dispatch; cancel/pause pending workforce tasks when leaving WORKFORCE/HYBRID."""
    cancelled = 0
    paused_workflows = 0
    if previous_mode in {"HYBRID", "WORKFORCE"} and new_mode == "STANDARD":
        workflows = db.scalars(
            select(AiWorkflow).where(
                AiWorkflow.candidate_user_id == candidate_user_id,
                AiWorkflow.status.in_(["active", "paused"]),
            )
        ).all()
        for wf in workflows:
            wf.paused = True
            wf.status = "paused"
            paused_workflows += 1
        open_statuses = {
            "CREATED", "QUEUED", "RUNNING", "WAITING_FOR_DEPENDENCY", "WAITING_FOR_APPROVAL",
            "WAITING_FOR_VERIFICATION", "RETRY_SCHEDULED", "BLOCKED",
        }
        tasks = db.scalars(
            select(AiTask).where(
                AiTask.candidate_user_id == candidate_user_id,
                AiTask.status.in_(sorted(open_statuses)),
            )
        ).all()
        for task in tasks:
            # Prefer cancel over silent complete; preserve history.
            if task.status in {"RUNNING"}:
                task.status = "CANCELLED"
                task.error_code = "MODE_SWITCH"
                task.error_summary = "Cancelled due to operating mode switch to STANDARD."
                task.finished_at = utcnow()
            else:
                task.status = "CANCELLED"
                task.error_code = "MODE_SWITCH"
                task.error_summary = "Cancelled due to operating mode switch to STANDARD."
                task.finished_at = utcnow()
            cancelled += 1
    db.add(
        AiAuditEvent(
            candidate_user_id=candidate_user_id,
            actor_type="system",
            event_type="operating_mode.reconcile",
            detail_json={
                "previous_mode": previous_mode,
                "new_mode": new_mode,
                "cancelled_tasks": cancelled,
                "paused_workflows": paused_workflows,
                "config_revision": config_revision,
            },
        )
    )
    return {"cancelled_tasks": cancelled, "paused_workflows": paused_workflows}


def assign_operating_mode(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    operating_mode: str,
    assigned_by_user_id: uuid.UUID | None,
    reason: str,
    enabled_workers: list[str] | None = None,
    candidate_budget_usd_monthly: float | None = None,
    autonomy_level: str | None = None,
    workforce_eligible: bool | None = None,
    responsible_internal_agent_id: uuid.UUID | None = None,
) -> AiCandidateServiceConfig:
    mode = (operating_mode or "").strip().upper()
    if mode not in OPERATING_MODES:
        raise AppError("INVALID_OPERATING_MODE", "Mode must be STANDARD, HYBRID, or WORKFORCE.", 400)

    cfg = ensure_config(db, candidate_user_id)
    previous = cfg.operating_mode

    if mode in {"HYBRID", "WORKFORCE"} and not settings.ENABLE_AI_WORKFORCE:
        raise AppError("WORKFORCE_DISABLED", "Cannot assign AI modes while ENABLE_AI_WORKFORCE is off.", 409)

    workers = resolve_enabled_workers(mode, enabled_workers)
    autonomy = autonomy_level or ("full_workforce" if mode == "WORKFORCE" else "assisted" if mode == "HYBRID" else "manual")
    if autonomy not in AUTONOMY_LEVELS:
        raise AppError("INVALID_AUTONOMY", f"Unsupported autonomy level: {autonomy}", 400)

    budget = float(candidate_budget_usd_monthly if candidate_budget_usd_monthly is not None else cfg.candidate_budget_usd_monthly or 0)
    if budget < 0:
        raise AppError("INVALID_BUDGET", "Candidate budget cannot be negative.", 400)
    # Internal Agent cannot exceed global monthly ceiling for LIVE (still zero by default).
    global_cap = float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0)
    if budget > global_cap + 1e-9 and global_cap >= 0:
        # Allow storing candidate budget for future use, but never above an explicitly lower admin policy.
        # When global is 0, candidate budgets must also remain 0 for LIVE enforcement.
        if global_cap == 0 and budget > 0:
            raise AppError(
                "BUDGET_POLICY",
                "Global live provider budget is zero; candidate live budgets must remain zero.",
                409,
            )

    eligible = bool(workforce_eligible) if workforce_eligible is not None else (mode != "STANDARD")
    now = utcnow()
    new_revision = int(cfg.config_revision or 1) + 1

    reconcile = _reconcile_on_mode_change(
        db,
        candidate_user_id=candidate_user_id,
        previous_mode=previous,
        new_mode=mode,
        config_revision=new_revision,
    )

    cfg.operating_mode = mode
    cfg.enabled_workers = workers
    cfg.candidate_budget_usd_monthly = budget
    cfg.autonomy_level = autonomy
    cfg.workforce_eligible = eligible
    cfg.assignment_reason = (reason or "")[:2000]
    cfg.assignment_status = "active"
    cfg.assigned_at = now
    cfg.effective_at = now
    cfg.config_revision = new_revision
    if responsible_internal_agent_id is not None:
        cfg.responsible_internal_agent_id = responsible_internal_agent_id
    elif assigned_by_user_id is not None and cfg.responsible_internal_agent_id is None:
        cfg.responsible_internal_agent_id = assigned_by_user_id
    if mode == "STANDARD":
        cfg.execution_paused = False

    history = AiCandidateServiceAssignment(
        candidate_user_id=candidate_user_id,
        assigned_by_user_id=assigned_by_user_id,
        previous_mode=previous,
        new_mode=mode,
        enabled_workers=workers,
        candidate_budget_usd_monthly=budget,
        autonomy_level=autonomy,
        consent_state=cfg.consent_state,
        reason=(reason or "")[:2000],
        status="applied",
        config_revision=new_revision,
        snapshot_json={**config_snapshot(cfg), "reconcile": reconcile},
        effective_at=now,
    )
    db.add(history)
    db.add(
        AiAuditEvent(
            candidate_user_id=candidate_user_id,
            actor_type="internal_agent" if assigned_by_user_id else "system",
            event_type="operating_mode.assigned",
            detail_json=history.snapshot_json,
        )
    )
    db.flush()
    return cfg


def set_candidate_consent(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    granted: bool,
) -> AiCandidateServiceConfig:
    cfg = ensure_config(db, candidate_user_id)
    cfg.consent_state = "granted" if granted else "declined"
    cfg.consent_at = utcnow()
    if not granted and cfg.operating_mode in {"HYBRID", "WORKFORCE"}:
        # Consent decline forces STANDARD without deleting candidate data.
        assign_operating_mode(
            db,
            candidate_user_id=candidate_user_id,
            operating_mode="STANDARD",
            assigned_by_user_id=candidate_user_id,
            reason="Candidate declined workforce consent.",
            enabled_workers=[],
            workforce_eligible=False,
            autonomy_level="manual",
        )
        cfg = ensure_config(db, candidate_user_id)
        cfg.consent_state = "declined"
        cfg.consent_at = utcnow()
    db.flush()
    db.add(
        AiAuditEvent(
            candidate_user_id=candidate_user_id,
            actor_type="candidate",
            event_type="workforce.consent",
            detail_json={"consent_state": cfg.consent_state},
        )
    )
    return cfg


def pause_execution(db: Session, *, candidate_user_id: uuid.UUID, paused: bool, actor_user_id: uuid.UUID | None) -> AiCandidateServiceConfig:
    cfg = ensure_config(db, candidate_user_id)
    cfg.execution_paused = bool(paused)
    cfg.config_revision = int(cfg.config_revision or 1) + 1
    db.flush()
    db.add(
        AiAuditEvent(
            candidate_user_id=candidate_user_id,
            actor_type="internal_agent" if actor_user_id else "system",
            event_type="workforce.pause" if paused else "workforce.resume",
            detail_json={"config_revision": cfg.config_revision},
        )
    )
    return cfg


def list_assignment_history(db: Session, candidate_user_id: uuid.UUID, *, limit: int = 50) -> list[AiCandidateServiceAssignment]:
    return list(
        db.scalars(
            select(AiCandidateServiceAssignment)
            .where(AiCandidateServiceAssignment.candidate_user_id == candidate_user_id)
            .order_by(AiCandidateServiceAssignment.created_at.desc())
            .limit(limit)
        ).all()
    )


def worker_allowed(cfg: AiCandidateServiceConfig, worker_key: str) -> bool:
    if cfg.operating_mode == "STANDARD":
        return False
    if cfg.operating_mode == "WORKFORCE":
        return worker_key in ALL_WORKER_KEYS
    return worker_key in set(cfg.enabled_workers or [])
