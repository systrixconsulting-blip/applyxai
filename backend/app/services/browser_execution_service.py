"""Authorized browser executions. Secrets stay in the existing Fernet helper.

The worker does not navigate to websites, solve CAPTCHA, read OTP, or submit
applications. An uncertain external attempt is not retried.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import Institute, InstituteAssignment, User
from backend.app.models.browser import (
    BrowserConsent,
    BrowserCredential,
    BrowserExecution,
    BrowserExecutionEvent,
    BrowserExecutionStatus,
    BrowserIntervention,
    BrowserWorker,
    BrowserWorkerState,
)
from backend.app.models.enums import AssignmentStatus, StaffAssignmentStatus
from backend.app.services import browser_isolation, notification_service, staff_service
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret

log = logging.getLogger("applyxai.browser")

CLAIMABLE = {BrowserExecutionStatus.QUEUED, BrowserExecutionStatus.RETRYING}
TERMINAL = {
    BrowserExecutionStatus.COMPLETED,
    BrowserExecutionStatus.FAILED,
    BrowserExecutionStatus.CANCELLED,
    BrowserExecutionStatus.EXPIRED,
}
HUMAN_REASONS = {"captcha", "mfa", "otp", "website_prohibits", "identity"}
_SECRET_MARKERS = ("password", "otp", "cookie", "authorization", "private key")


def grant_consent(db: Session, candidate: User) -> dict:
    row = _consent(db, candidate.id)
    now = _now()
    if row is None:
        row = BrowserConsent(candidate_user_id=candidate.id, granted_at=now, revoked_at=None)
        db.add(row)
    else:
        row.granted_at = now
        row.revoked_at = None
    db.flush()
    return {"candidate_user_id": str(candidate.id), "granted": True}


def revoke_consent(db: Session, candidate: User) -> dict:
    row = _consent(db, candidate.id)
    if row is not None and row.revoked_at is None:
        row.revoked_at = _now()
        db.flush()
    return {"candidate_user_id": str(candidate.id), "granted": False}


def store_credential(db: Session, candidate: User, label: str, secret: str) -> dict:
    if not secret or len(secret) > 500:
        raise AppError("CREDENTIAL_INVALID", "Enter a credential value.", 422)
    if not label.strip() or len(label) > 64:
        raise AppError("CREDENTIAL_LABEL_INVALID", "Enter a credential label.", 422)
    ciphertext = encrypt_secret(secret)
    row = BrowserCredential(candidate_user_id=candidate.id, label=label.strip(), ciphertext=ciphertext)
    db.add(row)
    db.flush()
    _event(db, None, candidate.id, "credential.stored", "", "", label.strip())
    return {"id": str(row.id), "label": row.label, "configured": True}


def revoke_credential(db: Session, candidate: User, credential_id: uuid.UUID) -> dict:
    row = db.get(BrowserCredential, credential_id)
    if row is None or row.candidate_user_id != candidate.id:
        raise AppError("NOT_FOUND", "Credential not found.", 404)
    row.revoked_at = _now()
    row.ciphertext = encrypt_secret("revoked")
    db.flush()
    return {"id": str(row.id), "revoked": True}


def list_credentials(db: Session, candidate: User) -> list[dict]:
    rows = db.scalars(
        select(BrowserCredential).where(
            BrowserCredential.candidate_user_id == candidate.id,
            BrowserCredential.revoked_at.is_(None),
        )
    )
    return [{"id": str(row.id), "label": row.label, "configured": True} for row in rows]


def credential_for_execution(db: Session, execution: BrowserExecution, credential_id: uuid.UUID) -> str:
    """Worker-only read. Callers must not log or return the value."""
    row = db.get(BrowserCredential, credential_id)
    if row is None or row.revoked_at is not None or row.candidate_user_id != execution.candidate_user_id:
        raise AppError("NOT_FOUND", "Credential not found.", 404)
    _event(db, execution, None, "credential.read", execution.status.value, execution.status.value, row.label)
    return decrypt_secret(row.ciphertext)


def create_execution(
    db: Session,
    actor: User,
    *,
    candidate_id: uuid.UUID,
    idempotency_key: str,
    execution_type: str = "authorized_workflow",
    institute: Institute | None = None,
    scheduled_for: datetime | None = None,
) -> BrowserExecution:
    if execution_type in {"application_submission", "submit_application"}:
        raise AppError("DESTINATION_BLOCKED", "Application submission uses the execution orchestrator.", 409)
    if not idempotency_key or len(idempotency_key) > 80:
        raise AppError("IDEMPOTENCY_KEY_INVALID", "Enter an idempotency key.", 422)
    existing = db.scalar(select(BrowserExecution).where(BrowserExecution.idempotency_key == idempotency_key))
    if existing is not None:
        if existing.candidate_user_id != candidate_id or existing.actor_user_id != actor.id:
            raise AppError("NOT_FOUND", "Execution not found.", 404)
        return existing
    _authorize(db, actor, candidate_id, institute)
    if actor.id == candidate_id:
        institute = None
    _require_consent(db, candidate_id)
    status = BrowserExecutionStatus.SCHEDULED if scheduled_for and scheduled_for > _now() else BrowserExecutionStatus.QUEUED
    row = BrowserExecution(
        candidate_user_id=candidate_id,
        actor_user_id=actor.id,
        institute_id=None if institute is None else institute.id,
        staff_user_id=actor.id if actor.id != candidate_id and _is_staff(db, actor.id) else None,
        execution_type=execution_type[:64] or "authorized_workflow",
        status=status,
        idempotency_key=idempotency_key,
        max_attempts=settings.BROWSER_MAX_ATTEMPTS,
        timeout_seconds=settings.BROWSER_EXECUTION_TIMEOUT_SECONDS,
        scheduled_for=scheduled_for,
        context_id=uuid.uuid4().hex,
    )
    db.add(row)
    db.flush()
    _event(db, row, actor.id, "execution.created", "", status.value, "")
    return row


def list_executions(db: Session, actor: User, *, institute: Institute | None = None) -> list[dict]:
    stmt = select(BrowserExecution).order_by(BrowserExecution.created_at.desc())
    if institute is not None:
        stmt = stmt.where(BrowserExecution.institute_id == institute.id)
    elif not actor.is_admin:
        stmt = stmt.where(
            (BrowserExecution.candidate_user_id == actor.id) | (BrowserExecution.actor_user_id == actor.id)
            | (BrowserExecution.staff_user_id == actor.id)
        )
    return [public_execution(row) for row in db.scalars(stmt.limit(100))]


def get_execution(db: Session, actor: User, execution_id: uuid.UUID, institute: Institute | None = None) -> dict:
    row = _visible(db, actor, execution_id, institute)
    return public_execution(row)


def cancel_execution(db: Session, actor: User, execution_id: uuid.UUID, institute: Institute | None = None) -> dict:
    row = _visible(db, actor, execution_id, institute)
    if row.status in TERMINAL:
        return public_execution(row)
    if row.status in {BrowserExecutionStatus.RUNNING, BrowserExecutionStatus.STARTING}:
        row.cancel_requested = True
        _event(db, row, actor.id, "execution.cancel_requested", row.status.value, row.status.value, "")
    else:
        _transition(db, row, BrowserExecutionStatus.CANCELLED, actor.id, "execution.cancelled", "")
        browser_isolation.close_context(row.context_id)
    db.flush()
    return public_execution(row)


def pause_for_human(db: Session, execution: BrowserExecution, reason: str) -> dict:
    if reason not in HUMAN_REASONS:
        raise AppError("INTERVENTION_REASON_INVALID", "This execution cannot pause for that reason.", 422)
    if reason == "website_prohibits":
        _transition(db, execution, BrowserExecutionStatus.FAILED, None, "execution.prohibited", "website_prohibits")
        execution.failure_category = "website_prohibits"
        execution.failure_retryable = False
        browser_isolation.close_context(execution.context_id)
        db.flush()
        return public_execution(execution)
    _transition(db, execution, BrowserExecutionStatus.WAITING_FOR_HUMAN, None, "execution.human_wait", reason)
    # per-host breaker: captcha/mfa spike suspends host before burning shared IP
    if reason in {"captcha", "mfa", "otp"}:
        try:
            from backend.app.services.browser_pool_service import record_challenge
            record_challenge(execution.source_key or "general")
        except Exception:
            pass
    execution.lease_owner = ""
    execution.lease_expires_at = None
    intervention = BrowserIntervention(
        execution_id=execution.id,
        reason_code=reason,
        status="open",
        expires_at=_now() + timedelta(seconds=settings.BROWSER_INTERVENTION_SECONDS),
    )
    db.add(intervention)
    db.flush()
    notification_service.notify(
        db, execution.candidate_user_id, "browser_execution",
        "A browser execution needs you",
        "A website asked for a human check. Open the execution and continue only if you authorize it.",
        f"/automation",
    )
    return public_execution(execution)


def resume_execution(db: Session, actor: User, execution_id: uuid.UUID, confirmation: str) -> dict:
    if confirmation != "human_confirmed":
        raise AppError("INTERVENTION_UNCONFIRMED", "A human confirmation is required.", 422)
    row = _visible(db, actor, execution_id, None)
    _authorize(db, actor, row.candidate_user_id, None if row.institute_id is None else db.get(Institute, row.institute_id))
    if row.status != BrowserExecutionStatus.WAITING_FOR_HUMAN:
        raise AppError("INTERVENTION_NOT_WAITING", "This execution is not waiting for a person.", 409)
    intervention = db.scalar(
        select(BrowserIntervention).where(
            BrowserIntervention.execution_id == row.id,
            BrowserIntervention.status == "open",
        ).order_by(BrowserIntervention.expires_at.desc())
    )
    if intervention is None or intervention.expires_at <= _now():
        if intervention is not None:
            intervention.status = "expired"
        _transition(db, row, BrowserExecutionStatus.EXPIRED, actor.id, "execution.intervention_expired", "")
        db.flush()
        raise AppError("INTERVENTION_EXPIRED", "This human check has expired.", 409)
    intervention.status = "resolved"
    intervention.resolved_by = actor.id
    _transition(db, row, BrowserExecutionStatus.QUEUED, actor.id, "execution.resumed", intervention.reason_code)
    db.flush()
    return public_execution(row)


def note_external_attempt(db: Session, execution: BrowserExecution) -> None:
    """Record that a remote site may have received an action. Recovery must not repeat it."""
    execution.external_submitted = True
    execution.outcome_uncertain = True
    db.flush()


def register_worker(db: Session, name: str) -> BrowserWorker:
    worker = db.scalar(select(BrowserWorker).where(BrowserWorker.name == name))
    if worker is None:
        worker = BrowserWorker(name=name[:64], state=BrowserWorkerState.ACTIVE, max_concurrent=settings.BROWSER_WORKER_CONCURRENCY)
        db.add(worker)
    worker.state = BrowserWorkerState.ACTIVE
    worker.last_heartbeat_at = _now()
    db.flush()
    return worker


def drain_worker(db: Session, name: str) -> None:
    worker = db.scalar(select(BrowserWorker).where(BrowserWorker.name == name))
    if worker is not None:
        worker.state = BrowserWorkerState.DRAINING
        worker.last_heartbeat_at = _now()
        db.flush()


def claim_next(db: Session, worker_name: str) -> BrowserExecution | None:
    if not settings.BROWSER_WORKERS_ENABLED:
        return None
    recover(db)
    worker = db.scalar(select(BrowserWorker).where(BrowserWorker.name == worker_name))
    if worker is None:
        worker = register_worker(db, worker_name)
    elif worker.state != BrowserWorkerState.ACTIVE:
        return None
    else:
        worker.last_heartbeat_at = _now()
    running = _running_count(db)
    if running >= settings.BROWSER_WORKER_CONCURRENCY:
        return None
    now = _now()
    candidate = db.scalar(
        select(BrowserExecution)
        .where(
            BrowserExecution.status.in_(tuple(CLAIMABLE)),
            BrowserExecution.lease_owner == "",
            (BrowserExecution.scheduled_for.is_(None)) | (BrowserExecution.scheduled_for <= now),
        )
        .order_by(BrowserExecution.created_at.asc())
    )
    if candidate is None:
        return None
    if _source_running(db, candidate.source_key) >= settings.BROWSER_SOURCE_CONCURRENCY:
        return None
    if not _still_authorized(db, candidate):
        _transition(db, candidate, BrowserExecutionStatus.CANCELLED, None, "execution.assignment_revoked", "")
        db.flush()
        return claim_next(db, worker_name)
    result = db.execute(
        update(BrowserExecution)
        .where(
            BrowserExecution.id == candidate.id,
            BrowserExecution.status == candidate.status,
            BrowserExecution.lease_owner == "",
        )
        .values(
            status=BrowserExecutionStatus.STARTING,
            lease_owner=worker_name,
            lease_expires_at=now + timedelta(seconds=settings.BROWSER_LEASE_SECONDS),
            attempt_count=candidate.attempt_count + 1,
        )
    )
    if result.rowcount != 1:
        return None
    db.refresh(candidate)
    worker.current_load = _running_count(db, worker_name)
    _event(db, candidate, None, "execution.claimed", "queued", candidate.status.value, worker_name)
    db.flush()
    return candidate


def run_claimed(db: Session, execution: BrowserExecution) -> dict:
    """Open an isolated context and close it. This does not navigate anywhere."""
    if execution.cancel_requested:
        _transition(db, execution, BrowserExecutionStatus.CANCELLED, None, "execution.cancelled", "")
        browser_isolation.close_context(execution.context_id)
        db.flush()
        return public_execution(execution)
    if not _still_authorized(db, execution):
        _transition(db, execution, BrowserExecutionStatus.CANCELLED, None, "execution.assignment_revoked", "")
        browser_isolation.close_context(execution.context_id)
        db.flush()
        return public_execution(execution)
    _transition(db, execution, BrowserExecutionStatus.RUNNING, None, "execution.started", "")
    execution.started_at = execution.started_at or _now()
    context = browser_isolation.open_context(execution.context_id)
    context.cookies["execution"] = execution.context_id
    browser_isolation.close_context(execution.context_id)
    execution.result_ref = f"context:{execution.context_id[:12]}"
    execution.lease_owner = ""
    execution.lease_expires_at = None
    _transition(db, execution, BrowserExecutionStatus.COMPLETED, None, "execution.completed", "")
    db.flush()
    _log_safe(execution)
    return public_execution(execution)


def recover(db: Session, now: datetime | None = None) -> int:
    now = now or _now()
    changed = 0
    rows = list(db.scalars(
        select(BrowserExecution).where(
            BrowserExecution.status.in_((BrowserExecutionStatus.STARTING, BrowserExecutionStatus.RUNNING)),
        )
    ))
    for row in rows:
        timed_out = row.started_at is not None and row.started_at + timedelta(seconds=row.timeout_seconds) <= now
        lease_lost = row.lease_expires_at is not None and row.lease_expires_at <= now
        if not timed_out and not lease_lost:
            continue
        browser_isolation.close_context(row.context_id)
        row.lease_owner = ""
        row.lease_expires_at = None
        if timed_out:
            _transition(db, row, BrowserExecutionStatus.EXPIRED, None, "execution.timeout", "")
        elif row.external_submitted:
            row.outcome_uncertain = True
            row.failure_category = "uncertain_external"
            row.failure_retryable = False
            _transition(db, row, BrowserExecutionStatus.FAILED, None, "execution.uncertain", "uncertain_external")
        elif row.attempt_count >= row.max_attempts:
            row.failure_category = "retries_exhausted"
            row.failure_retryable = False
            _transition(db, row, BrowserExecutionStatus.FAILED, None, "execution.retries_exhausted", "")
        else:
            row.failure_retryable = True
            row.failure_category = "lease_expired"
            _transition(db, row, BrowserExecutionStatus.RETRYING, None, "execution.retry", "lease_expired")
        changed += 1
    if changed:
        db.flush()
    return changed


def expire_interventions(db: Session, now: datetime | None = None) -> int:
    now = now or _now()
    rows = list(db.scalars(
        select(BrowserIntervention).where(
            BrowserIntervention.status == "open",
            BrowserIntervention.expires_at <= now,
        )
    ))
    for row in rows:
        row.status = "expired"
        execution = db.get(BrowserExecution, row.execution_id)
        if execution is not None and execution.status == BrowserExecutionStatus.WAITING_FOR_HUMAN:
            _transition(db, execution, BrowserExecutionStatus.EXPIRED, None, "execution.intervention_expired", "")
    if rows:
        db.flush()
    return len(rows)


def metrics(db: Session) -> dict:
    counts = {
        status.value: count
        for status, count in db.execute(
            select(BrowserExecution.status, func.count()).group_by(BrowserExecution.status)
        )
    }
    completed = list(db.scalars(
        select(BrowserExecution).where(
            BrowserExecution.status == BrowserExecutionStatus.COMPLETED,
            BrowserExecution.started_at.is_not(None),
            BrowserExecution.finished_at.is_not(None),
        ).limit(100)
    ))
    durations = [(row.finished_at - row.started_at).total_seconds() for row in completed]
    workers = db.scalar(
        select(func.count()).select_from(BrowserWorker).where(BrowserWorker.state == BrowserWorkerState.ACTIVE)
    ) or 0
    return {
        "queue_depth": counts.get("queued", 0) + counts.get("retrying", 0) + counts.get("scheduled", 0),
        "running": counts.get("running", 0) + counts.get("starting", 0),
        "completed": counts.get("completed", 0),
        "failed": counts.get("failed", 0),
        "retries": counts.get("retrying", 0),
        "waiting_for_human": counts.get("waiting_for_human", 0),
        "workers_active": workers,
        "workers_enabled": settings.BROWSER_WORKERS_ENABLED,
        "concurrency_limit": settings.BROWSER_WORKER_CONCURRENCY,
        "average_duration_seconds": None if not durations else sum(durations) / len(durations),
    }


def public_execution(row: BrowserExecution) -> dict:
    return {
        "id": str(row.id),
        "candidate_user_id": str(row.candidate_user_id),
        "actor_user_id": str(row.actor_user_id),
        "institute_id": None if row.institute_id is None else str(row.institute_id),
        "staff_user_id": None if row.staff_user_id is None else str(row.staff_user_id),
        "execution_type": row.execution_type,
        "status": row.status.value,
        "attempt_count": row.attempt_count,
        "failure_category": row.failure_category,
        "result_ref": row.result_ref,
        "outcome_uncertain": row.outcome_uncertain,
        "cancel_requested": row.cancel_requested,
        "started_at": None if row.started_at is None else row.started_at.isoformat(),
        "finished_at": None if row.finished_at is None else row.finished_at.isoformat(),
    }


def _authorize(db: Session, actor: User, candidate_id: uuid.UUID, institute: Institute | None) -> None:
    if actor.id == candidate_id:
        return
    if institute is not None:
        assigned = db.scalar(
            select(InstituteAssignment.id).where(
                InstituteAssignment.institute_id == institute.id,
                InstituteAssignment.student_user_id == candidate_id,
                InstituteAssignment.status == AssignmentStatus.ACTIVE,
            )
        )
        if assigned is None:
            raise AppError("NOT_FOUND", "Execution not found.", 404)
        return
    if _is_staff(db, actor.id):
        staff_service.assert_candidate_assignment(db, actor.id, candidate_id)
        return
    raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)


def _still_authorized(db: Session, execution: BrowserExecution) -> bool:
    if execution.staff_user_id is None:
        return True
    row = db.scalar(
        select(staff_service.StaffCandidateAssignment).where(
            staff_service.StaffCandidateAssignment.staff_user_id == execution.staff_user_id,
            staff_service.StaffCandidateAssignment.candidate_user_id == execution.candidate_user_id,
            staff_service.StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
        )
    )
    return row is not None


def _is_staff(db: Session, user_id: uuid.UUID) -> bool:
    return staff_service.active_membership(db, user_id) is not None


def _require_consent(db: Session, candidate_id: uuid.UUID) -> None:
    row = _consent(db, candidate_id)
    if row is None or row.granted_at is None or row.revoked_at is not None:
        raise AppError("CONSENT_REQUIRED", "The candidate has not authorized browser execution.", 403)


def _consent(db: Session, candidate_id: uuid.UUID) -> BrowserConsent | None:
    return db.scalar(select(BrowserConsent).where(BrowserConsent.candidate_user_id == candidate_id))


def _visible(db: Session, actor: User, execution_id: uuid.UUID, institute: Institute | None) -> BrowserExecution:
    row = db.get(BrowserExecution, execution_id)
    if row is None:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    if institute is not None and row.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    if actor.is_admin and institute is None:
        return row
    if actor.id in {row.candidate_user_id, row.actor_user_id, row.staff_user_id}:
        return row
    raise AppError("NOT_FOUND", "Execution not found.", 404)


def _transition(db, row: BrowserExecution, status: BrowserExecutionStatus, actor_id, event: str, message: str) -> None:
    previous = row.status.value
    row.status = status
    if status in TERMINAL:
        row.finished_at = _now()
        row.lease_owner = ""
        row.lease_expires_at = None
    _event(db, row, actor_id, event, previous, status.value, message)


def _event(db, execution: BrowserExecution | None, actor_id, event_type: str, previous: str, new: str, message: str) -> None:
    safe = message[:240]
    lowered = safe.lower()
    if any(marker in lowered for marker in _SECRET_MARKERS):
        safe = "redacted"
    if execution is None:
        return
    db.add(BrowserExecutionEvent(
        execution_id=execution.id,
        actor_user_id=actor_id,
        event_type=event_type[:64],
        from_status=previous[:32],
        to_status=new[:32],
        message=safe,
    ))


def _running_count(db: Session, worker_name: str | None = None) -> int:
    stmt = select(func.count()).select_from(BrowserExecution).where(
        BrowserExecution.status.in_((BrowserExecutionStatus.STARTING, BrowserExecutionStatus.RUNNING))
    )
    if worker_name is not None:
        stmt = stmt.where(BrowserExecution.lease_owner == worker_name)
    return db.scalar(stmt) or 0


def _source_running(db: Session, source_key: str) -> int:
    return db.scalar(
        select(func.count()).select_from(BrowserExecution).where(
            BrowserExecution.source_key == source_key,
            BrowserExecution.status.in_((BrowserExecutionStatus.STARTING, BrowserExecutionStatus.RUNNING)),
        )
    ) or 0


def _log_safe(execution: BrowserExecution) -> None:
    log.info(
        "browser_execution",
        extra={
            "event": "browser_execution",
            "execution_id": str(execution.id),
            "candidate_user_id": str(execution.candidate_user_id),
            "status": execution.status.value,
            "failure_category": execution.failure_category,
        },
    )


def _now() -> datetime:
    return datetime.now(timezone.utc)
