"""Live authorized-browser apply against a local Greenhouse-like fixture (not the mock destination)."""

from __future__ import annotations

import threading
import uuid
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import Application, ApplicationStatus, Job, JobBrief
from backend.app.models.application_execution import ApplicationDestination
from backend.app.models.base import utcnow
from backend.app.services import application_execution_service as execution
from backend.app.services import destination_integration_service as destinations
from backend.app.services import playwright_worker_service as workers
from backend.tests.test_application_execution import _ready
from backend.tests.test_destination_integration import _admin

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "greenhouse_apply.html"


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, fixture_dir=None, **kwargs):
        super().__init__(*args, directory=str(fixture_dir), **kwargs)

    def log_message(self, format, *args):  # noqa: A003
        return


@pytest.fixture
def fixture_server():
    handler = partial(_Handler, fixture_dir=FIXTURE.parent)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    yield f"http://{host}:{port}/greenhouse_apply.html"
    server.shutdown()
    thread.join(timeout=5)


def _sent_brief(db, user_id):
    """Candidate has sent (and agent verified) a brief so agent_readiness / standing consent pass."""
    brief = JobBrief(
        user_id=user_id,
        role_titles=["Platform Engineer"],
        must_have_skills=["Python"],
        sources=["catalogue"],
        status="verified",
        version=1,
        submitted_version=1,
        verified_version=1,
        submitted_at=utcnow(),
        verified_at=utcnow(),
        history=[],
    )
    db.add(brief)
    db.flush()
    return brief


def _approve_greenhouse(db, monkeypatch):
    monkeypatch.setattr(settings, "DESTINATION_INTEGRATIONS_ENABLED", True)
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", True)
    monkeypatch.setattr(settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", True)
    admin = _admin(db)
    row = db.scalar(select(ApplicationDestination).where(ApplicationDestination.host == "boards.greenhouse.io"))
    if row is None:
        row = destinations.register_destination(
            db, admin, "boards.greenhouse.io", "Greenhouse", "authorized_browser", "Greenhouse",
            "https://www.greenhouse.io/terms",
        )
    else:
        row.integration_method = "authorized_browser"
        row.capability = "authorized_browser"
        row.mock_only = False
        row.permission_status = "pending_review"
        row.terms_reference = ""
        row.enabled = False
        row.automation_allowed = False
        db.flush()
    destinations.record_evidence(db, admin, row.id, "Operator copy of Greenhouse apply terms")
    return destinations.approve_destination(db, admin, row.id)


def test_approve_greenhouse_enables_automation_when_flag_on(db, monkeypatch):
    approved = _approve_greenhouse(db, monkeypatch)
    assert approved.enabled is True
    assert approved.automation_allowed is True
    assert approved.mock_only is False
    assert "submit_application" in approved.operations
    destinations.assert_executable(approved, "prepare_application")
    destinations.assert_executable(approved, "submit_application")


def test_linkedin_can_be_registered_and_approved_when_integrations_enabled(db, monkeypatch):
    monkeypatch.setattr(settings, "DESTINATION_INTEGRATIONS_ENABLED", True)
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", True)
    admin = _admin(db)
    linkedin = destinations.register_destination(
        db, admin, "linkedin.com", "LinkedIn", "authorized_browser", "LinkedIn", "https://www.linkedin.com/legal",
    )
    assert linkedin.capability == "authorized_browser"
    assert linkedin.permission_status == "pending_review"
    destinations.record_evidence(db, admin, linkedin.id, "local-dev-evidence")
    approved = destinations.approve_destination(db, admin, linkedin.id)
    assert approved.enabled is True
    assert approved.automation_allowed is True
    assert approved.capability != "blocked"


def test_staff_run_queues_playwright_for_live_destination(db, monkeypatch, fixture_server):
    _approve_greenhouse(db, monkeypatch)
    user, agent, row, _resume_id = _ready(
        db, monkeypatch, email=f"live-{uuid.uuid4().hex[:8]}@example.com", host="boards.greenhouse.io",
    )
    _sent_brief(db, user.id)
    job = db.get(Job, row.job_id)
    job.job_url = "https://boards.greenhouse.io/acme/jobs/1"
    job.application_url = fixture_server
    db.flush()

    state = execution.agent_readiness(db, row)
    assert state["ready"] is True
    assert state.get("live") is True

    queued = execution.run_for_candidate(db, agent, row.id)
    assert queued.status == "queued"
    assert queued.mode == "playwright"
    assert queued.simulated_confirmation is False

    claimed = workers.claim_next(db, "pw-live-test")
    assert claimed is not None and claimed.id == queued.id
    done = workers.execute(db, "pw-live-test", claimed.id)
    assert done.status == "submitted"
    assert done.simulated_confirmation is False
    assert done.confirmation_ref
    app = db.scalar(select(Application).where(Application.user_id == user.id, Application.job_id == row.job_id))
    assert app is not None and app.status == ApplicationStatus.APPLIED


def test_mock_run_still_simulated(db, monkeypatch):
    monkeypatch.setattr(settings, "DESTINATION_INTEGRATIONS_ENABLED", True)
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", True)
    user, agent, row, _resume_id = _ready(db, monkeypatch, email=f"mocklive-{uuid.uuid4().hex[:8]}@example.com")
    _sent_brief(db, user.id)
    done = execution.run_for_candidate(db, agent, row.id)
    assert done.status == "submission_pending_confirmation"
    assert done.simulated_confirmation is True
