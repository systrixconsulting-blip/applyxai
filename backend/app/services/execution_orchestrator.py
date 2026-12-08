"""One execution path for mock and Playwright adapters.

Adapters return evidence. This module applies the Phase 11 state machine.
Mock runs end on simulated confirmation. Live authorized-browser runs may set status to submitted.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.application_execution import (
    ApplicationDestination,
    ApplicationExecutionAttempt,
    ApplicationExecutionEvidence,
    ApplicationExecutionIntervention,
    ApplicationExecutionRequest,
)
from backend.app.models.base import utcnow
from backend.app.models.user import User
from backend.app.services import application_execution_service as execution
from backend.app.services import playwright_worker_service as workers

MOCK_HOST = "mock.applyxai.test"


@dataclass
class AdapterResult:
    outcome: str
    milestone: str = ""
    intervention_type: str = ""
    runtime_name: str = "mock"
    browser_version: str = ""
    confirmation_ref: str = ""
    synthetic: bool = True
    detail: str = ""


def describe_destination(destination: ApplicationDestination) -> dict:
    live = execution.destination_is_live_browser(destination)
    executable = live or bool(
        destination.mock_only
        and destination.host == MOCK_HOST
        and destination.capability == "authorized_browser"
        and destination.permission_status == "approved"
        and destination.enabled
    )
    return {
        "host": destination.host,
        "capability": destination.capability,
        "mock_only": destination.mock_only,
        "automation_allowed": bool(destination.automation_allowed) if live else False,
        "login_required": False,
        "resume_upload": executable,
        "human_intervention": destination.capability == "human_assisted" or bool(destination.human_intervention),
        "executable": executable,
        "external_contact": live,
    }


def dispatch(db: Session, user: User, request_id, scenario: str = "success") -> ApplicationExecutionRequest:
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    if row.outcome_uncertain or row.status in {"submission_pending_confirmation", "outcome_uncertain", "submitted"}:
        raise AppError("REVIEW_REQUIRED", "The destination outcome is uncertain. It will not be retried.", 409)
    if row.status != "queued":
        raise AppError("INVALID_TRANSITION", "Only a queued execution can run.", 409)
    destination = db.get(ApplicationDestination, row.destination_id)
    from backend.app.services.destination_integration_service import assert_executable
    assert_executable(destination)
    if destination.capability == "human_assisted":
        scenario = "intervention"
    owner = f"mock-{str(user.id).replace('-', '')[:8]}"
    _lease(db, row, owner)
    fresh = db.get(ApplicationExecutionRequest, row.id)
    return _advance(db, fresh, owner, scenario, runtime_name="mock", base_url="")


def resume(db: Session, user: User, row: ApplicationExecutionRequest) -> ApplicationExecutionRequest:
    open_intervention = db.scalar(select(ApplicationExecutionIntervention).where(
        ApplicationExecutionIntervention.request_id == row.id,
        ApplicationExecutionIntervention.status == "open",
    ))
    if (open_intervention is not None and open_intervention.status == "open") or row.status != "human_intervention_required":
        raise AppError("INTERVENTION_REQUIRED", "The intervention is still unresolved.", 409)
    if not workers.authorization_allows(db, row):
        execution._transit(db, row, user.id, "cancelled", "authorization_revoked")
        row.lease_owner = ""
        row.lease_expires_at = None
        return row
    execution._transit(db, row, user.id, "resuming", "intervention_resolved")
    execution._transit(db, row, user.id, "executing", "execution_resumed")
    destination = db.get(ApplicationDestination, row.destination_id)
    if execution.destination_is_live_browser(destination) or (row.mode == "playwright" and destination and not destination.mock_only):
        from backend.app.services import browser_apply_service

        result = browser_apply_service.apply(db, row)
        evidence = AdapterResult(
            outcome={"submitted": "submitted", "paused": "paused", "failure": "failure"}.get(result.outcome, "uncertain"),
            intervention_type=result.intervention_type,
            runtime_name=result.runtime_name,
            browser_version=result.browser_version,
            confirmation_ref=result.confirmation_ref,
            synthetic=False,
            detail=result.detail,
        )
        if evidence.outcome == "paused":
            return _pause(db, row, evidence)
        return _finish(db, row, row.lease_owner or "orchestrator", evidence)
    return _finish(
        db, row, row.lease_owner or "orchestrator",
        AdapterResult(outcome="simulated", milestone="resumed", runtime_name=row.mode or "mock"),
    )


def complete_playwright(db: Session, worker_name: str, request_id, base_url: str = "", scenario: str = "success") -> ApplicationExecutionRequest:
    if not settings.PLAYWRIGHT_RUNTIME_ENABLED:
        raise AppError("RUNTIME_DISABLED", "The Playwright runtime is disabled.", 409)
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None or row.lease_owner != worker_name:
        raise AppError("LEASE_LOST", "This worker no longer owns the execution.", 409)
    if row.lease_expires_at is None or row.lease_expires_at <= utcnow():
        raise AppError("LEASE_LOST", "The execution lease has expired.", 409)
    destination = db.get(ApplicationDestination, row.destination_id)
    if destination is not None and not destination.mock_only and destination.host != MOCK_HOST:
        from backend.app.services import browser_apply_service

        if row.status == "claimed":
            _step(db, row, "browser_starting", "browser_starting", worker_name)
            _step(db, row, "context_created", "context_created", worker_name)
            _step(db, row, "navigating", "navigating", worker_name)
            _step(db, row, "executing", "executing", worker_name)
        result = browser_apply_service.apply(db, row)
        evidence = AdapterResult(
            outcome={"submitted": "submitted", "paused": "paused", "failure": "failure"}.get(result.outcome, "uncertain"),
            intervention_type=result.intervention_type,
            runtime_name=result.runtime_name,
            browser_version=result.browser_version,
            confirmation_ref=result.confirmation_ref,
            synthetic=False,
            detail=result.detail,
        )
        if evidence.outcome == "paused":
            return _pause(db, row, evidence)
        return _finish(db, row, worker_name, evidence)
    evidence = _playwright_evidence(db, row, worker_name, base_url, scenario)
    return _advance_from_claimed(db, row, worker_name, evidence)


def _lease(db: Session, row: ApplicationExecutionRequest, owner: str) -> None:
    now = utcnow()
    result = db.execute(
        update(ApplicationExecutionRequest)
        .where(
            ApplicationExecutionRequest.id == row.id,
            ApplicationExecutionRequest.status == "queued",
            ApplicationExecutionRequest.lease_owner == "",
        )
        .values(
            status="claimed",
            lease_owner=owner,
            lease_expires_at=now + timedelta(seconds=settings.PLAYWRIGHT_LEASE_SECONDS),
            mode="mock",
        )
    )
    if result.rowcount != 1:
        raise AppError("ALREADY_CLAIMED", "This execution was already claimed.", 409)
    db.expire(row)
    fresh = db.get(ApplicationExecutionRequest, row.id)
    attempt = ApplicationExecutionAttempt(
        request_id=fresh.id,
        attempt_number=1 + len(db.scalars(select(ApplicationExecutionAttempt).where(
            ApplicationExecutionAttempt.request_id == fresh.id
        )).all()),
        status="claimed",
        worker_name=owner,
        started_at=now,
        lease_token=owner,
    )
    db.add(attempt)
    db.flush()
    execution._event(
        db, fresh, None, "claimed", "orchestrator_claimed", attempt.id,
        previous_status="queued", actor_type="worker", worker_name=owner,
    )


def _advance(db, row: ApplicationExecutionRequest, owner: str, scenario: str, runtime_name: str, base_url: str):
    if row.cancel_requested:
        execution._transit(db, row, None, "cancelled", "cancelled_before_run")
        _release(row)
        return row
    if not workers.authorization_allows(db, row):
        execution._transit(db, row, None, "cancelled", "authorization_revoked")
        _release(row)
        return row
    evidence = AdapterResult(outcome=_mock_outcome(scenario), milestone=scenario, runtime_name=runtime_name)
    if scenario in {"intervention", "otp", "unexpected"}:
        evidence.outcome = "paused"
        evidence.intervention_type = {"otp": "otp", "unexpected": "unexpected_destination"}.get(scenario, "captcha")
    return _advance_from_claimed(db, row, owner, evidence)


def _advance_from_claimed(db, row, owner: str, evidence: AdapterResult) -> ApplicationExecutionRequest:
    if row.status == "claimed":
        _step(db, row, "browser_starting", "browser_starting", owner)
        _step(db, row, "context_created", "context_created", owner)
        _step(db, row, "navigating", "navigating", owner)
        if row.cancel_requested:
            row.outcome_uncertain = True
            _step(db, row, "outcome_uncertain", "cancelled_after_navigation", owner)
            _release(row)
            return row
        _step(db, row, "executing", "executing", owner)
    if evidence.outcome == "paused":
        return _pause(db, row, evidence)
    return _finish(db, row, owner, evidence)


def _pause(db, row, evidence: AdapterResult) -> ApplicationExecutionRequest:
    attempt = _latest(db, row.id)
    reason = "challenge" if not evidence.synthetic else "synthetic_challenge"
    if row.status != "human_intervention_required":
        execution._transit(db, row, None, "human_intervention_required", reason, attempt.id if attempt else None)
    db.add(ApplicationExecutionIntervention(
        request_id=row.id,
        attempt_id=attempt.id if attempt else None,
        intervention_type=evidence.intervention_type or "captcha",
        status="open",
        requested_at=utcnow(),
        detail={"stores_otp": False, "synthetic": bool(evidence.synthetic), "note": (evidence.detail or "")[:200]},
    ))
    if attempt is not None:
        attempt.status = "human_intervention_required"
    db.flush()
    return row


def _finish(db, row, owner: str, evidence: AdapterResult) -> ApplicationExecutionRequest:
    db.flush()
    attempt = _latest(db, row.id)
    if evidence.outcome == "failure":
        execution._transit(
            db, row, None, "submission_failed",
            "provider_failure" if not evidence.synthetic else "mock_provider_failure",
            attempt.id if attempt else None,
        )
        _release(row)
        if attempt is not None:
            attempt.status = "failed"
            attempt.finished_at = utcnow()
        return row
    if evidence.outcome == "uncertain":
        execution._transit(db, row, None, "outcome_uncertain", "confirmation_missing", attempt.id if attempt else None)
        row.outcome_uncertain = True
        _release(row)
        if attempt is not None:
            attempt.status = "outcome_uncertain"
            attempt.result = "uncertain"
            attempt.finished_at = utcnow()
        return row
    if evidence.outcome == "submitted":
        reference = (evidence.confirmation_ref or f"browser:{row.id.hex[:12]}")[:255]
        result = db.execute(
            update(ApplicationExecutionRequest)
            .where(
                ApplicationExecutionRequest.id == row.id,
                ApplicationExecutionRequest.lease_owner == owner,
                ApplicationExecutionRequest.lease_expires_at > utcnow(),
                ApplicationExecutionRequest.status == "executing",
                ApplicationExecutionRequest.cancel_requested.is_(False),
                ApplicationExecutionRequest.simulated_confirmation.is_(False),
            )
            .values(
                simulated_confirmation=False,
                confirmation_ref=reference,
                status="submitted",
            )
        )
        if result.rowcount != 1:
            db.expire(row)
            fresh = db.get(ApplicationExecutionRequest, row.id)
            if fresh is not None and fresh.status == "submitted":
                return fresh
            if fresh is not None and fresh.status == "executing":
                fresh.outcome_uncertain = True
                execution._transit(
                    db, fresh, None, "outcome_uncertain", "lease_lost_before_confirmation",
                    attempt.id if attempt else None, actor_type="worker", worker_name=owner,
                )
            raise AppError("LEASE_LOST", "The lease was lost before confirmation.", 409)
        db.expire(row)
        fresh = db.get(ApplicationExecutionRequest, row.id)
        execution._event(
            db, fresh, None, "submitted", "browser_submission_confirmed",
            attempt.id if attempt else None, previous_status="executing", actor_type="worker", worker_name=owner,
        )
        fresh.outcome_uncertain = False
        _release(fresh)
        if attempt is not None:
            attempt.status = "completed"
            attempt.result = "submitted"
            attempt.finished_at = utcnow()
        db.add(ApplicationExecutionEvidence(
            request_id=fresh.id,
            attempt_id=attempt.id if attempt else None,
            kind="submission_confirmation",
            reference=reference,
        ))
        execution.mark_application_submitted(db, fresh, confirmation_ref=reference)
        db.flush()
        return fresh
    reference = f"simulated:{row.id.hex[:12]}"
    result = db.execute(
        update(ApplicationExecutionRequest)
        .where(
            ApplicationExecutionRequest.id == row.id,
            ApplicationExecutionRequest.lease_owner == owner,
            ApplicationExecutionRequest.lease_expires_at > utcnow(),
            ApplicationExecutionRequest.status == "executing",
            ApplicationExecutionRequest.cancel_requested.is_(False),
            ApplicationExecutionRequest.simulated_confirmation.is_(False),
        )
        .values(
            simulated_confirmation=True,
            confirmation_ref=reference,
            status="submission_pending_confirmation",
        )
    )
    if result.rowcount != 1:
        db.expire(row)
        fresh = db.get(ApplicationExecutionRequest, row.id)
        if fresh is not None and (fresh.simulated_confirmation or fresh.status == "submission_pending_confirmation"):
            return fresh
        if fresh is not None and fresh.status == "executing":
            fresh.outcome_uncertain = True
            execution._transit(db, fresh, None, "outcome_uncertain", "lease_lost_before_confirmation", attempt.id if attempt else None, actor_type="worker", worker_name=owner)
        raise AppError("LEASE_LOST", "The lease was lost before the simulated confirmation.", 409)
    db.expire(row)
    fresh = db.get(ApplicationExecutionRequest, row.id)
    execution._event(
        db, fresh, None, "submission_pending_confirmation", "simulated_mock_confirmation",
        attempt.id if attempt else None, previous_status="executing", actor_type="worker", worker_name=owner,
    )
    fresh.outcome_uncertain = False
    _release(fresh)
    if attempt is not None:
        attempt.status = "completed"
        attempt.result = "simulated"
        attempt.finished_at = utcnow()
    db.add(ApplicationExecutionEvidence(
        request_id=fresh.id,
        attempt_id=attempt.id if attempt else None,
        kind="simulated_confirmation",
        reference=reference,
    ))
    db.flush()
    return fresh


def _playwright_evidence(db, row, worker_name: str, base_url: str, scenario: str) -> AdapterResult:
    from backend.app.services import playwright_runtime as runtime
    runtime.assert_loopback(base_url)
    if not workers.authorization_allows(db, row):
        raise AppError("AUTHORIZATION_REVOKED", "Authorization is no longer valid.", 409)
    runtime.launch()
    info = runtime.versions()
    runtime.open_context(str(row.id))
    try:
        workers.heartbeat(db, worker_name, row)
        context = runtime.context_for(str(row.id))
        page = context.new_page()
        page.goto(f"{base_url}/landing", timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        target = {"intervention": "/challenge", "otp": "/otp", "failure": "/fail", "unexpected": "/unexpected"}.get(scenario, "/confirm")
        page.goto(f"{base_url}{target}", timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        body = page.inner_text("body")
        page.close()
        attempt = _latest(db, row.id)
        if attempt is not None:
            attempt.result = "navigated"
            attempt.status = "navigating"
        if scenario in {"intervention", "otp", "unexpected"}:
            return AdapterResult(
                outcome="paused",
                intervention_type={"otp": "otp", "unexpected": "unexpected_destination"}.get(scenario, "captcha"),
                runtime_name="playwright",
                browser_version=info.get("browser", ""),
            )
        if scenario == "failure" or "PROVIDER-FAILURE" in body:
            return AdapterResult(outcome="failure", runtime_name="playwright", browser_version=info.get("browser", ""))
        if "SIMULATED-CONFIRMATION" not in body:
            return AdapterResult(outcome="uncertain", runtime_name="playwright", browser_version=info.get("browser", ""))
        return AdapterResult(outcome="simulated", milestone="simulated-confirmation", runtime_name="playwright", browser_version=info.get("browser", ""))
    finally:
        if scenario not in {"intervention", "otp", "unexpected"}:
            runtime.close_context(str(row.id))


def _mock_outcome(scenario: str) -> str:
    if scenario == "failure":
        return "failure"
    if scenario == "uncertain":
        return "uncertain"
    return "simulated"


def _step(db, row, status: str, reason: str, worker_name: str = "") -> None:
    if row.cancel_requested and status not in {"outcome_uncertain", "cancelled"}:
        execution._transit(db, row, None, "cancelled", "cancelled", actor_type="worker", worker_name=worker_name)
        raise AppError("INVALID_TRANSITION", "The execution was cancelled.", 409)
    attempt = _latest(db, row.id)
    execution._transit(
        db, row, None, status, reason, attempt.id if attempt else None,
        actor_type="worker" if worker_name else "system", worker_name=worker_name,
    )
    if attempt is not None:
        attempt.status = status


def _latest(db, request_id):
    rows = list(db.scalars(select(ApplicationExecutionAttempt).where(
        ApplicationExecutionAttempt.request_id == request_id
    ).order_by(ApplicationExecutionAttempt.attempt_number.asc())).all())
    return rows[-1] if rows else None


def _release(row: ApplicationExecutionRequest) -> None:
    row.lease_owner = ""
    row.lease_expires_at = None
    from backend.app.services import playwright_runtime as runtime
    runtime.close_context(str(row.id))
