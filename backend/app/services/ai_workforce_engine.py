"""MP-S5.07–09 durable workflow/task engine with dependencies, leases, and recovery."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Iterable

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import (
    LEGAL_TRANSITIONS,
    TASK_STATUSES,
    AiAuditEvent,
    AiTask,
    AiTaskAttempt,
    AiTaskDependency,
    AiWorker,
    AiWorkflow,
)
from backend.app.models.base import utcnow
from backend.app.services import ai_workforce_registry as registry


TERMINAL = frozenset({"COMPLETED", "FAILED", "CANCELLED", "EXPIRED"})
SUCCESS_FOR_DEPS = frozenset({"COMPLETED"})


def assert_workforce_runtime(*, schedules: bool = False) -> None:
    registry.assert_workforce_enabled()
    if schedules and not settings.AI_WORKFORCE_SCHEDULES_ENABLED:
        raise AppError("WORKFORCE_SCHEDULES_DISABLED", "Scheduled workforce execution is disabled.", 409)


def _audit(db: Session, *, candidate_id, workflow_id=None, task_id=None, event_type: str, detail: dict | None = None):
    db.add(
        AiAuditEvent(
            candidate_user_id=candidate_id,
            workflow_id=workflow_id,
            task_id=task_id,
            actor_type="system",
            event_type=event_type,
            detail_json=detail or {},
        )
    )


def create_workflow(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    goal_summary: str,
    plan_json: dict | None = None,
    template_key: str = "mock_vertical_v1",
    expected_config_revision: int | None = None,
) -> AiWorkflow:
    assert_workforce_runtime()
    from backend.app.services import ai_workforce_router as router

    permit = router.authorize(
        db,
        candidate_user_id=candidate_user_id,
        intent="workforce.task_dispatch",
        expected_config_revision=expected_config_revision,
        require_consent=True,
    )
    registry.ensure_registry(db)
    plan = dict(plan_json or {})
    plan.setdefault("operating_mode", permit.operating_mode)
    plan.setdefault("config_revision", permit.config_revision)
    wf = AiWorkflow(
        candidate_user_id=candidate_user_id,
        status="active",
        goal_summary=(goal_summary or "")[:2000],
        plan_json=plan,
        template_key=template_key,
        config_version=str(permit.config_revision),
    )
    db.add(wf)
    db.flush()
    _audit(
        db,
        candidate_id=candidate_user_id,
        workflow_id=wf.id,
        event_type="workflow.created",
        detail={"operating_mode": permit.operating_mode, "config_revision": permit.config_revision},
    )
    return wf


def create_task(
    db: Session,
    *,
    workflow: AiWorkflow,
    worker_key: str,
    task_type: str,
    idempotency_key: str,
    input_json: dict | None = None,
    priority: int = 100,
    retry_limit: int | None = None,
    timeout_seconds: int | None = None,
    mock_external: bool = True,
    initial_status: str = "CREATED",
) -> AiTask:
    assert_workforce_runtime()
    if workflow.candidate_user_id is None:
        raise AppError("INVALID_WORKFLOW", "Workflow missing candidate ownership.", 400)
    workers = {w.worker_key: w for w in registry.ensure_registry(db)}
    worker = workers.get(worker_key)
    if worker is None or not worker.enabled:
        raise AppError("WORKER_UNAVAILABLE", f"Worker '{worker_key}' is not available.", 409)
    if initial_status not in TASK_STATUSES:
        raise AppError("INVALID_STATUS", f"Unknown status {initial_status}.", 400)

    existing = db.scalar(
        select(AiTask).where(
            AiTask.workflow_id == workflow.id,
            AiTask.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        if existing.candidate_user_id != workflow.candidate_user_id:
            raise AppError("ISOLATION_VIOLATION", "Task ownership mismatch.", 403)
        return existing

    task = AiTask(
        workflow_id=workflow.id,
        worker_id=worker.id,
        candidate_user_id=workflow.candidate_user_id,
        status=initial_status,
        task_type=task_type,
        idempotency_key=idempotency_key,
        priority=priority,
        input_json=input_json or {},
        retry_limit=retry_limit if retry_limit is not None else worker.max_retries,
        timeout_seconds=timeout_seconds if timeout_seconds is not None else worker.timeout_seconds,
        mock_external=mock_external,
    )
    db.add(task)
    db.flush()
    _audit(
        db,
        candidate_id=workflow.candidate_user_id,
        workflow_id=workflow.id,
        task_id=task.id,
        event_type="task.created",
        detail={"worker_key": worker_key, "task_type": task_type},
    )
    return task


def add_dependency(
    db: Session,
    *,
    task: AiTask,
    depends_on: AiTask,
    kind: str = "required",
) -> AiTaskDependency:
    if task.id == depends_on.id:
        raise AppError("CYCLIC_DEPENDENCY", "A task cannot depend on itself.", 400)
    if task.candidate_user_id != depends_on.candidate_user_id:
        raise AppError("ISOLATION_VIOLATION", "Cross-candidate dependencies are forbidden.", 403)
    if task.workflow_id != depends_on.workflow_id:
        raise AppError("INVALID_DEPENDENCY", "Dependencies must stay within one workflow.", 400)
    # Cycle detection via DFS on existing edges + new edge.
    edges: dict[uuid.UUID, list[uuid.UUID]] = {}
    for row in db.scalars(
        select(AiTaskDependency).where(
            AiTaskDependency.task_id.in_(
                select(AiTask.id).where(AiTask.workflow_id == task.workflow_id)
            )
        )
    ).all():
        edges.setdefault(row.task_id, []).append(row.depends_on_task_id)
    edges.setdefault(task.id, []).append(depends_on.id)

    def _reaches(start: uuid.UUID, target: uuid.UUID, seen: set[uuid.UUID]) -> bool:
        if start == target:
            return True
        if start in seen:
            return False
        seen.add(start)
        for nxt in edges.get(start, []):
            if _reaches(nxt, target, seen):
                return True
        return False

    # If depends_on can reach task, adding edge task->depends_on creates a cycle.
    if _reaches(depends_on.id, task.id, set()):
        raise AppError("CYCLIC_DEPENDENCY", "Dependency would create a cycle.", 400)

    existing = db.scalar(
        select(AiTaskDependency).where(
            AiTaskDependency.task_id == task.id,
            AiTaskDependency.depends_on_task_id == depends_on.id,
        )
    )
    if existing:
        return existing
    dep = AiTaskDependency(task_id=task.id, depends_on_task_id=depends_on.id, dependency_kind=kind)
    db.add(dep)
    db.flush()
    if task.status == "CREATED":
        transition(db, task, "WAITING_FOR_DEPENDENCY")
    return dep


def transition(db: Session, task: AiTask, new_status: str, *, error_code: str = "", error_summary: str = "", failure_class: str = "") -> AiTask:
    if new_status not in TASK_STATUSES:
        raise AppError("INVALID_STATUS", f"Unknown status {new_status}.", 400)
    allowed = LEGAL_TRANSITIONS.get(task.status, frozenset())
    if new_status not in allowed and new_status != task.status:
        raise AppError(
            "INVALID_TRANSITION",
            f"Cannot transition task from {task.status} to {new_status}.",
            409,
        )
    if new_status == task.status:
        return task
    task.status = new_status
    if error_code:
        task.error_code = error_code
    if error_summary:
        task.error_summary = error_summary[:500]
    if failure_class:
        task.failure_class = failure_class
    if new_status in TERMINAL:
        task.finished_at = utcnow()
        task.lease_owner = ""
        task.lease_expires_at = None
    db.flush()
    _audit(
        db,
        candidate_id=task.candidate_user_id,
        workflow_id=task.workflow_id,
        task_id=task.id,
        event_type="task.transition",
        detail={"status": new_status},
    )
    return task


def dependencies_satisfied(db: Session, task: AiTask) -> bool:
    deps = db.scalars(select(AiTaskDependency).where(AiTaskDependency.task_id == task.id)).all()
    for dep in deps:
        prereq = db.get(AiTask, dep.depends_on_task_id)
        if prereq is None:
            return False
        if dep.dependency_kind == "optional":
            if prereq.status in {"FAILED", "CANCELLED", "EXPIRED", "BLOCKED"}:
                continue
            if prereq.status not in SUCCESS_FOR_DEPS and prereq.status not in TERMINAL:
                return False
            continue
        if dep.dependency_kind in {"quality_gate", "approval_gate", "verification_gate", "required"}:
            if prereq.status == "FAILED" and dep.dependency_kind == "quality_gate":
                return False
            if prereq.status not in SUCCESS_FOR_DEPS:
                return False
    return True


def enqueue_ready(db: Session, workflow_id: uuid.UUID) -> list[AiTask]:
    """Move CREATED / WAITING_FOR_DEPENDENCY tasks to QUEUED when prerequisites pass."""
    ready: list[AiTask] = []
    tasks = db.scalars(
        select(AiTask).where(
            AiTask.workflow_id == workflow_id,
            AiTask.status.in_(["CREATED", "WAITING_FOR_DEPENDENCY", "BLOCKED"]),
        )
    ).all()
    for task in tasks:
        if not dependencies_satisfied(db, task):
            # Propagate hard failures
            deps = db.scalars(select(AiTaskDependency).where(AiTaskDependency.task_id == task.id)).all()
            for dep in deps:
                if dep.dependency_kind == "optional":
                    continue
                prereq = db.get(AiTask, dep.depends_on_task_id)
                if prereq and prereq.status in {"FAILED", "CANCELLED", "EXPIRED"}:
                    transition(
                        db, task, "BLOCKED",
                        error_code="DEPENDENCY_FAILED",
                        error_summary=f"Prerequisite {prereq.task_type} is {prereq.status}.",
                        failure_class="dependency",
                    )
            continue
        if task.status in {"CREATED", "WAITING_FOR_DEPENDENCY", "BLOCKED"}:
            # BLOCKED may only resume via explicit transition to QUEUED when deps now pass.
            if task.status == "BLOCKED":
                transition(db, task, "QUEUED")
            elif task.status == "CREATED":
                transition(db, task, "QUEUED")
            else:
                transition(db, task, "QUEUED")
            ready.append(task)
    return ready


def claim_next(
    db: Session,
    *,
    worker_name: str,
    lease_seconds: int = 30,
    candidate_user_id: uuid.UUID | None = None,
) -> AiTask | None:
    assert_workforce_runtime()
    now = utcnow()
    q = (
        select(AiTask)
        .where(AiTask.status == "QUEUED")
        .order_by(AiTask.priority.asc(), AiTask.created_at.asc())
        .with_for_update(skip_locked=True)
    )
    if candidate_user_id is not None:
        q = q.where(AiTask.candidate_user_id == candidate_user_id)
    # SQLite tests may not support SKIP LOCKED — fall back.
    try:
        task = db.scalars(q).first()
    except Exception:
        task = db.scalars(
            select(AiTask).where(AiTask.status == "QUEUED").order_by(AiTask.priority.asc(), AiTask.created_at.asc())
        ).first()
        if task is None:
            return None
        # optimistic claim
        result = db.execute(
            update(AiTask)
            .where(AiTask.id == task.id, AiTask.status == "QUEUED", AiTask.fencing_token == task.fencing_token)
            .values(
                status="RUNNING",
                lease_owner=worker_name,
                lease_expires_at=now + timedelta(seconds=lease_seconds),
                fencing_token=task.fencing_token + 1,
                attempt_count=task.attempt_count + 1,
                started_at=now,
            )
        )
        if result.rowcount != 1:
            return None
        db.refresh(task)
        _record_attempt(db, task, worker_name)
        return task

    if task is None:
        return None
    task.status = "RUNNING"
    task.lease_owner = worker_name
    task.lease_expires_at = now + timedelta(seconds=lease_seconds)
    task.fencing_token += 1
    task.attempt_count += 1
    task.started_at = now
    db.flush()
    _record_attempt(db, task, worker_name)
    return task


def _record_attempt(db: Session, task: AiTask, worker_name: str) -> AiTaskAttempt:
    worker = db.get(AiWorker, task.worker_id)
    attempt = AiTaskAttempt(
        task_id=task.id,
        attempt_number=task.attempt_count,
        status="RUNNING",
        worker_key=worker.worker_key if worker else "",
        fencing_token=task.fencing_token,
        started_at=utcnow(),
    )
    db.add(attempt)
    db.flush()
    return attempt


def heartbeat(db: Session, task: AiTask, *, worker_name: str, fencing_token: int, lease_seconds: int = 30) -> None:
    if task.lease_owner != worker_name or task.fencing_token != fencing_token:
        raise AppError("STALE_WORKER", "Stale worker rejected; lease/fencing mismatch.", 409)
    task.lease_expires_at = utcnow() + timedelta(seconds=lease_seconds)
    db.flush()


def complete_task(
    db: Session,
    task: AiTask,
    *,
    worker_name: str,
    fencing_token: int,
    output_json: dict,
    output_ref: str = "",
) -> AiTask:
    if task.lease_owner != worker_name or task.fencing_token != fencing_token:
        raise AppError("STALE_WORKER", "Stale worker cannot complete this task.", 409)
    if not isinstance(output_json, dict):
        raise AppError("INVALID_OUTPUT", "Task output must be a validated object.", 400)
    task.output_json = output_json
    task.output_ref = output_ref
    transition(db, task, "COMPLETED")
    attempt = db.scalar(
        select(AiTaskAttempt).where(
            AiTaskAttempt.task_id == task.id,
            AiTaskAttempt.attempt_number == task.attempt_count,
        )
    )
    if attempt:
        attempt.status = "COMPLETED"
        attempt.finished_at = utcnow()
        attempt.detail_json = {"output_ref": output_ref}
    db.flush()
    enqueue_ready(db, task.workflow_id)
    return task


def fail_task(
    db: Session,
    task: AiTask,
    *,
    worker_name: str,
    fencing_token: int,
    error_code: str,
    error_summary: str,
    failure_class: str = "execution",
    retry: bool = False,
) -> AiTask:
    if task.lease_owner != worker_name or task.fencing_token != fencing_token:
        raise AppError("STALE_WORKER", "Stale worker cannot fail this task.", 409)
    attempt = db.scalar(
        select(AiTaskAttempt).where(
            AiTaskAttempt.task_id == task.id,
            AiTaskAttempt.attempt_number == task.attempt_count,
        )
    )
    if attempt:
        attempt.status = "FAILED"
        attempt.error_summary = error_summary[:500]
        attempt.finished_at = utcnow()
    if retry and task.attempt_count <= task.retry_limit and not task.requires_reconcile:
        task.next_retry_at = utcnow() + timedelta(seconds=min(60, 2 ** task.attempt_count))
        transition(db, task, "RETRY_SCHEDULED", error_code=error_code, error_summary=error_summary, failure_class=failure_class)
    else:
        transition(db, task, "FAILED", error_code=error_code, error_summary=error_summary, failure_class=failure_class)
        # Block dependents
        for dep in db.scalars(select(AiTaskDependency).where(AiTaskDependency.depends_on_task_id == task.id)).all():
            child = db.get(AiTask, dep.task_id)
            if child and child.status not in TERMINAL and dep.dependency_kind != "optional":
                transition(
                    db, child, "BLOCKED",
                    error_code="DEPENDENCY_FAILED",
                    error_summary=f"Blocked by failed task {task.task_type}.",
                    failure_class="dependency",
                )
    db.flush()
    return task


def recover_expired_leases(db: Session) -> int:
    """Return expired RUNNING tasks to RETRY_SCHEDULED or FAILED."""
    now = utcnow()
    count = 0
    rows = db.scalars(
        select(AiTask).where(AiTask.status == "RUNNING", AiTask.lease_expires_at.is_not(None), AiTask.lease_expires_at < now)
    ).all()
    for task in rows:
        task.lease_owner = ""
        if task.attempt_count <= task.retry_limit and not task.requires_reconcile:
            task.next_retry_at = now
            transition(db, task, "RETRY_SCHEDULED", error_code="LEASE_EXPIRED", error_summary="Lease expired.", failure_class="timeout")
        else:
            transition(db, task, "FAILED", error_code="LEASE_EXPIRED", error_summary="Lease expired.", failure_class="timeout")
        count += 1
    return count


def promote_retries(db: Session) -> int:
    now = utcnow()
    count = 0
    rows = db.scalars(
        select(AiTask).where(AiTask.status == "RETRY_SCHEDULED", AiTask.next_retry_at.is_not(None), AiTask.next_retry_at <= now)
    ).all()
    for task in rows:
        transition(db, task, "QUEUED")
        count += 1
    return count


def cancel_workflow(db: Session, workflow: AiWorkflow) -> None:
    workflow.status = "cancelled"
    workflow.cancelled_at = utcnow()
    for task in db.scalars(select(AiTask).where(AiTask.workflow_id == workflow.id)).all():
        if task.status not in TERMINAL:
            # Force cancel via allowed path when possible
            if task.status in LEGAL_TRANSITIONS and "CANCELLED" in LEGAL_TRANSITIONS[task.status]:
                transition(db, task, "CANCELLED")
            else:
                task.status = "CANCELLED"
                task.finished_at = utcnow()
    db.flush()


def tasks_for_candidate(db: Session, candidate_user_id: uuid.UUID) -> list[AiTask]:
    return list(
        db.scalars(
            select(AiTask).where(AiTask.candidate_user_id == candidate_user_id).order_by(AiTask.created_at.asc())
        ).all()
    )
