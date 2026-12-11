"""Candidate Account Creation Agent — mock-first portal registration adapter."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiApproval, AiPortalRegistrationAttempt
from backend.app.models.base import utcnow
from backend.app.services.ai_workforce_provider import artifact_hash
from backend.app.services.ai_workforce_registry import assert_workforce_enabled

# Built-in mock portal capability registry (not a claim of live ATS support).
MOCK_PORTAL_CAPABILITIES: dict[str, dict[str, Any]] = {
    "mock.applyxai.test": {
        "capability_class": "new_account",
        "guest_supported": False,
        "registration_supported": True,
        "auth_methods": ["password"],
        "verification": ["email_otp_mock"],
        "integration": "mock_adapter",
        "mock_certified": True,
        "live_certified": False,
    },
    "mock-ats.applyxai.test": {
        "capability_class": "new_account",
        "guest_supported": False,
        "registration_supported": True,
        "auth_methods": ["password"],
        "verification": ["email_otp_mock", "captcha_handoff"],
        "integration": "mock_adapter",
        "mock_certified": True,
        "live_certified": False,
    },
    "mock-guest.applyxai.test": {
        "capability_class": "guest",
        "guest_supported": True,
        "registration_supported": False,
        "auth_methods": [],
        "verification": [],
        "integration": "mock_adapter",
        "mock_certified": True,
        "live_certified": False,
    },
    "mock-existing.applyxai.test": {
        "capability_class": "existing_account",
        "guest_supported": False,
        "registration_supported": False,
        "auth_methods": ["password"],
        "verification": [],
        "integration": "mock_adapter",
        "mock_certified": True,
        "live_certified": False,
    },
}

# Evidence-based external destination notes — not functional certifications.
EXTERNAL_PORTAL_MATRIX: dict[str, dict[str, Any]] = {
    "workday": {"account_requirement": "usually", "guest": "rare", "adapter": "partial_existing", "mock": False, "live": "DEFERRED"},
    "successfactors": {"account_requirement": "usually", "guest": "rare", "adapter": "none", "mock": False, "live": "DEFERRED"},
    "oracle": {"account_requirement": "usually", "guest": "rare", "adapter": "none", "mock": False, "live": "DEFERRED"},
    "taleo": {"account_requirement": "usually", "guest": "rare", "adapter": "none", "mock": False, "live": "DEFERRED"},
    "greenhouse": {"account_requirement": "sometimes", "guest": "common", "adapter": "partial_existing", "mock": False, "live": "DEFERRED"},
    "lever": {"account_requirement": "sometimes", "guest": "common", "adapter": "partial_existing", "mock": False, "live": "DEFERRED"},
    "smartrecruiters": {"account_requirement": "sometimes", "guest": "varies", "adapter": "none", "mock": False, "live": "DEFERRED"},
    "linkedin": {"account_requirement": "yes", "guest": "no", "adapter": "existing_destination", "mock": False, "live": "DEFERRED"},
    "naukri": {"account_requirement": "yes", "guest": "no", "adapter": "existing_destination", "mock": False, "live": "DEFERRED"},
    "indeed": {"account_requirement": "sometimes", "guest": "varies", "adapter": "partial_existing", "mock": False, "live": "DEFERRED"},
    "custom_career_page": {"account_requirement": "varies", "guest": "varies", "adapter": "case_by_case", "mock": False, "live": "DEFERRED"},
}


def resolve_portal(portal_key: str) -> dict[str, Any]:
    key = (portal_key or "").strip().lower()
    cap = MOCK_PORTAL_CAPABILITIES.get(key)
    if cap is None:
        external = EXTERNAL_PORTAL_MATRIX.get(key.split(".")[0] if key else "")
        return {
            "portal_key": key,
            "capability_class": "unsupported",
            "guest_supported": False,
            "registration_supported": False,
            "auth_methods": [],
            "verification": [],
            "integration": "none",
            "supported": False,
            "external_matrix": external,
            "mock_certified": False,
            "live_certified": False,
        }
    return {"portal_key": key, "supported": True, **cap}


def portal_capability_matrix() -> dict[str, Any]:
    return {
        "mock_portals": MOCK_PORTAL_CAPABILITIES,
        "external_destinations": EXTERNAL_PORTAL_MATRIX,
        "live_certification": "DEFERRED",
    }


def prepare_registration(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    portal_key: str,
    workflow_id: uuid.UUID | None,
    idempotency_key: str,
    profile_fields: dict | None = None,
) -> dict[str, Any]:
    assert_workforce_enabled()
    portal = resolve_portal(portal_key)
    if portal["capability_class"] == "guest":
        return {
            "account_state": "NOT_REQUIRED",
            "portal": portal,
            "approval_required": False,
            "mock": True,
        }
    if portal["capability_class"] == "unsupported":
        return {
            "account_state": "MANUAL_REQUIRED",
            "portal": portal,
            "approval_required": False,
            "mock": True,
        }
    if portal["capability_class"] == "existing_account":
        return {
            "account_state": "EXISTING_UNVERIFIED",
            "portal": portal,
            "approval_required": True,
            "field_preview": {"username": (profile_fields or {}).get("email", "")},
            "mock": True,
        }
    if not settings.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED:
        # Mock development may still prepare, but execute is blocked unless mock path uses separate check.
        pass

    fields = {
        "email": (profile_fields or {}).get("email") or "",
        "full_name": (profile_fields or {}).get("full_name") or "",
        "phone": (profile_fields or {}).get("phone") or "",
    }
    missing = [k for k, v in fields.items() if k in {"email", "full_name"} and not v]
    preview = {
        "destination": portal["portal_key"],
        "fields": fields,
        "missing_fields": missing,
        "terms_version": "mock-terms-v1",
        "purpose": "mock_account_registration",
    }
    return {
        "account_state": "APPROVAL_REQUIRED" if not missing else "APPROVAL_REQUIRED",
        "portal": portal,
        "approval_required": True,
        "field_preview": preview,
        "mock": True,
        "blocked_missing": missing,
    }


def request_signup_approval(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    workflow_id: uuid.UUID | None,
    preview: dict,
) -> AiApproval:
    payload = {"preview": preview, "action": "portal_signup"}
    row = AiApproval(
        candidate_user_id=candidate_user_id,
        workflow_id=workflow_id,
        action_type="signup",
        status="pending",
        artifact_hash=artifact_hash(payload),
        payload_json=payload,
    )
    db.add(row)
    db.flush()
    return row


def decide_approval(db: Session, *, approval_id: uuid.UUID, candidate_user_id: uuid.UUID, approve: bool) -> AiApproval:
    row = db.get(AiApproval, approval_id)
    if row is None or row.candidate_user_id != candidate_user_id:
        raise AppError("NOT_FOUND", "Approval not found.", 404)
    if row.status != "pending":
        raise AppError("INVALID_APPROVAL", "Approval is not pending.", 409)
    row.status = "approved" if approve else "rejected"
    row.decided_at = utcnow()
    db.flush()
    return row


def execute_mock_registration(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    workflow_id: uuid.UUID | None,
    portal_key: str,
    idempotency_key: str,
    approval_id: uuid.UUID | None,
) -> AiPortalRegistrationAttempt:
    assert_workforce_enabled()
    existing = db.scalar(
        select(AiPortalRegistrationAttempt).where(
            AiPortalRegistrationAttempt.candidate_user_id == candidate_user_id,
            AiPortalRegistrationAttempt.portal_key == portal_key,
            AiPortalRegistrationAttempt.idempotency_key == idempotency_key,
        )
    )
    if existing:
        return existing

    portal = resolve_portal(portal_key)
    if portal["capability_class"] == "guest":
        row = AiPortalRegistrationAttempt(
            candidate_user_id=candidate_user_id,
            workflow_id=workflow_id,
            portal_key=portal_key,
            idempotency_key=idempotency_key,
            account_state="NOT_REQUIRED",
            capability_class="guest",
            mock=True,
            evidence_json={"reason": "guest_application"},
        )
        db.add(row)
        db.flush()
        return row

    if portal["capability_class"] == "unsupported":
        row = AiPortalRegistrationAttempt(
            candidate_user_id=candidate_user_id,
            workflow_id=workflow_id,
            portal_key=portal_key,
            idempotency_key=idempotency_key,
            account_state="MANUAL_REQUIRED",
            capability_class="unsupported",
            mock=True,
            evidence_json={"reason": "unsupported_portal"},
        )
        db.add(row)
        db.flush()
        return row

    if approval_id is None:
        raise AppError("APPROVAL_REQUIRED", "Signup approval is required before registration.", 409)
    approval = db.get(AiApproval, approval_id)
    if approval is None or approval.candidate_user_id != candidate_user_id:
        raise AppError("APPROVAL_REQUIRED", "Valid signup approval not found.", 409)
    if approval.status != "approved":
        raise AppError("APPROVAL_REQUIRED", "Signup approval is not approved.", 409)
    if approval.consumed_at is not None:
        raise AppError("APPROVAL_CONSUMED", "This approval was already consumed.", 409)

    # Mock registration never makes external requests.
    row = AiPortalRegistrationAttempt(
        candidate_user_id=candidate_user_id,
        workflow_id=workflow_id,
        portal_key=portal_key,
        idempotency_key=idempotency_key,
        account_state="VERIFICATION_REQUIRED",
        capability_class=portal["capability_class"],
        mock=True,
        approval_id=approval_id,
        credential_ref=f"vault:mock:{candidate_user_id}:{portal_key}",
        evidence_json={"mock": True, "live": False, "otp_required": True},
    )
    approval.consumed_at = utcnow()
    db.add(row)
    db.flush()
    return row


def complete_mock_verification(
    db: Session,
    *,
    attempt_id: uuid.UUID,
    candidate_user_id: uuid.UUID,
    otp_present: bool = True,
) -> AiPortalRegistrationAttempt:
    row = db.get(AiPortalRegistrationAttempt, attempt_id)
    if row is None or row.candidate_user_id != candidate_user_id:
        raise AppError("NOT_FOUND", "Registration attempt not found.", 404)
    if not row.mock:
        raise AppError("LIVE_FORBIDDEN", "Live portal verification is not authorized.", 409)
    if row.account_state != "VERIFICATION_REQUIRED":
        raise AppError("INVALID_STATE", f"Attempt is {row.account_state}.", 409)
    if not otp_present:
        row.account_state = "FAILED"
        row.evidence_json = {**(row.evidence_json or {}), "verification": "failed_missing_otp"}
        db.flush()
        return row
    # OTP value itself is never stored — only that candidate completed handoff.
    row.account_state = "READY"
    row.readiness_at = utcnow()
    row.evidence_json = {
        **(row.evidence_json or {}),
        "verification": "mock_passed",
        "mock_ready": True,
        "live_ready": False,
    }
    db.flush()
    return row
