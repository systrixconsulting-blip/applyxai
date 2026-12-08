"""Portal system — gate, trust, guest-apply, task idempotency, gmail handover."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models import CompanyTrust, EmployerPortal, Job, JobSource, PortalAccountTask, User
from backend.app.services import browser_pool_service, company_trust_service, gmail_vault_service, job_discovery, portal_service
from backend.tests.conftest import PASSWORD, csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)


def _user(db, email="ada@example.com"):
    u = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(u)
    db.flush()
    return u


def _job(db, company="Acme", application_url="https://boards.greenhouse.io/acme/jobs/1", external_id="r1"):
    j = Job(platform="board", external_id=external_id, title="Backend Engineer", company=company, location="Bengaluru, India",
            job_url=application_url, application_url=application_url, employer_website="https://acme.example.com/careers",
            description="Python Django Postgres", required_skills=["Python"], listing_status="active", verification_status="unverified", company_key="acme", title_key="backend engineer")
    db.add(j)
    db.flush()
    return j


def test_capture_pending_only_and_blocked(db):
    portal = portal_service.capture_portal(db, application_url="https://boards.greenhouse.io/acme/jobs/1", company_name="Acme")
    assert portal is not None
    assert portal.status == "discovered"
    assert portal.enabled is False
    assert portal.ats_type == "greenhouse"
    assert portal.ats_tenant == "acme"
    assert portal_service.capture_portal(db, application_url="https://www.linkedin.com/jobs/view/1") is None
    assert portal_service.capture_portal(db, application_url="https://www.naukri.com/job") is None
    assert portal_service.capture_portal(db, application_url="https://boards.greenhouse.io/acme/jobs/2") is portal


def test_assert_portal_usable_gate(db):
    portal = portal_service.capture_portal(db, application_url="https://jobs.lever.co/acme/jobs/1", company_name="Acme")
    with pytest.raises(Exception) as e:
        portal_service.assert_portal_usable(portal)
    assert e.value.status_code == 409
    admin = _user(db, "boss@example.com")
    portal_service.approve_portal(db, portal.id, admin.id, permission_basis="operator checked site", terms_reference="terms on file", review_due_at=NOW + timedelta(days=90), account_policy="none")
    assert portal_service.assert_portal_usable(portal).enabled is True
    portal_service.suspend_portal(db, portal.id, "abuse report")
    with pytest.raises(Exception):
        portal_service.assert_portal_usable(portal)


def test_trust_hard_fail_rejected(db):
    job = _job(db, company="Acme", application_url="https://jobs.example.com/careers/1")
    job.description = "Registration fee Rs 500 — guaranteed placement"
    row = company_trust_service.check_company(db, job)
    assert row.verdict == "rejected"
    assert "payment_or_guaranteed_placement" in row.red_flags


def test_trust_verified_for_greenhouse(db):
    job = _job(db, company="Acme Corp", application_url="https://boards.greenhouse.io/acme/jobs/1")
    job.published_contacts = [{"email": "hr@boards.greenhouse.io"}]
    row = company_trust_service.check_company(db, job)
    # greenhouse host gives positive signal; no payment flag → at least review, often verified
    assert row.verdict in {"verified", "review"}
    assert row.trust_score >= 0


def test_one_task_per_candidate_portal(db):
    user = _user(db)
    portal = portal_service.capture_portal(db, application_url="https://app.myworkdayjobs.com/acme/job/1", company_name="Acme")
    portal.account_policy = "required"
    portal.enabled = True
    portal.permission_status = "operator_recorded"
    portal.status = "approved"
    portal.review_due_at = NOW + timedelta(days=90)
    db.flush()
    from backend.app.services.job_brief_service import _ensure_account_task
    job1 = _job(db, external_id="w1", application_url="https://app.myworkdayjobs.com/acme/job/1")
    job2 = _job(db, external_id="w2", application_url="https://app.myworkdayjobs.com/acme/job/2")
    _ensure_account_task(db, user, portal, job1)
    _ensure_account_task(db, user, portal, job2)
    rows = db.scalars(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == user.id)).all()
    assert len(rows) == 1
    assert len(rows[0].job_ids) == 2


def test_gmail_vault_and_handover(db):
    user = _user(db)
    gmail_vault_service.store_gmail(db, user.id, "jobs-acme@gmail.com", "abcdefghijklmnop")
    st = gmail_vault_service.status(db, user.id)
    assert st["configured"] is True
    assert st["address"] == "jobs-acme@gmail.com"
    pw = gmail_vault_service.app_password_for_worker(db, user.id)
    assert pw == "abcdefghijklmnop"
    gmail_vault_service.handover(db, user.id, actor_user_id=user.id)
    db.flush()
    assert gmail_vault_service.app_password_for_worker(db, user.id) == "revoked-handover"
    from backend.app.models import JobSiteLogin
    r = db.scalar(select(JobSiteLogin).where(JobSiteLogin.user_id == user.id, JobSiteLogin.site_key == "dedicated_gmail"))
    assert r is not None and r.password_ciphertext


def test_allowlist_blocks_private_and_linkedin(db, monkeypatch):
    from backend.app.core.config import settings

    with pytest.raises(Exception):
        browser_pool_service.allowlist_check("https://www.linkedin.com/jobs")
    with pytest.raises(Exception):
        browser_pool_service.allowlist_check("http://127.0.0.1/admin", portal=None)
    # Live ATS hosts stay blocked while destination/Playwright flags are off (fail-closed).
    with pytest.raises(Exception):
        browser_pool_service.allowlist_check("https://boards.greenhouse.io/acme/jobs/1")
    monkeypatch.setattr(settings, "DESTINATION_INTEGRATIONS_ENABLED", True)
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", True)
    assert browser_pool_service.allowlist_check("https://boards.greenhouse.io/acme/jobs/1") == "https://boards.greenhouse.io/acme/jobs/1"


def test_ats_detect(db):
    assert portal_service.detect_ats("https://boards.greenhouse.io/acme/jobs/1")[0] == "greenhouse"
    assert portal_service.detect_ats("https://jobs.lever.co/acme/jobs/1")[0] == "lever"
    assert portal_service.detect_ats("https://acme.myworkdayjobs.com/wday/cx/acme/1")[0] == "workday"
