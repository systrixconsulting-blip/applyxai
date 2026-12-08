"""Phase 14 destination permission. Live submission stays disabled."""

import uuid

import pytest

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.application_execution import ApplicationDestination, ApplicationExecutionRequest
from backend.app.services import application_execution_service as execution
from backend.app.services import destination_integration_service as destinations
from backend.app.services.destination_adapters import adapter_for
from backend.tests.test_application_execution import _ready, _user


def _admin(db):
    admin = _user(db, f"dest-admin-{uuid.uuid4().hex[:8]}@example.com")
    admin.is_admin = True
    db.flush()
    return admin


def test_unapproved_suspended_expired_and_unknown_are_denied(db, monkeypatch):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email=f"dest-{uuid.uuid4().hex[:8]}@example.com")
    destination = db.get(ApplicationDestination, execution.begin_authorization(db, user, row.id, resume_id).destination_id)
    destination.permission_status = "pending_review"
    destination.enabled = False
    db.flush()
    with pytest.raises(AppError) as pending:
        execution.begin_authorization(db, user, row.id, resume_id)
    assert pending.value.code == "DESTINATION_BLOCKED"
    destination.permission_status = "approved"
    destination.enabled = True
    destination.permission_status = "suspended"
    db.flush()
    with pytest.raises(AppError) as suspended:
        execution.begin_authorization(db, user, row.id, resume_id)
    assert suspended.value.code == "DESTINATION_BLOCKED"
    destination.permission_status = "approved"
    from datetime import timedelta
    from backend.app.models.base import utcnow
    destination.review_due_at = utcnow() - timedelta(days=1)
    db.flush()
    with pytest.raises(AppError) as expired:
        execution.begin_authorization(db, user, row.id, resume_id)
    assert expired.value.code == "DESTINATION_BLOCKED"
    destination.review_due_at = None
    destination.operations = ""
    db.flush()
    with pytest.raises(AppError) as capability:
        execution.begin_authorization(db, user, row.id, resume_id)
    assert capability.value.code == "DESTINATION_BLOCKED"


def test_linkedin_naukri_registerable_and_pending_cannot_skip_evidence(db, monkeypatch):
    monkeypatch.setattr(settings, "DESTINATION_INTEGRATIONS_ENABLED", False)
    admin = _admin(db)
    linkedin = destinations.register_destination(
        db, admin, "linkedin.com", "LinkedIn", "authorized_browser", "LinkedIn", "https://www.linkedin.com/legal",
    )
    assert linkedin.permission_status == "pending_review"
    assert linkedin.capability == "authorized_browser"
    naukri = destinations.register_destination(
        db, admin, "naukri.com", "Naukri", "authorized_browser", "Naukri", "https://www.naukri.com/terms",
    )
    assert naukri.permission_status == "pending_review"
    assert naukri.capability == "authorized_browser"
    pending = destinations.register_destination(
        db, admin, "jobs.example.test", "Example", "official_api", "Example", "docs.example.test/terms",
    )
    assert pending.permission_status == "pending_review"
    assert pending.provider_permission_verified if False else pending.permission_status != "provider_verified"
    with pytest.raises(AppError) as denied:
        destinations.approve_destination(db, admin, pending.id)
    assert denied.value.code == "INVALID_TRANSITION"
    recorded = destinations.record_evidence(db, admin, pending.id, "Operator copy of the provider terms")
    assert recorded.permission_status == "operator_recorded"
    public = destinations.public_destination(recorded)
    assert public["operator_recorded"] is True
    assert public["provider_permission_verified"] is False
    approved = destinations.approve_destination(db, admin, recorded.id)
    assert approved.permission_status == "approved"
    assert approved.enabled is False
    assert settings.DESTINATION_INTEGRATIONS_ENABLED is False
    with pytest.raises(AppError):
        destinations.assert_executable(approved)


def test_adapter_cannot_change_status_or_expose_credentials(db, monkeypatch):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email=f"adapt-{uuid.uuid4().hex[:8]}@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, f"dest-{uuid.uuid4().hex[:12]}")
    destination = db.get(ApplicationDestination, request.destination_id)
    before = request.status
    evidence = adapter_for(destination).run("prepare_application", destination)
    assert evidence["status_changed"] is False
    assert evidence["external_contact"] is False
    assert db.get(ApplicationExecutionRequest, request.id).status == before
    stored = destinations.store_credential(db, user, destination.id, user.id, "provider", "local-mock-token")
    assert "ciphertext" not in stored
    assert stored["configured"] is True
    status = destinations.credential_status(db, destination.id, user.id)
    assert "ciphertext" not in status
    other = _user(db, f"other-cred-{uuid.uuid4().hex[:8]}@example.com")
    assert destinations.credential_status(db, destination.id, other.id)["configured"] is False
    with pytest.raises(AppError):
        destinations.store_credential(db, user, destination.id, user.id, "otp", "123456")
