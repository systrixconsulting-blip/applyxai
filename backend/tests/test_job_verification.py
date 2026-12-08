"""Strict job check: genuine (green), doubt (yellow, agent decides), scam (red, blocked)."""

import uuid

import pytest
from sqlalchemy import select

from backend.app.core.errors import AppError
from backend.app.models import Job, JobVerification
from backend.app.services import job_verification_service as jv
from backend.app.services import application_preparation_service as prep
from backend.tests.conftest import csrf_headers
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)

FULL_JD = (
    "We are hiring a Backend Engineer to build and run our payments APIs. You will design services in Python, "
    "review code, write tests and work with product. Strong SQL and API design skills are needed. Hybrid role in "
    "Bengaluru with a friendly team and a clear growth path across the engineering ladder."
)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(jv, "_resolves", lambda host: True)


def _job(db, *, title="Backend Engineer", company="Acme Payments", platform="linkedin", description=FULL_JD, **extra):
    job = Job(
        platform=platform, external_id=uuid.uuid4().hex[:12], title=title, company=company, city="Bengaluru",
        job_url=f"https://example.test/{uuid.uuid4().hex[:6]}", listing_status="active", description=description, **extra,
    )
    db.add(job)
    db.flush()
    return job


def _send(client, method, path, body=None):
    return client.request(method, path, json=body, headers=csrf_headers(client))


def test_a_full_posting_on_a_vetted_board_is_genuine(db):
    result = jv.assess(db, _job(db))
    assert result["verdict"] == "genuine" and result["flags"] == [] and result["score"] >= 70


def test_a_thin_listing_is_doubt_not_scam(db):
    result = jv.assess(db, _job(db, description=""))
    assert result["verdict"] == "doubt" and result["flags"] == []


def test_the_board_itself_is_not_the_employer_site(db):
    job = _job(db, application_url="https://in.linkedin.com/jobs/view/1")
    assert jv.employer_host(job) == ""
    job.employer_website = "https://careers.acme.com"
    assert jv.employer_host(job) == "careers.acme.com"
    assert "careers_subdomain" in jv.assess(db, job)["signals"]


@pytest.mark.parametrize("text", [
    "Registration fee Rs 500 — guaranteed placement",
    "Pay a refundable security deposit to confirm your seat",
    "Earn Rs 5000 per day typing at home, no interview",
    "Share your Aadhaar and bank details to join today",
    "Send a gift card to unlock the offer letter",
])
def test_payment_and_other_hard_scam_signs_are_scam(db, text):
    job = _job(db, description=FULL_JD + " " + text)
    assert jv.assess(db, job)["verdict"] == "scam"


def test_two_warning_signs_together_are_scam(db):
    job = _job(db, description=FULL_JD + " Apply at hr@gmail.com or WhatsApp +91 98765 43210", employer_website="https://acme.com")
    job.published_contacts = [{"email": "hr@gmail.com"}]
    result = jv.assess(db, job)
    assert result["verdict"] == "scam" and "several_warning_signs" in result["flags"]


def test_one_weak_sign_alone_stays_doubt(db):
    job = _job(db, company="")
    assert jv.assess(db, job)["verdict"] == "doubt"


def test_admin_verified_company_lifts_a_thin_listing_and_rejected_company_is_scam(db):
    from backend.app.models import CompanyTrust
    from datetime import datetime, timezone
    from backend.app.core.security import hash_password
    from backend.app.models import User

    admin = User(email="adm@example.com", password_hash=hash_password("x"), is_verified=True)
    db.add(admin)
    db.flush()
    job = _job(db, description="", company="Globex")
    job.company_key = "globex"
    trust = CompanyTrust(company_key="globex", company_name="Globex", verdict="verified", reviewed_by_user_id=admin.id,
                         checked_at=datetime.now(timezone.utc))
    db.add(trust)
    db.flush()
    assert jv.assess(db, job)["verdict"] == "genuine"
    trust.verdict = "rejected"
    db.flush()
    assert jv.assess(db, job)["verdict"] == "scam"


def test_verification_is_stored_and_rechecked_when_the_posting_changes(db):
    job = _job(db, description="")
    first = jv.verify_job(db, job)
    assert first.verdict == "doubt"
    assert jv.verify_job(db, job).id == first.id
    job.description = FULL_JD
    again = jv.verify_job(db, job)
    assert again.id == first.id and again.verdict == "genuine"


def test_the_agents_call_decides_a_doubt_and_never_overrides_a_scam(db, agent):  # noqa: F811
    doubt = _job(db, description="")
    scam = _job(db, description=FULL_JD + " Registration fee Rs 500")
    with pytest.raises(AppError) as blocked:
        jv.gate(db, doubt)
    assert blocked.value.code == "JOB_NEEDS_AGENT_APPROVAL"
    agent_id = uuid.uuid4()
    with pytest.raises(AppError) as cannot:
        jv.decide(db, agent_id, scam.id, "approved")
    assert cannot.value.code == "JOB_BLOCKED_SCAM"
    with pytest.raises(AppError) as still:
        jv.gate(db, scam)
    assert still.value.code == "JOB_BLOCKED_SCAM"


def test_a_scam_never_gets_a_resume_draft(db, alice):  # noqa: F811
    scam = _job(db, description=FULL_JD + " Pay registration fee Rs 999")
    with pytest.raises(AppError) as exc:
        prep.create_draft(db, alice.user, scam.id, "k-scam")
    assert exc.value.code == "JOB_BLOCKED_SCAM"
    ok_job = _job(db, description="")  # doubt is the agent's call, not a block on the candidate's own draft
    assert prep.create_draft(db, alice.user, ok_job.id, "k-doubt").job_id == ok_job.id


def test_jobs_tab_shows_the_verdict_column_and_the_popup_detail(alice, agent, db):  # noqa: F811
    genuine = _job(db, title="Backend Engineer")
    doubt = _job(db, title="Sales Associate", description="", company="Globex")
    scam = _job(db, title="Typing Job", description="Registration fee Rs 500 guaranteed placement", company="QuickPay")
    db.commit()
    base = f"/api/staff/candidates/{alice.user.id}/jobs"
    items = {j["title"]: j for j in agent.get(base + "?scope=all").json()["data"]["items"]}  # unscored jobs are not "relevant" yet
    assert items["Backend Engineer"]["verification"]["status"] == "genuine"
    assert items["Backend Engineer"]["verification"]["tone"] == "green"
    assert items["Sales Associate"]["verification"]["tone"] == "amber"
    assert items["Typing Job"]["verification"]["tone"] == "red" and items["Typing Job"]["verification"]["blocked"] is True

    detail = agent.get(f"{base}/{genuine.id}").json()["data"]
    assert detail["description"].startswith("We are hiring") and detail["verification"]["can_apply"] is True
    assert {s["code"] for s in detail["verification"]["signals"]} >= {"named_company", "vetted_job_board"}
    assert detail["auto_apply_min_score"] == 70

    rejected = _send(agent, "POST", f"{base}/{doubt.id}/reject", {"note": "cannot confirm the employer"})
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["data"]["job"]["verification"]["status"] == "rejected"
    assert _send(agent, "POST", f"{base}/{scam.id}/approve", {}).json()["error"]["code"] == "JOB_BLOCKED_SCAM"
    assert db.scalar(select(JobVerification).where(JobVerification.job_id == scam.id)).decision == ""
