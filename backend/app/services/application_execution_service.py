"""Controlled execution after a separate candidate authorization.

Mock mode does not launch a browser, does not claim a browser worker, and does
not contact a destination.
"""

import uuid
from datetime import timedelta
from urllib.parse import urlsplit

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.application_execution import (
    ACTIVE_REQUESTS,
    ApplicationDestination,
    ApplicationExecutionAttempt,
    ApplicationExecutionAuthorization,
    ApplicationExecutionEvent,
    ApplicationExecutionEvidence,
    ApplicationExecutionIntervention,
    ApplicationExecutionRequest,
)
from backend.app.models.application_preparation import (
    ApplicationPreparation,
    ApplicationPreparationApproval,
)
from backend.app.models.base import utcnow
from backend.app.models.job import Job
from backend.app.models.resume import Resume
from backend.app.models.user import User
from backend.app.services.staff_service import assert_candidate_assignment

STATEMENT = "I authorize submission of this application for this job only. I can revoke it before it is consumed."
TRANSITIONS = {
    "queued": {"claimed", "cancelled", "expired", "blocked"},
    "claimed": {"browser_starting", "preflight", "cancelled", "queued", "blocked", "worker_lost"},
    "browser_starting": {"context_created", "cancelled", "worker_lost", "blocked"},
    "context_created": {"navigating", "cancelled", "worker_lost"},
    "navigating": {"executing", "outcome_uncertain", "cancelled", "worker_lost"},
    "executing": {
        "human_intervention_required", "submission_pending_confirmation", "submitted", "submission_failed",
        "outcome_uncertain", "cancelled",
    },
    "resuming": {"executing", "cancelled", "outcome_uncertain"},
    "preflight": {"running", "blocked", "cancelled", "queued"},
    "running": {
        "human_intervention_required", "submission_pending_confirmation", "submission_failed",
        "cancelled", "outcome_uncertain",
    },
    "human_intervention_required": {"resuming", "running", "cancelled", "blocked", "outcome_uncertain"},
    "submission_pending_confirmation": {"submitted", "submission_failed"},
    "submitted": set(),
    "submission_failed": set(),
    "cancelled": set(),
    "expired": set(),
    "blocked": set(),
    "outcome_uncertain": set(),
    "worker_lost": set(),
}
INTERVENTION_TYPES = {
    "captcha", "otp", "mfa", "identity", "additional_questions", "document_clarification",
    "unsupported_form", "unexpected_destination",
}


def _now():
    return utcnow()


def _event(db, row, actor_id, new_status, reason, attempt_id=None, *, previous_status=None, actor_type="", worker_name=""):
    db.add(ApplicationExecutionEvent(
        request_id=row.id,
        attempt_id=attempt_id,
        actor_user_id=actor_id,
        actor_type=actor_type or ("user" if actor_id else "system"),
        worker_name=(worker_name or "")[:64],
        from_status=row.status if previous_status is None else previous_status,
        to_status=new_status,
        reason=reason[:120],
        correlation_id=uuid.uuid4().hex,
    ))
    db.flush()


def _transit(db, row, actor_id, status, reason, attempt_id=None, *, actor_type="", worker_name=""):
    if status not in TRANSITIONS.get(row.status, set()):
        raise AppError("INVALID_TRANSITION", f"Cannot move from {row.status} to {status}.", 409)
    previous = row.status
    _event(
        db, row, actor_id, status, reason, attempt_id,
        previous_status=previous, actor_type=actor_type, worker_name=worker_name,
    )
    row.status = status
    if status in FAILURE_ALERTS:
        _alert_failure(db, row, status)


FAILURE_ALERTS = {
    "submission_failed": "The application could not be submitted.",
    "outcome_uncertain": "We cannot tell whether the application went through. Check the employer's portal before trying again.",
    "worker_lost": "The run stopped unexpectedly and can be queued again.",
}


def _alert_failure(db, row, status: str) -> None:
    """Tell the assigned agent and the candidate when a run ends badly, so it is never silent."""
    from backend.app.services.notification_service import notify

    try:
        with db.begin_nested():
            preparation = db.get(ApplicationPreparation, row.preparation_id)
            job = db.get(Job, row.job_id) if row.job_id else None
            title = (job.title if job is not None else "") or "an application"
            message = f"{title}: {FAILURE_ALERTS[status]}"
            if preparation is not None and preparation.staff_user_id:
                notify(db, preparation.staff_user_id, "application_run_failed", "An application run needs attention", message,
                       f"/internal/executions?id={row.id}")
            notify(db, row.candidate_user_id, "application_run_failed", "An application run needs attention", message,
                   "/app/applications")
    except Exception:  # an alert must never break the state change itself
        pass


def _load_preparation(db, preparation_id, user: User) -> ApplicationPreparation:
    row = db.get(ApplicationPreparation, preparation_id)
    if row is None or row.user_id != user.id:
        raise AppError("NOT_FOUND", "Preparation not found.", 404)
    return row


def _approval(db, row: ApplicationPreparation, role: str):
    return db.scalar(select(ApplicationPreparationApproval).where(
        ApplicationPreparationApproval.preparation_id == row.id,
        ApplicationPreparationApproval.version == row.version,
        ApplicationPreparationApproval.role == role,
        ApplicationPreparationApproval.withdrawn_at.is_(None),
    ))


def _destination_for_url(db, url: str) -> tuple[ApplicationDestination, str]:
    parts = urlsplit((url or "").strip())
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme != "https" or parts.username or parts.password or not host or host.replace(".", "").isdigit():
        raise AppError("DESTINATION_REJECTED", "The destination URL is not an approved https host.", 422)
    destination = db.scalar(select(ApplicationDestination).where(ApplicationDestination.host == host))
    if destination is None or destination.capability in {"blocked", "unsupported"}:
        raise AppError("DESTINATION_BLOCKED", "This destination is not an approved execution path.", 409)
    from backend.app.services.destination_integration_service import assert_executable
    assert_executable(destination)
    return destination, url.strip()


def _preflight(db, user: User, row: ApplicationPreparation, authorization, resume_id):
    if not user.is_active:
        raise AppError("ACCOUNT_INACTIVE", "The candidate account is not active.", 403)
    job = db.get(Job, row.job_id)
    if job is None or job.canonical_job_id is not None or job.verification_status == "needs_review":
        raise AppError("JOB_UNAVAILABLE", "The job is not available.", 409)
    from backend.app.services import job_verification_service

    job_verification_service.block_if_scam(db, job)  # a scam or agent-rejected job is never sent, whatever was approved
    if row.status != "agent_approved" or row.candidate_approval_status != "approved" or row.agent_approval_status != "approved":
        raise AppError("APPROVAL_REQUIRED", "Candidate and Internal Agent approval must both be current.", 409)
    if _approval(db, row, "candidate") is None or _approval(db, row, "agent") is None:
        raise AppError("APPROVAL_REQUIRED", "A current approval record is missing.", 409)
    if any(item.get("required") and not item.get("answer") for item in (row.answers or [])):
        raise AppError("VALIDATION_REQUIRED", "Required answers are incomplete.", 409)
    resume = db.get(Resume, resume_id)
    allowed = str((row.customized_resume or {}).get("customized_resume_id") or "")
    if resume is None or resume.user_id != user.id or str(resume.id) != allowed:
        raise AppError("RESUME_REJECTED", "That resume is not approved for this application.", 409)
    job_url = (job.job_url or "").strip()
    apply_url = (job.application_url or job.job_url or "").strip()
    if apply_url.lower().startswith("mailto:"):
        raise AppError("DESTINATION_REJECTED", "This job uses email apply, not a web destination.", 422)
    # Permission is always tied to the employer listing host. application_url may point at a
    # disposable loopback fixture outside production for Playwright integration tests.
    permission_url = job_url if job_url.lower().startswith("https://") else apply_url
    destination, _url = _destination_for_url(db, permission_url)
    nav_host = (urlsplit(apply_url).hostname or "").lower().rstrip(".")
    if nav_host and nav_host != destination.host and not nav_host.endswith("." + destination.host):
        from backend.app.core.config import settings

        loopback = nav_host in {"127.0.0.1", "localhost", "::1"}
        if not (
            loopback
            and settings.APP_ENV != "production"
            and settings.DESTINATION_INTEGRATIONS_ENABLED
            and settings.PLAYWRIGHT_RUNTIME_ENABLED
        ):
            raise AppError(
                "DESTINATION_BLOCKED",
                "Apply URL host does not match the approved destination.",
                409,
            )
    if authorization is not None:
        if authorization.status != "authorized" or authorization.revoked_at is not None:
            raise AppError("AUTHORIZATION_INVALID", "Submission authorization is not active.", 409)
        if authorization.expires_at <= _now():
            authorization.status = "expired"
            raise AppError("AUTHORIZATION_EXPIRED", "Submission authorization has expired.", 409)
        if authorization.version != row.version or authorization.job_id != row.job_id or authorization.resume_id != resume.id:
            raise AppError("AUTHORIZATION_MISMATCH", "Authorization does not match this preparation version.", 409)
        if authorization.destination_id != destination.id:
            raise AppError("DESTINATION_MISMATCH", "Authorization does not match this destination.", 409)
    confirmed = db.scalar(select(ApplicationExecutionRequest.id).where(
        ApplicationExecutionRequest.candidate_user_id == user.id,
        ApplicationExecutionRequest.job_id == row.job_id,
        ApplicationExecutionRequest.status == "submitted",
    ))
    if confirmed is not None:
        raise AppError("ALREADY_SUBMITTED", "This application already has a confirmed submission.", 409)
    return job, destination, resume


def agent_readiness(db, row: ApplicationPreparation) -> dict:
    """Is this package ready for the assigned agent to run? Both approvals must be current, then the same checks that
    guard every run are applied (answers, resume, job, destination)."""
    if row.status != "agent_approved" or row.candidate_approval_status != "approved" or row.agent_approval_status != "approved":
        return {"ready": False, "reason": "Waiting for both the candidate's approval and yours.", "run_id": None}
    active = db.scalar(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.preparation_id == row.id,
        ApplicationExecutionRequest.status.in_(tuple(ACTIVE_REQUESTS)),
    ))
    if active is not None:
        return {"ready": False, "reason": "A run is already in progress for this application.", "run_id": active.id}
    simulated = db.scalar(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.preparation_id == row.id,
        ApplicationExecutionRequest.simulated_confirmation.is_(True),
        ApplicationExecutionRequest.status.in_(("submission_pending_confirmation", "submitted")),
    ))
    if simulated is not None:
        job = db.get(Job, row.job_id)
        return {
            "ready": False,
            "manual_only": True,
            "job_url": job.job_url if job is not None else "",
            "reason": "The last run was simulated: nothing was sent to the employer. Apply by hand, then mark it applied.",
            "run_id": simulated.id,
        }
    from backend.app.services import job_brief_service

    if not job_brief_service.approval_ref(db, row.user_id):
        return {
            "ready": False,
            "reason": "The candidate has not sent a current job brief, so they have not allowed your agent to run applications.",
            "run_id": None,
        }
    candidate = db.get(User, row.user_id)
    resume_id = (row.customized_resume or {}).get("customized_resume_id")
    if candidate is None or not resume_id:
        return {"ready": False, "reason": "The customized resume is missing. Prepare the package again.", "run_id": None}
    try:
        job, destination, _resume = _preflight(db, candidate, row, None, uuid.UUID(str(resume_id)))
    except AppError as exc:
        if exc.code in MANUAL_ONLY_CODES:
            job = db.get(Job, row.job_id)
            return {
                "ready": False,
                "manual_only": True,
                "job_url": job.job_url if job is not None else "",
                "reason": "This job's site (for example LinkedIn or Naukri) cannot be applied to automatically. "
                          "Open the job, apply by hand, then mark it applied.",
                "run_id": None,
            }
        return {"ready": False, "reason": exc.message, "run_id": None}
    from backend.app.core.config import settings
    from backend.app.services.destination_adapters import MOCK_HOST

    live = destination_is_live_browser(destination)
    if destination.host != MOCK_HOST and not destination.mock_only and not live:
        if not settings.DESTINATION_INTEGRATIONS_ENABLED or not settings.PLAYWRIGHT_RUNTIME_ENABLED:
            return {
                "ready": False,
                "reason": "Automated apply is off for this destination. Enable destination integrations and the Playwright worker, or apply by hand.",
                "run_id": None,
                "manual_only": True,
                "job_url": job.job_url if job is not None else "",
            }
        return {
            "ready": False,
            "reason": "This destination is not approved for automated apply yet.",
            "run_id": None,
            "manual_only": True,
            "job_url": job.job_url if job is not None else "",
        }
    reason = (
        "Both approvals are current. The Playwright worker will open the employer apply page."
        if live else
        "Both approvals are current and every check passed."
    )
    return {"ready": True, "reason": reason, "run_id": None, "live": live}


MANUAL_ONLY_CODES = {"DESTINATION_BLOCKED", "DESTINATION_REJECTED"}


def destination_is_live_browser(destination: ApplicationDestination | None) -> bool:
    """True when Playwright should submit to a real approved host (not the local mock)."""
    from backend.app.core.config import settings
    from backend.app.services.destination_adapters import BLOCKED_HOSTS, MOCK_HOST

    if destination is None:
        return False
    if destination.host in BLOCKED_HOSTS or destination.host == MOCK_HOST or destination.mock_only:
        return False
    if destination.integration_method != "authorized_browser" or destination.capability != "authorized_browser":
        return False
    if destination.permission_status != "approved" or not destination.enabled or not destination.automation_allowed:
        return False
    if not (settings.DESTINATION_INTEGRATIONS_ENABLED and settings.PLAYWRIGHT_RUNTIME_ENABLED):
        return False
    if settings.APP_ENV == "production" and not settings.ALLOW_LIVE_EXTERNAL_ACTIONS:
        return False
    return True


def mark_application_submitted(db, request: ApplicationExecutionRequest, *, confirmation_ref: str) -> None:
    """Record the catalogue Application as applied after a real confirmed submission."""
    from backend.app.models import Application, ApplicationStatus
    from backend.app.services import ai_workforce_ledger as ledger

    application = db.scalar(select(Application).where(
        Application.user_id == request.candidate_user_id, Application.job_id == request.job_id,
    ))
    if application is None:
        application = Application(user_id=request.candidate_user_id, job_id=request.job_id)
        db.add(application)
    application.status = ApplicationStatus.APPLIED
    application.applied_at = utcnow()
    application.failure_reason = ""
    application.external_application_id = (confirmation_ref or f"execution:{request.id}")[:255]
    if request.resume_id:
        application.resume_id = request.resume_id
    claim = ledger.find_active(
        db,
        candidate_user_id=request.candidate_user_id,
        action_kind="application_submit",
        resource_key=str(request.job_id),
    )
    if claim is not None and claim.status == "claimed":
        ledger.complete(
            db, claim, fencing_token=claim.fencing_token,
            evidence={"execution_request_id": str(request.id), "confirmation_ref": confirmation_ref},
        )
    db.flush()


def mark_applied_manually(db, agent: User, preparation_id):
    """The assigned agent applied by hand on a site that cannot be automated. Needs both approvals and a blocked
    destination; records the application as applied. No employer is contacted by the system."""
    from backend.app.models import Application, ApplicationStatus
    from backend.app.services import application_preparation_service as prep

    row = prep._assigned(db, agent, prep._load(db, preparation_id))
    state = agent_readiness(db, row)
    if not state.get("manual_only"):
        raise AppError("NOT_MANUAL", "This application can be run normally; use Run.", 409)
    resume_id = (row.customized_resume or {}).get("customized_resume_id")
    application = db.scalar(select(Application).where(Application.user_id == row.user_id, Application.job_id == row.job_id))
    if application is None:
        application = Application(user_id=row.user_id, job_id=row.job_id)
        db.add(application)
    application.status = ApplicationStatus.APPLIED
    application.applied_at = utcnow()
    application.failure_reason = ""
    application.external_application_id = f"manual-agent:{agent.id}"
    if resume_id:
        application.resume_id = uuid.UUID(str(resume_id))
    db.flush()
    return application


def run_for_candidate(db, agent: User, preparation_id):
    """An assigned agent runs an approved package. Live destinations queue for the Playwright worker; the local mock still
    runs inline and never contacts an employer."""
    from backend.app.core.config import settings
    from backend.app.services import application_preparation_service as prep
    from backend.app.services import job_brief_service

    row = prep._assigned(db, agent, prep._load(db, preparation_id))
    state = agent_readiness(db, row)
    if not state["ready"]:
        raise AppError("NOT_READY", state["reason"], 409)
    candidate = db.get(User, row.user_id)
    ref = job_brief_service.approval_ref(db, row.user_id)
    authorization = begin_authorization(db, candidate, row.id, uuid.UUID(str(row.customized_resume["customized_resume_id"])))
    authorization = grant_authorization(db, candidate, authorization.id, "", standing=ref)
    destination = db.get(ApplicationDestination, authorization.destination_id)
    live = destination_is_live_browser(destination)
    if live and not settings.PLAYWRIGHT_RUNTIME_ENABLED:
        raise AppError("RUNTIME_DISABLED", "The Playwright worker is not running, so this application cannot be submitted yet.", 409)
    request = request_execution(
        db, candidate, authorization.id, f"agentrun-{row.id.hex[:24]}-{row.version}",
        mode="playwright" if live else "mock",
    )
    db.commit()
    if live:
        return request
    return run_mock(db, candidate, request.id, "success")


def begin_authorization(db, user: User, preparation_id, resume_id):
    row = _load_preparation(db, preparation_id, user)
    job, destination, resume = _preflight(db, user, row, None, resume_id)
    current = db.scalar(select(ApplicationExecutionAuthorization).where(
        ApplicationExecutionAuthorization.preparation_id == row.id,
        ApplicationExecutionAuthorization.version == row.version,
        ApplicationExecutionAuthorization.status.in_(("awaiting_candidate_authorization", "authorized")),
    ))
    if current is not None:
        return current
    created = ApplicationExecutionAuthorization(
        candidate_user_id=user.id,
        preparation_id=row.id,
        job_id=job.id,
        destination_id=destination.id,
        resume_id=resume.id,
        version=row.version,
        status="awaiting_candidate_authorization",
        expires_at=_now() + timedelta(hours=24),
    )
    db.add(created)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("AUTHORIZATION_EXISTS", "An authorization is already open for this version.", 409) from exc
    return created


def grant_authorization(db, user: User, authorization_id, statement: str, standing: str = ""):
    """`standing` references the candidate's recorded standing consent and replaces the per-job statement."""
    row = db.get(ApplicationExecutionAuthorization, authorization_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Authorization not found.", 404)
    if not standing and statement != STATEMENT:
        raise AppError("CONSENT_REQUIRED", "The exact submission authorization is required.", 422)
    recorded = f"standing-consent:{standing}" if standing else STATEMENT
    preparation = _load_preparation(db, row.preparation_id, user)
    if preparation.version != row.version:
        row.status = "expired"
        raise AppError("AUTHORIZATION_STALE", "The preparation version changed. Authorize the new version.", 409)
    if row.expires_at <= _now():
        row.status = "expired"
        raise AppError("AUTHORIZATION_EXPIRED", "Submission authorization has expired.", 409)
    result = db.execute(
        update(ApplicationExecutionAuthorization)
        .where(
            ApplicationExecutionAuthorization.id == row.id,
            ApplicationExecutionAuthorization.status == "awaiting_candidate_authorization",
        )
        .values(status="authorized", statement=recorded, authorized_at=_now())
    )
    if result.rowcount != 1:
        raise AppError("AUTHORIZATION_INVALID", "This authorization can no longer be granted.", 409)
    db.expire(row)
    return db.get(ApplicationExecutionAuthorization, row.id)


def revoke_authorization(db, user: User, authorization_id):
    row = db.get(ApplicationExecutionAuthorization, authorization_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Authorization not found.", 404)
    result = db.execute(
        update(ApplicationExecutionAuthorization)
        .where(
            ApplicationExecutionAuthorization.id == row.id,
            ApplicationExecutionAuthorization.status.in_(("awaiting_candidate_authorization", "authorized", "consumed")),
        )
        .values(status="revoked", revoked_at=_now())
    )
    if result.rowcount != 1:
        raise AppError("AUTHORIZATION_INVALID", "This authorization is already closed.", 409)
    active = db.scalar(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.authorization_id == row.id,
        ApplicationExecutionRequest.status.in_(tuple(ACTIVE_REQUESTS)),
    ))
    if active is not None:
        _apply_cancellation(db, active, user.id, actor_type="candidate", reason="authorization_revoked")
    db.expire_all()
    return db.get(ApplicationExecutionAuthorization, authorization_id)


def invalidate_authorizations(db, preparation: ApplicationPreparation):
    rows = db.scalars(select(ApplicationExecutionAuthorization).where(
        ApplicationExecutionAuthorization.preparation_id == preparation.id,
        ApplicationExecutionAuthorization.version != preparation.version,
        ApplicationExecutionAuthorization.status.in_(("awaiting_candidate_authorization", "authorized")),
    )).all()
    for item in rows:
        item.status = "expired"
    db.flush()
    active = db.scalars(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.preparation_id == preparation.id,
        ApplicationExecutionRequest.version != preparation.version,
        ApplicationExecutionRequest.status.in_(tuple(ACTIVE_REQUESTS)),
    )).all()
    for request in active:
        if request.status == "queued":
            _transit(db, request, preparation.user_id, "cancelled", "version_changed")
        else:
            request.cancel_requested = True
            request.outcome_uncertain = request.outcome_uncertain


def request_execution(db, user: User, authorization_id, idempotency_key: str, *, mode: str | None = None):
    if not idempotency_key or len(idempotency_key) > 80:
        raise AppError("IDEMPOTENCY_KEY_INVALID", "Enter an idempotency key.", 422)
    existing_key = db.scalar(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.idempotency_key == idempotency_key
    ))
    if existing_key is not None:
        if existing_key.candidate_user_id != user.id:
            raise AppError("NOT_FOUND", "Execution not found.", 404)
        return existing_key
    authorization = db.get(ApplicationExecutionAuthorization, authorization_id)
    if authorization is None or authorization.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Authorization not found.", 404)
    active = db.scalar(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.preparation_id == authorization.preparation_id,
        ApplicationExecutionRequest.status.in_(tuple(ACTIVE_REQUESTS)),
    ))
    if active is not None:
        _event(db, active, user.id, active.status, "duplicate_prevented")
        raise AppError("DUPLICATE_EXECUTION", "An active execution already exists for this application.", 409)
    preparation = _load_preparation(db, authorization.preparation_id, user)
    _preflight(db, user, preparation, authorization, authorization.resume_id)
    destination = db.get(ApplicationDestination, authorization.destination_id)
    if mode is None:
        mode = "playwright" if destination_is_live_browser(destination) else "mock"
    if mode == "playwright":
        from backend.app.core.external_actions import assert_destination_submit_allowed

        assert_destination_submit_allowed()
        if not destination_is_live_browser(destination):
            raise AppError(
                "EXTERNAL_ACTION_DISABLED",
                "Live application submission is not available for this destination.",
                409,
            )
    # Shared ledger: STANDARD submit cannot race workforce mock/live submit for the same job.
    from backend.app.services import ai_workforce_ledger as ledger

    submit_claim = ledger.claim(
        db,
        candidate_user_id=user.id,
        action_kind="application_submit",
        resource_key=str(preparation.job_id),
        idempotency_key=idempotency_key,
        owner_system="STANDARD",
        owner_ref=f"execution:{authorization.id}",
        evidence={"preparation_id": str(preparation.id), "mode": mode},
    )
    created = ApplicationExecutionRequest(
        candidate_user_id=user.id,
        preparation_id=preparation.id,
        authorization_id=authorization.id,
        job_id=preparation.job_id,
        destination_id=authorization.destination_id,
        resume_id=authorization.resume_id,
        version=preparation.version,
        status="queued",
        idempotency_key=idempotency_key,
        mode=mode,
    )
    db.add(created)
    try:
        db.flush()
    except IntegrityError as exc:
        ledger.mark_needs_reconcile(
            db, submit_claim, fencing_token=submit_claim.fencing_token, reason="execution_request_integrity_conflict",
        )
        survivor = db.scalar(select(ApplicationExecutionRequest).where(
            ApplicationExecutionRequest.preparation_id == preparation.id,
            ApplicationExecutionRequest.status.in_(tuple(ACTIVE_REQUESTS)),
        ))
        if survivor is not None:
            _event(db, survivor, user.id, survivor.status, "duplicate_prevented")
            db.flush()
        raise AppError("DUPLICATE_EXECUTION", "An active execution already exists for this application.", 409) from exc
    consumed = db.execute(
        update(ApplicationExecutionAuthorization)
        .where(
            ApplicationExecutionAuthorization.id == authorization.id,
            ApplicationExecutionAuthorization.status == "authorized",
        )
        .values(status="consumed", consumed_at=_now())
    )
    if consumed.rowcount != 1:
        ledger.cancel(
            db, submit_claim, fencing_token=submit_claim.fencing_token, reason="authorization_revoked_before_queue",
        )
        raise AppError("AUTHORIZATION_INVALID", "Authorization was revoked before the request was queued.", 409)
    # Keep claim open until actual submission outcome; cancel on execution cancel; complete on submit.
    detail = dict(submit_claim.evidence_json or {})
    detail["execution_request_id"] = str(created.id)
    submit_claim.evidence_json = detail
    submit_claim.owner_ref = str(created.id)[:255]
    db.flush()
    _event(db, created, user.id, "queued", "execution_requested")
    return created


def cancel_execution(db, user: User, request_id):
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    return _apply_cancellation(db, row, user.id, actor_type="candidate")


def cancel_assigned(db, actor: User, request_id):
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    if actor.is_admin:
        actor_type = "super_admin"
    elif actor.id == row.candidate_user_id:
        actor_type = "candidate"
    else:
        assert_candidate_assignment(db, actor.id, row.candidate_user_id)
        actor_type = "internal_agent"
    return _apply_cancellation(db, row, actor.id, actor_type=actor_type)


def _apply_cancellation(db, row: ApplicationExecutionRequest, actor_id, *, actor_type="candidate", reason="cancelled"):
    from backend.app.services import ai_workforce_ledger as ledger

    pre_navigation = {"claimed", "browser_starting", "context_created", "preflight", "authorized", "awaiting_authorization"}
    in_progress = {"navigating", "executing", "resuming", "human_intervention_required", "running"}
    for _attempt in range(3):
        status = row.status
        if status in {"submitted", "submission_pending_confirmation", "cancelled", "expired", "blocked", "submission_failed", "worker_lost"}:
            return row
        if status == "outcome_uncertain":
            row.cancel_requested = True
            claim = ledger.find_active(
                db,
                candidate_user_id=row.candidate_user_id,
                action_kind="application_submit",
                resource_key=str(row.job_id),
            )
            if claim is not None and claim.status == "claimed":
                ledger.mark_needs_reconcile(
                    db, claim, fencing_token=claim.fencing_token, reason="outcome_uncertain_before_cancel",
                )
            return row
        if status == "queued" or status in pre_navigation:
            previous = status
            result = db.execute(
                update(ApplicationExecutionRequest)
                .where(ApplicationExecutionRequest.id == row.id, ApplicationExecutionRequest.status == previous)
                .values(status="cancelled", cancel_requested=True, lease_owner="", lease_expires_at=None)
            )
            if result.rowcount == 1:
                return _cancellation_recorded(db, row, actor_id, previous, "cancelled", reason, actor_type)
        elif status in in_progress:
            previous = status
            result = db.execute(
                update(ApplicationExecutionRequest)
                .where(
                    ApplicationExecutionRequest.id == row.id,
                    ApplicationExecutionRequest.status == previous,
                    ApplicationExecutionRequest.simulated_confirmation.is_(False),
                )
                .values(
                    status="outcome_uncertain", outcome_uncertain=True, cancel_requested=True,
                    lease_owner="", lease_expires_at=None,
                )
            )
            if result.rowcount == 1:
                stopped = _cancellation_recorded(
                    db, row, actor_id, previous, "outcome_uncertain",
                    "authorization_revoked" if reason == "authorization_revoked" else "cancellation_after_progress",
                    actor_type,
                )
                return stopped
        db.expire(row)
        row = db.get(ApplicationExecutionRequest, row.id)
    return row


def _cancellation_recorded(db, row, actor_id, previous, new_status, reason, actor_type):
    from backend.app.services import ai_workforce_ledger as ledger

    db.expire(row)
    fresh = db.get(ApplicationExecutionRequest, row.id)
    attempt = db.scalar(select(ApplicationExecutionAttempt).where(
        ApplicationExecutionAttempt.request_id == fresh.id
    ).order_by(ApplicationExecutionAttempt.attempt_number.desc()))
    _event(db, fresh, actor_id, new_status, reason, attempt.id if attempt else None, previous_status=previous, actor_type=actor_type)
    if attempt is not None:
        attempt.status = new_status
        attempt.finished_at = _now()
    for intervention in db.scalars(select(ApplicationExecutionIntervention).where(
        ApplicationExecutionIntervention.request_id == fresh.id,
        ApplicationExecutionIntervention.status == "open",
    )).all():
        intervention.status = "cancelled"
        intervention.resolved_at = _now()
        intervention.detail = {"stores_otp": False, "synthetic": True}
    claim = ledger.find_active(
        db,
        candidate_user_id=fresh.candidate_user_id,
        action_kind="application_submit",
        resource_key=str(fresh.job_id),
    )
    if claim is not None and claim.status == "claimed":
        if new_status == "outcome_uncertain":
            ledger.mark_needs_reconcile(db, claim, fencing_token=claim.fencing_token, reason=str(reason)[:300])
        else:
            ledger.cancel(db, claim, fencing_token=claim.fencing_token, reason=str(reason)[:300])
    from backend.app.services import playwright_runtime as runtime
    runtime.close_context(str(fresh.id))
    db.flush()
    return fresh


def _claim(db, row: ApplicationExecutionRequest, worker_name: str) -> ApplicationExecutionAttempt:
    result = db.execute(
        update(ApplicationExecutionRequest)
        .where(ApplicationExecutionRequest.id == row.id, ApplicationExecutionRequest.status == "queued")
        .values(status="claimed")
    )
    if result.rowcount != 1:
        raise AppError("ALREADY_CLAIMED", "This execution was already claimed.", 409)
    db.expire(row)
    fresh = db.get(ApplicationExecutionRequest, row.id)
    existing = len(db.scalars(select(ApplicationExecutionAttempt).where(
        ApplicationExecutionAttempt.request_id == fresh.id
    )).all())
    attempt = ApplicationExecutionAttempt(
        request_id=fresh.id,
        attempt_number=existing + 1,
        status="claimed",
        worker_name=worker_name,
        started_at=_now(),
    )
    db.add(attempt)
    db.flush()
    _event(db, fresh, None, "claimed", "mock_claimed", attempt.id)
    return attempt


def run_mock(db, user: User, request_id, scenario: str = "success"):
    from backend.app.services.execution_orchestrator import dispatch
    return dispatch(db, user, request_id, scenario)


def resolve_intervention(db, user: User, request_id, resolution: str):
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    if user.id != row.candidate_user_id:
        assert_candidate_assignment(db, user.id, row.candidate_user_id)
    if resolution != "human_confirmed":
        raise AppError("INTERVENTION_REJECTED", "The intervention is still unresolved.", 422)
    if "otp" in resolution.lower():
        raise AppError("INTERVENTION_REJECTED", "Verification codes are not stored.", 422)
    intervention = db.scalar(select(ApplicationExecutionIntervention).where(
        ApplicationExecutionIntervention.request_id == row.id,
        ApplicationExecutionIntervention.status == "open",
    ))
    if intervention is None or row.status != "human_intervention_required":
        raise AppError("INVALID_TRANSITION", "There is no open intervention.", 409)
    intervention.status = "resolved"
    intervention.assigned_user_id = user.id
    intervention.resolved_at = _now()
    intervention.detail = {"stores_otp": False, "synthetic": True}
    db.flush()
    from backend.app.services.execution_orchestrator import resume
    return resume(db, user, row)


def list_for_candidate(db, user: User):
    rows = db.scalars(select(ApplicationExecutionRequest).where(
        ApplicationExecutionRequest.candidate_user_id == user.id
    ).order_by(ApplicationExecutionRequest.created_at.desc())).all()
    return [public_request(db, row, include_answers=True) for row in rows]


def get_for_candidate(db, user: User, request_id):
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None or row.candidate_user_id != user.id:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    return public_request(db, row, include_answers=True)


def list_for_staff(db, staff: User):
    rows = db.scalars(select(ApplicationExecutionRequest).order_by(ApplicationExecutionRequest.created_at.desc())).all()
    visible = []
    for row in rows:
        try:
            assert_candidate_assignment(db, staff.id, row.candidate_user_id)
        except AppError:
            continue
        visible.append(_staff_view(db, row))
    return visible


def _staff_view(db, row: ApplicationExecutionRequest) -> dict:
    payload = public_request(db, row, include_answers=False)
    candidate = db.get(User, row.candidate_user_id)
    payload["candidate_email"] = candidate.email if candidate else ""
    payload["candidate_name"] = " ".join(p for p in (candidate.first_name, candidate.last_name) if p) if candidate else ""
    return payload


def get_for_staff(db, staff: User, request_id):
    row = db.get(ApplicationExecutionRequest, request_id)
    if row is None:
        raise AppError("NOT_FOUND", "Execution not found.", 404)
    assert_candidate_assignment(db, staff.id, row.candidate_user_id)
    return _staff_view(db, row)


def public_authorization(db, row: ApplicationExecutionAuthorization, user: User):
    if row.candidate_user_id != user.id and not user.is_admin:
        raise AppError("NOT_FOUND", "Authorization not found.", 404)
    job = db.get(Job, row.job_id)
    resume = db.get(Resume, row.resume_id)
    preparation = db.get(ApplicationPreparation, row.preparation_id)
    return {
        "id": str(row.id),
        "preparation_id": str(row.preparation_id),
        "version": row.version,
        "status": row.status,
        "action": row.action,
        "employer_name": job.company if job else "",
        "job_title": job.title if job else "",
        "job_location": job.city if job else "",
        "destination_url": job.job_url if job else "",
        "resume_name": resume.name if resume else "",
        "answers": preparation.answers if preparation and row.candidate_user_id == user.id else [],
        "shared": ["job", "approved resume", "confirmed answers"],
        "integration_method": db.get(ApplicationDestination, row.destination_id).integration_method if row.destination_id else "",
        "permission_status": db.get(ApplicationDestination, row.destination_id).permission_status if row.destination_id else "",
        "data_categories": (db.get(ApplicationDestination, row.destination_id).data_categories if row.destination_id else "").split(","),
        "mode": "mock",
        "human_assistance": False,
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "statement_required": STATEMENT,
        "applies_to_this_application_only": True,
    }


def public_request(db, row: ApplicationExecutionRequest, *, include_answers: bool):
    job = db.get(Job, row.job_id)
    preparation = db.get(ApplicationPreparation, row.preparation_id)
    events = db.scalars(select(ApplicationExecutionEvent).where(
        ApplicationExecutionEvent.request_id == row.id
    ).order_by(ApplicationExecutionEvent.created_at.asc())).all()
    return {
        "id": str(row.id),
        "preparation_id": str(row.preparation_id),
        "candidate_user_id": str(row.candidate_user_id),
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "version": row.version,
        "status": row.status,
        "mode": row.mode,
        "employer_name": job.company if job else "",
        "job_title": job.title if job else "",
        "submitted": row.status == "submitted",
        "outcome_uncertain": row.outcome_uncertain,
        "confirmation_ref": row.confirmation_ref,
        "simulated_confirmation": bool(row.simulated_confirmation),
        "cancel_requested": row.cancel_requested,
        "answers": preparation.answers if include_answers and preparation else [],
        "events": [
            {
            "from_status": item.from_status,
            "to_status": item.to_status,
            "reason": item.reason,
            "actor_type": item.actor_type,
        }
            for item in events
        ],
    }


def admin_list_requests(db, params):
    from backend.app.core.pagination import page_response, paginate

    stmt = select(ApplicationExecutionRequest).order_by(ApplicationExecutionRequest.updated_at.desc())
    rows, total = paginate(db, stmt, params)
    user_ids = {row.candidate_user_id for row in rows}
    destination_ids = {row.destination_id for row in rows}
    sentinel = uuid.uuid4()
    people = {
        user.id: user
        for user in db.scalars(select(User).where(User.id.in_(user_ids or [sentinel]))).all()
    }
    destinations = {
        item.id: item
        for item in db.scalars(select(ApplicationDestination).where(ApplicationDestination.id.in_(destination_ids or [sentinel]))).all()
    }
    items = []
    for row in rows:
        person = people.get(row.candidate_user_id)
        destination = destinations.get(row.destination_id)
        name = " ".join(part for part in (person.first_name, person.last_name) if part) if person else ""
        items.append({
            "id": row.id,
            "status": row.status,
            "destination": destination.host if destination else "",
            "candidate_user_id": row.candidate_user_id,
            "candidate_email": person.email if person else "",
            "candidate_name": name,
            "simulated_confirmation": bool(row.simulated_confirmation),
            "cancel_requested": bool(row.cancel_requested),
            "updated_at": row.updated_at,
        })
    return page_response(items, total, params)


def monitoring(db):
    rows = db.scalars(select(ApplicationExecutionRequest)).all()
    def count(status):
        return sum(1 for row in rows if row.status == status)
    attempts = db.scalars(select(ApplicationExecutionAttempt)).all()
    durations = [
        (item.finished_at - item.started_at).total_seconds()
        for item in attempts
        if item.started_at and item.finished_at
    ]
    prevented = db.scalar(select(ApplicationExecutionEvent).where(
        ApplicationExecutionEvent.reason == "duplicate_prevented"
    ))
    prevented_count = len(db.scalars(select(ApplicationExecutionEvent).where(
        ApplicationExecutionEvent.reason == "duplicate_prevented"
    )).all())
    del prevented
    return {
        "total": len(rows),
        "authorized_requests": count("authorized") + count("queued") + count("submitted"),
        "queued": count("queued"),
        "running": count("running") + count("claimed") + count("preflight") + count("browser_starting") + count("context_created") + count("navigating") + count("executing") + count("resuming"),
        "human_interventions": count("human_intervention_required"),
        "confirmed_submissions": count("submitted"),
        "simulated_confirmations": sum(1 for row in rows if row.simulated_confirmation),
        "failed": count("submission_failed") + count("blocked") + count("worker_lost"),
        "uncertain": count("outcome_uncertain") + sum(1 for row in rows if row.outcome_uncertain),
        "cancelled": count("cancelled"),
        "duplicates_prevented": prevented_count,
        "average_duration_seconds": round(sum(durations) / len(durations), 3) if durations else 0,
    }


def list_destinations(db):
    from backend.app.services.destination_integration_service import public_destination
    rows = db.scalars(select(ApplicationDestination).order_by(ApplicationDestination.host.asc())).all()
    return [public_destination(row) for row in rows]


def save_destination(db, host: str, capability: str, mock_only: bool = True, automation_allowed: bool | None = None):
    if capability not in {"supported_api", "authorized_browser", "human_assisted", "unsupported", "blocked"}:
        raise AppError("DESTINATION_REJECTED", "Capability is not recognized.", 422)
    host = host.lower().strip()
    # Real browser destinations may be automated once approved; mock and blocked never are.
    if automation_allowed is None:
        automation_allowed = bool(capability == "authorized_browser" and not mock_only)
    if mock_only or capability == "blocked":
        automation_allowed = False
    row = db.scalar(select(ApplicationDestination).where(ApplicationDestination.host == host))
    if row is None:
        row = ApplicationDestination(
            host=host, capability=capability, mock_only=mock_only, automation_allowed=automation_allowed,
        )
        db.add(row)
    else:
        row.capability = capability
        row.mock_only = mock_only
        row.automation_allowed = automation_allowed
    db.flush()
    return row
