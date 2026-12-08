"""Super-admin destination permission workflow. Approval is never automatic."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.application_execution import (
    INTEGRATION_METHODS,
    PERMISSION_STATUSES,
    ApplicationDestination,
    ApplicationDestinationCredential,
    ApplicationDestinationReview,
)
from backend.app.models.base import utcnow
from backend.app.models.user import User
from backend.app.services.destination_adapters import BLOCKED_HOSTS, MOCK_HOST, adapter_for
from backend.app.services.platform_settings_service import encrypt_secret

_APPROVE_FROM = {"operator_recorded", "provider_verified"}


def _note(value: str) -> str:
    cleaned = (value or "").strip()
    lowered = cleaned.lower()
    if any(word in lowered for word in ("password", "otp", "secret", "token")):
        raise AppError("DESTINATION_REJECTED", "Notes cannot contain credential material.", 422)
    return cleaned[:255]


def _review(db: Session, destination: ApplicationDestination, actor: User | None, action: str, note: str) -> None:
    db.add(ApplicationDestinationReview(
        destination_id=destination.id,
        actor_user_id=actor.id if actor else None,
        action=action,
        permission_status=destination.permission_status,
        note=_note(note),
    ))
    db.flush()


def _host(host: str) -> str:
    return (host or "").lower().strip().rstrip(".")


def register_destination(
    db: Session, actor: User, host: str, display_name: str, method: str, provider_name: str, terms_reference: str,
) -> ApplicationDestination:
    host = _host(host)
    if method not in INTEGRATION_METHODS:
        raise AppError("DESTINATION_REJECTED", "Integration method is not recognized.", 422)
    row = db.scalar(select(ApplicationDestination).where(ApplicationDestination.host == host))
    if row is None:
        row = ApplicationDestination(host=host, employer_name=display_name[:255])
        db.add(row)
    row.display_name = display_name[:255]
    row.provider_name = provider_name[:255]
    row.terms_reference = _note(terms_reference)
    row.enabled = False
    row.automation_allowed = False
    if host in BLOCKED_HOSTS:
        row.capability = "blocked"
        row.integration_method = "authorized_browser"
        row.permission_status = "rejected"
        row.mock_only = True
        db.flush()
        _review(db, row, actor, "rejected", "LinkedIn and Naukri stay blocked")
        return row
    row.integration_method = method
    row.permission_status = "pending_review"
    row.capability = "authorized_browser" if method in {"local_mock", "authorized_browser"} else "supported_api"
    row.mock_only = method == "local_mock"
    db.flush()
    _review(db, row, actor, "registered", "Awaiting evidence")
    return row


def record_evidence(db: Session, actor: User, destination_id, reference: str) -> ApplicationDestination:
    row = _load(db, destination_id)
    if row.host in BLOCKED_HOSTS:
        raise AppError("DESTINATION_BLOCKED", "LinkedIn and Naukri stay blocked.", 409)
    if row.permission_status in {"approved", "rejected"}:
        raise AppError("INVALID_TRANSITION", "This destination is not awaiting evidence.", 409)
    row.terms_reference = _note(reference)
    row.permission_status = "operator_recorded"
    row.enabled = False
    db.flush()
    _review(db, row, actor, "evidence_recorded", "Operator recorded evidence. This is not provider verification.")
    return row


def mark_provider_verified(db: Session, actor: User, destination_id, reference: str) -> ApplicationDestination:
    row = _load(db, destination_id)
    if row.host in BLOCKED_HOSTS or row.permission_status != "operator_recorded":
        raise AppError("DESTINATION_BLOCKED", "Provider verification requires recorded evidence.", 409)
    if not _note(reference):
        raise AppError("DESTINATION_REJECTED", "Official evidence is required.", 422)
    row.terms_reference = _note(reference)
    row.permission_status = "provider_verified"
    row.enabled = False
    db.flush()
    _review(db, row, actor, "provider_verified", "Provider evidence recorded. Approval is still required.")
    return row


def approve_destination(db: Session, actor: User, destination_id) -> ApplicationDestination:
    row = _load(db, destination_id)
    if row.host in BLOCKED_HOSTS or row.capability == "blocked":
        raise AppError("DESTINATION_BLOCKED", "A blocked destination cannot be approved.", 409)
    if row.permission_status not in _APPROVE_FROM:
        raise AppError("INVALID_TRANSITION", "Approval requires reviewed evidence. Pending review cannot approve itself.", 409)
    if not row.terms_reference:
        raise AppError("DESTINATION_REJECTED", "Missing evidence.", 422)
    row.permission_status = "approved"
    row.last_validated_at = utcnow()
    row.review_due_at = utcnow() + timedelta(days=90)
    if row.integration_method == "local_mock" and row.host == MOCK_HOST:
        row.enabled = True
        row.automation_allowed = False
        row.mock_only = True
        row.operations = "validate_destination,prepare_application"
        row.data_categories = row.data_categories or "job_reference,resume_reference"
        note = "Approved for the local mock destination."
    elif (
        settings.DESTINATION_INTEGRATIONS_ENABLED
        and row.integration_method == "authorized_browser"
        and row.host not in BLOCKED_HOSTS
    ):
        row.enabled = True
        row.automation_allowed = True
        row.mock_only = False
        row.operations = (
            "validate_destination,validate_authorization,discover_capabilities,"
            "get_required_fields,validate_candidate_data,prepare_application,submit_application"
        )
        row.data_categories = row.data_categories or "job_reference,resume_reference,candidate_contact"
        note = "Approved for authorized browser submission."
    else:
        row.enabled = False
        row.automation_allowed = False
        note = "Approved for the recorded method. Live submission stays disabled."
    if not settings.DESTINATION_INTEGRATIONS_ENABLED and row.integration_method != "local_mock":
        row.enabled = False
        row.automation_allowed = False
        note = "Approved for the recorded method. Live submission stays disabled."
    db.flush()
    _review(db, row, actor, "approved", note)
    return row


def reject_destination(db: Session, actor: User, destination_id, note: str) -> ApplicationDestination:
    row = _load(db, destination_id)
    row.permission_status = "rejected"
    row.enabled = False
    db.flush()
    _review(db, row, actor, "rejected", note or "Rejected")
    return row


def suspend_destination(db: Session, actor: User, destination_id, note: str) -> ApplicationDestination:
    row = _load(db, destination_id)
    row.permission_status = "suspended"
    row.enabled = False
    db.flush()
    _review(db, row, actor, "suspended", note or "Suspended")
    return row


def expire_destination(db: Session, actor: User, destination_id) -> ApplicationDestination:
    row = _load(db, destination_id)
    row.permission_status = "expired"
    row.enabled = False
    db.flush()
    _review(db, row, actor, "expired", "Permission expired")
    return row


def reinstate_destination(db: Session, actor: User, destination_id) -> ApplicationDestination:
    row = _load(db, destination_id)
    if row.host in BLOCKED_HOSTS:
        raise AppError("DESTINATION_BLOCKED", "LinkedIn and Naukri stay blocked.", 409)
    if row.permission_status not in {"suspended", "expired", "rejected"}:
        raise AppError("INVALID_TRANSITION", "Only a closed destination can be returned for review.", 409)
    row.permission_status = "pending_review"
    row.enabled = False
    db.flush()
    _review(db, row, actor, "reinstated", "Returned to review. This is not approval.")
    return row


def disable_operations(db: Session, actor: User, destination_id) -> ApplicationDestination:
    row = _load(db, destination_id)
    row.operations = ""
    row.enabled = False
    db.flush()
    _review(db, row, actor, "capability_disabled", "Operations cleared")
    return row


def store_credential(db: Session, actor: User, destination_id, candidate_id, scope: str, secret: str) -> dict:
    if actor.id != candidate_id and not actor.is_admin:
        raise AppError("FORBIDDEN", "Credentials belong to the candidate.", 403)
    if "otp" in scope.lower() or "otp" in (secret or "").lower():
        raise AppError("DESTINATION_REJECTED", "Verification codes are not stored.", 422)
    row = _load(db, destination_id)
    existing = db.scalar(select(ApplicationDestinationCredential).where(
        ApplicationDestinationCredential.destination_id == row.id,
        ApplicationDestinationCredential.candidate_user_id == candidate_id,
        ApplicationDestinationCredential.scope == scope[:64],
    ))
    if existing is None:
        existing = ApplicationDestinationCredential(
            destination_id=row.id, candidate_user_id=candidate_id, scope=scope[:64],
        )
        db.add(existing)
    existing.ciphertext = encrypt_secret(secret)
    existing.expires_at = utcnow() + timedelta(days=30)
    row.credential_configured = True
    db.flush()
    return {"configured": True, "scope": existing.scope, "expires_at": existing.expires_at.isoformat()}


def credential_status(db: Session, destination_id, candidate_id) -> dict:
    row = db.scalar(select(ApplicationDestinationCredential).where(
        ApplicationDestinationCredential.destination_id == destination_id,
        ApplicationDestinationCredential.candidate_user_id == candidate_id,
    ))
    if row is None:
        return {"configured": False}
    return {"configured": True, "scope": row.scope, "expires_at": row.expires_at.isoformat() if row.expires_at else None}


def public_destination(row: ApplicationDestination) -> dict:
    verified = row.permission_status == "provider_verified"
    return {
        "id": str(row.id),
        "host": row.host,
        "display_name": row.display_name or row.employer_name,
        "provider_name": row.provider_name,
        "capability": row.capability,
        "integration_method": row.integration_method,
        "permission_status": row.permission_status,
        "provider_permission_verified": verified,
        "operator_recorded": row.permission_status == "operator_recorded",
        "terms_reference_present": bool(row.terms_reference),
        "operations": [item for item in (row.operations or "").split(",") if item],
        "data_categories": [item for item in (row.data_categories or "").split(",") if item],
        "credential_required": row.credential_required,
        "credential_configured": row.credential_configured,
        "oauth_required": row.oauth_required,
        "human_intervention": row.human_intervention,
        "retention_days": row.retention_days,
        "rate_limit_per_minute": row.rate_limit_per_minute,
        "enabled": row.enabled,
        "mock_only": row.mock_only,
        "automation_allowed": bool(row.automation_allowed),
        "review_due_at": row.review_due_at.isoformat() if row.review_due_at else None,
        "last_validated_at": row.last_validated_at.isoformat() if row.last_validated_at else None,
        "suspension": row.permission_status == "suspended",
    }


def assert_executable(destination: ApplicationDestination, operation: str = "prepare_application") -> None:
    if destination is None or destination.host in BLOCKED_HOSTS or destination.capability in {"blocked", "unsupported"}:
        raise AppError("DESTINATION_BLOCKED", "This destination is not an approved execution path.", 409)
    if destination.permission_status != "approved" or not destination.enabled:
        raise AppError("DESTINATION_BLOCKED", "Destination permission is not approved.", 409)
    if destination.review_due_at is not None and destination.review_due_at <= utcnow():
        raise AppError("DESTINATION_BLOCKED", "Destination permission has expired.", 409)
    if destination.permission_status not in PERMISSION_STATUSES:
        raise AppError("DESTINATION_BLOCKED", "Destination permission is not recognized.", 409)
    adapter_for(destination).run(operation, destination)


def _load(db: Session, destination_id) -> ApplicationDestination:
    row = db.get(ApplicationDestination, destination_id)
    if row is None:
        raise AppError("NOT_FOUND", "Destination not found.", 404)
    return row
