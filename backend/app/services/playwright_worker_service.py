"""Durable Playwright claim path for Phase 11 execution requests.

This does not call browser_execution_service.claim_next and does not grant
candidate authorization. BROWSER_WORKERS_ENABLED stays unused here.
"""

from __future__ import annotations

import logging
import os
import uuid
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.application_execution import (
    ApplicationDestination,
    ApplicationExecutionAttempt,
    ApplicationExecutionAuthorization,
    ApplicationExecutionEvent,
    ApplicationExecutionIntervention,
    ApplicationExecutionRequest,
)
from backend.app.models.base import utcnow
from backend.app.models.user import User
from backend.app.models.browser import BrowserWorker, BrowserWorkerState
from backend.app.services import application_execution_service as execution
from backend.app.services import playwright_runtime as runtime

logger = logging.getLogger("applyxai.playwright")
MOCK_HOST = "mock.applyxai.test"
_LEASED = (
    "claimed", "preflight", "running", "human_intervention_required",
    "browser_starting", "context_created", "navigating", "executing", "resuming",
)


def _now():
    return utcnow()


def _log(message: str) -> None:
    lowered = message.lower()
    if any(word in lowered for word in ("password", "otp", "secret", "cookie", "authorization", "token")):
        return
    logger.info(message)


def _attempts(db: Session, request_id) -> list[ApplicationExecutionAttempt]:
    return list(db.scalars(select(ApplicationExecutionAttempt).where(
        ApplicationExecutionAttempt.request_id == request_id
    ).order_by(ApplicationExecutionAttempt.attempt_number.asc())).all())


def _latest(db: Session, request_id) -> ApplicationExecutionAttempt | None:
    rows = _attempts(db, request_id)
    return rows[-1] if rows else None


def authorization_allows(db: Session, request: ApplicationExecutionRequest) -> bool:
    if request.cancel_requested:
        return False
    auth = db.get(ApplicationExecutionAuthorization, request.authorization_id)
    if auth is None or auth.status in {"revoked", "expired"} or auth.revoked_at is not None:
        return False
    if auth.expires_at <= _now() or auth.version != request.version:
        return False
    if auth.job_id != request.job_id or auth.resume_id != request.resume_id or auth.destination_id != request.destination_id:
        return False
    destination = db.get(ApplicationDestination, request.destination_id)
    if destination is None or destination.capability != "authorized_browser":
        return False
    if destination.permission_status != "approved" or not destination.enabled:
        return False
    from backend.app.services import application_execution_service as aes
    from backend.app.services.destination_adapters import BLOCKED_HOSTS

    if destination.host in BLOCKED_HOSTS:
        return False
    # Local mock stays allowed; live hosts need automation_allowed + flags.
    if destination.host == MOCK_HOST and destination.mock_only:
        pass
    elif not aes.destination_is_live_browser(destination):
        return False
    confirmed = db.scalar(select(ApplicationExecutionRequest.id).where(
        ApplicationExecutionRequest.candidate_user_id == request.candidate_user_id,
        ApplicationExecutionRequest.job_id == request.job_id,
        ApplicationExecutionRequest.status == "submitted",
        ApplicationExecutionRequest.id != request.id,
    ))
    return confirmed is None


def register_worker(db: Session, name: str) -> BrowserWorker:
    info = runtime.versions()
    row = db.scalar(select(BrowserWorker).where(BrowserWorker.name == name))
    if row is None:
        row = BrowserWorker(name=name[:64], max_concurrent=settings.PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER)
        db.add(row)
    row.state = BrowserWorkerState.ACTIVE
    row.last_heartbeat_at = _now()
    row.process_id = os.getpid()
    row.runtime_engine = info.get("engine", "")
    row.runtime_version = info.get("playwright", "")
    row.browser_version = info.get("browser", "")
    db.flush()
    return row


def heartbeat(db: Session, worker_name: str, request: ApplicationExecutionRequest | None = None) -> None:
    worker = db.scalar(select(BrowserWorker).where(BrowserWorker.name == worker_name))
    if worker is not None:
        worker.last_heartbeat_at = _now()
        worker.process_id = os.getpid()
    if request is None:
        db.flush()
        return
    result = db.execute(
        update(ApplicationExecutionRequest)
        .where(
            ApplicationExecutionRequest.id == request.id,
            ApplicationExecutionRequest.lease_owner == worker_name,
            ApplicationExecutionRequest.status.in_(_LEASED),
        )
        .values(lease_expires_at=_now() + timedelta(seconds=settings.PLAYWRIGHT_LEASE_SECONDS))
    )
    if result.rowcount != 1:
        raise AppError("LEASE_LOST", "This worker no longer owns the execution.", 409)
    attempt = _latest(db, request.id)
    if attempt is not None:
        attempt.heartbeat_at = _now()
    db.expire(request)
    db.flush()


def claim_next(db: Session, worker_name: str) -> ApplicationExecutionRequest | None:
    if not settings.PLAYWRIGHT_RUNTIME_ENABLED:
        return None
    recover(db)
    worker = register_worker(db, worker_name)
    state = worker.state.value if isinstance(worker.state, BrowserWorkerState) else str(worker.state)
    if state != BrowserWorkerState.ACTIVE.value:
        return None
    now = _now()
    rows = list(db.scalars(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.status == "queued",
        or_(ApplicationExecutionRequest.lease_owner == "", ApplicationExecutionRequest.lease_owner.is_(None)),
    ).order_by(ApplicationExecutionRequest.created_at.asc())).all())
    for candidate in rows:
        busy = db.scalar(select(ApplicationExecutionRequest.id).where(
            ApplicationExecutionRequest.candidate_user_id == candidate.candidate_user_id,
            ApplicationExecutionRequest.status.in_(("claimed", "preflight", "running")),
        ))
        if busy is not None:
            continue
        if not authorization_allows(db, candidate):
            execution._transit(db, candidate, None, "blocked", "authorization_or_destination_rejected")
            db.flush()
            continue
        result = db.execute(
            update(ApplicationExecutionRequest)
            .where(
                ApplicationExecutionRequest.id == candidate.id,
                ApplicationExecutionRequest.status == "queued",
                ApplicationExecutionRequest.lease_owner == "",
            )
            .values(
                status="claimed",
                lease_owner=worker_name,
                lease_expires_at=now + timedelta(seconds=settings.PLAYWRIGHT_LEASE_SECONDS),
            )
        )
        if result.rowcount != 1:
            db.expire(candidate)
            continue
        db.add(ApplicationExecutionEvent(
            request_id=candidate.id,
            actor_user_id=None,
            from_status="queued",
            to_status="claimed",
            reason="playwright_claimed",
            correlation_id=uuid.uuid4().hex,
        ))
        db.expire(candidate)
        fresh = db.get(ApplicationExecutionRequest, candidate.id)
        attempt = ApplicationExecutionAttempt(
            request_id=fresh.id,
            attempt_number=len(_attempts(db, fresh.id)) + 1,
            status="browser_starting",
            worker_name=worker_name,
            started_at=now,
            lease_token=uuid.uuid4().hex,
            heartbeat_at=now,
        )
        db.add(attempt)
        db.flush()
        worker.current_load = 1
        _log(f"claimed execution {fresh.id}")
        return fresh
    return None


def _owned(db: Session, worker_name: str, request_id) -> ApplicationExecutionRequest:
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None or row.lease_owner != worker_name:
        raise AppError("LEASE_LOST", "This worker no longer owns the execution.", 409)
    if row.lease_expires_at is None or row.lease_expires_at <= _now():
        raise AppError("LEASE_LOST", "The execution lease has expired.", 409)
    return row


def execute(db: Session, worker_name: str, request_id, base_url: str = "", scenario: str = "success") -> ApplicationExecutionRequest:
    from backend.app.services.execution_orchestrator import complete_playwright
    return complete_playwright(db, worker_name, request_id, base_url, scenario)



def resume(db: Session, worker_name: str, request_id, base_url: str) -> ApplicationExecutionRequest:
    from backend.app.services.execution_orchestrator import resume as orchestrated
    row = _owned(db, worker_name, request_id)
    user = db.get(User, row.candidate_user_id)
    del base_url
    return orchestrated(db, user, row)


def acknowledge_intervention(db: Session, user, request_id) -> ApplicationExecutionRequest:
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None or row.candidate_user_id != user.id:
        from backend.app.services.staff_service import assert_candidate_assignment
        if row is None:
            raise AppError("NOT_FOUND", "Execution not found.", 404)
        assert_candidate_assignment(db, user.id, row.candidate_user_id)
    intervention = db.scalar(select(ApplicationExecutionIntervention).where(
        ApplicationExecutionIntervention.request_id == row.id,
        ApplicationExecutionIntervention.status == "open",
    ))
    if intervention is None:
        raise AppError("INVALID_TRANSITION", "There is no open intervention.", 409)
    intervention.status = "resolved"
    intervention.assigned_user_id = user.id
    intervention.resolved_at = _now()
    intervention.detail = {"stores_otp": False, "synthetic": True}
    db.flush()
    return row


def recover(db: Session) -> int:
    now = _now()
    changed = 0
    rows = list(db.scalars(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.lease_expires_at.is_not(None),
        ApplicationExecutionRequest.lease_expires_at < now,
        ApplicationExecutionRequest.status.in_(_LEASED),
    )).all())
    for row in rows:
        attempt = _latest(db, row.id)
        navigated = attempt is not None and attempt.result == "navigated"
        if row.status == "human_intervention_required" or navigated:
            row.outcome_uncertain = True
            if row.status == "running":
                execution._transit(db, row, None, "submission_pending_confirmation", "lease_expired_uncertain")
            elif row.status in {"navigating", "executing", "resuming"}:
                execution._transit(db, row, None, "outcome_uncertain", "lease_expired_uncertain")
            if attempt is not None:
                attempt.status = "lease_expired"
            row.lease_owner = ""
            row.lease_expires_at = None
            runtime.close_context(row.id)
            changed += 1
            continue
        if row.status in {"claimed", "preflight"} and len(_attempts(db, row.id)) < settings.PLAYWRIGHT_MAX_ATTEMPTS:
            execution._transit(db, row, None, "queued", "lease_expired")
        elif row.status == "claimed":
            execution._transit(db, row, None, "worker_lost", "worker_lost")
        else:
            execution._transit(db, row, None, "worker_lost" if row.status in {"browser_starting", "context_created", "navigating"} else "cancelled", "worker_lost")
        if attempt is not None:
            attempt.status = "worker_lost" if row.status == "cancelled" else "lease_expired"
        row.lease_owner = ""
        row.lease_expires_at = None
        runtime.close_context(row.id)
        changed += 1
    cutoff = now - timedelta(seconds=settings.PLAYWRIGHT_LEASE_SECONDS * 2)
    workers = list(db.scalars(select(BrowserWorker).where(BrowserWorker.state == BrowserWorkerState.ACTIVE)).all())
    for worker in workers:
        if worker.last_heartbeat_at is not None and worker.last_heartbeat_at < cutoff:
            worker.state = BrowserWorkerState.OFFLINE
            worker.crashed_at = now
            worker.failure_count = (worker.failure_count or 0) + 1
            worker.current_load = 0
            changed += 1
    db.flush()
    return changed


def infrastructure_status(db: Session) -> dict:
    workers = list(db.scalars(select(BrowserWorker).order_by(BrowserWorker.name.asc())).all())
    requests = list(db.scalars(select(ApplicationExecutionRequest)).all())

    def count(status: str) -> int:
        return sum(1 for row in requests if row.status == status)

    def state_of(worker: BrowserWorker) -> str:
        return worker.state.value if isinstance(worker.state, BrowserWorkerState) else str(worker.state)

    return {
        "runtime_enabled": bool(settings.PLAYWRIGHT_RUNTIME_ENABLED),
        "browser_workers_enabled": bool(settings.BROWSER_WORKERS_ENABLED),
        "screenshots_enabled": bool(settings.PLAYWRIGHT_SCREENSHOTS_ENABLED),
        "healthy_workers": sum(1 for worker in workers if state_of(worker) == "active"),
        "unhealthy_workers": sum(1 for worker in workers if state_of(worker) != "active"),
        "active_contexts": len(runtime._state["contexts"]),
        "queued": count("queued"),
        "claimed": count("claimed"),
        "running": count("running"),
        "human_interventions": count("human_intervention_required"),
        "simulated_confirmations": sum(1 for row in requests if row.simulated_confirmation),
        "submitted": count("submitted"),
        "workers": [
            {
                "name": worker.name,
                "state": state_of(worker),
                "process_id": worker.process_id,
                "engine": worker.runtime_engine,
                "runtime_version": worker.runtime_version,
                "browser_version": worker.browser_version,
                "failure_count": worker.failure_count,
            }
            for worker in workers
        ],
    }
