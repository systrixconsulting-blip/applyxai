"""Server career workflow + captcha admin settings."""

from __future__ import annotations

from backend.app.models.career_automation import CareerWorkflow, CareerWorkflowStep
from backend.app.models.user import User
from backend.app.schemas.platform_settings import CaptchaSettingsIn
from backend.app.services import career_automation_service, platform_settings_service as ps
from backend.tests.test_automation_api import verify_brief_for


def test_captcha_admin_round_trip(db):
    view = ps.get_captcha_admin(db)
    assert view["api_key_configured"] is False
    saved = ps.update_captcha(
        db,
        CaptchaSettingsIn(enabled=True, provider="capsolver", api_key="test-secret-key"),
    )
    db.commit()
    assert saved["enabled"] is True
    assert saved["provider"] == "capsolver"
    assert saved["api_key_configured"] is True
    assert "api_key" not in saved
    key = ps.get_effective_captcha_api_key(db)
    assert key == "test-secret-key"


def test_start_from_brief_verify_creates_workflow(db, make_user, app):
    from fastapi.testclient import TestClient

    make_user("career@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="career@example.com").one()
    brief = verify_brief_for(db, "career@example.com")
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    db.commit()
    assert wf.id is not None
    steps = career_automation_service.list_steps(db, wf.id)
    assert any(s.kind == "search" for s in steps)
    again = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    assert again.id == wf.id


def test_tick_advances_match_step(db, make_user, app):
    from fastapi.testclient import TestClient

    make_user("tick@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="tick@example.com").one()
    brief = verify_brief_for(db, "tick@example.com")
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    db.commit()
    steps = career_automation_service.list_steps(db, wf.id)
    steps[0].status = "done"
    career_automation_service._add_step(db, wf, kind="match", seq=1, detail={"staff_id": str(user.id)})
    db.commit()
    result = career_automation_service.tick(db, limit=10)
    db.commit()
    assert result["processed"] >= 1
    refreshed = career_automation_service.list_steps(db, wf.id)
    match = next(s for s in refreshed if s.kind == "match")
    assert match.status == "done"


def test_enqueue_apply_signup_when_vault_missing(db, make_user, app):
    from fastapi.testclient import TestClient
    from backend.app.models.job import Job

    make_user("signup-step@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="signup-step@example.com").one()
    brief = verify_brief_for(db, "signup-step@example.com")
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    job = Job(
        title="Backend Engineer",
        company="Acme",
        platform="naukri",
        external_id="naukri-fill-1",
        job_url="https://www.naukri.com/job-listings-test",
        location="Bengaluru",
    )
    db.add(job)
    db.flush()
    step = career_automation_service.enqueue_apply_for_job(db, wf, job_id=job.id, staff_id=user.id)
    db.commit()
    assert step is not None
    assert step.kind == "signup"
    assert (step.detail or {}).get("site_key") == "naukri"


def test_enqueue_offsite_guest_form_skips_signup(db, make_user, app, monkeypatch):
    """Naukri-discovered job that applies on Greenhouse guest form → apply_browser, no signup."""
    from fastapi.testclient import TestClient
    from backend.app.models.job import Job
    from backend.app.services import job_brief_service

    make_user("offsite-step@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="offsite-step@example.com").one()
    brief = verify_brief_for(db, "offsite-step@example.com")
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    monkeypatch.setattr(job_brief_service, "_portal_requires_account", lambda *_a, **_k: False)
    job = Job(
        title="Frontend Engineer",
        company="Acme Labs",
        platform="naukri",
        external_id="naukri-gh-1",
        job_url="https://www.naukri.com/job-listings-redirect",
        application_url="https://boards.greenhouse.io/acme/jobs/123",
        location="Remote",
    )
    db.add(job)
    db.flush()
    step = career_automation_service.enqueue_apply_for_job(db, wf, job_id=job.id, staff_id=user.id)
    db.commit()
    assert step is not None
    assert step.kind == "apply_browser"
    assert (step.detail or {}).get("site_key") == "naukri"


def test_enqueue_no_board_login_applies_directly(db, make_user, app, monkeypatch):
    """Company career / no-registration source → apply_browser without signup."""
    from fastapi.testclient import TestClient
    from backend.app.models.job import Job
    from backend.app.services import job_brief_service

    make_user("noreg-step@example.com", client=TestClient(app))
    user = db.query(User).filter_by(email="noreg-step@example.com").one()
    brief = verify_brief_for(db, "noreg-step@example.com")
    wf = career_automation_service.start_from_brief_verify(db, brief=brief, staff=user)
    monkeypatch.setattr(job_brief_service, "_board_login_required", lambda *_a, **_k: False)
    job = Job(
        title="Platform Engineer",
        company="Acme Careers",
        platform="co-acme",
        external_id="co-acme-1",
        job_url="https://careers.acme.com/jobs/42",
        application_url="https://careers.acme.com/jobs/42/apply",
        location="Pune",
    )
    db.add(job)
    db.flush()
    step = career_automation_service.enqueue_apply_for_job(db, wf, job_id=job.id, staff_id=user.id)
    db.commit()
    assert step is not None
    assert step.kind == "apply_browser"
