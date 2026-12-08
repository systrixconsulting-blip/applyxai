from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.app.core.errors import AppError
from backend.app.models import CompanyAiReview
from backend.app.services import company_ai_service as ai
from backend.app.services import job_verification_service as jv
from backend.tests.test_job_verification import FULL_JD, _job, no_network  # noqa: F401  (autouse fixture)

GOOD = {
    "recognised": True, "company_type": "it_services", "official_domains": ["infosys.com"], "legitimacy": 95, "confidence": 95,
    "verdict": "genuine", "reasons": ["Large listed IT services firm"], "red_flags": [], "summary": "Infosys is an established IT services company.",
}
UNKNOWN = {
    "recognised": False, "company_type": "unknown", "official_domains": [], "legitimacy": 30, "confidence": 30,
    "verdict": "doubt", "reasons": [], "red_flags": ["No website or contact domain"], "summary": "Not a company the AI recognises.",
}


def _review(db, job, **over):
    data = {**GOOD, **over}
    row = CompanyAiReview(
        company_key=ai.key_for(job), company_name=job.company, verdict=data["verdict"], confidence=data["confidence"],
        legitimacy=data["legitimacy"], recognised=data["recognised"], company_type=data["company_type"],
        official_domains=data["official_domains"], reasons=data["reasons"], red_flags=data["red_flags"],
        summary=data["summary"], model="gpt-test", checked_at=ai._now(),
    )
    db.add(row)
    db.flush()
    return row


@pytest.fixture
def ai_on(monkeypatch):
    """Platform AI switched on, with the model replaced by a scripted answer per company."""
    answers: dict[str, dict] = {}
    calls: list[str] = []
    cfg = SimpleNamespace(feature_on=lambda name: True, models={"strong": "gpt-test", "fast": "gpt-test"})
    monkeypatch.setattr(ai, "get_effective_ai", lambda db: cfg)

    def ask(_cfg, context):
        name = context.split("\n")[0].removeprefix("Employer name: ")
        calls.append(name)
        if name not in answers:
            raise AppError("AI_ERROR", "provider down", 502)
        return answers[name]

    monkeypatch.setattr(ai, "_ask", ask)
    monkeypatch.setattr(ai, "_failed", {})
    return SimpleNamespace(answers=answers, calls=calls)


def test_a_thin_listing_from_a_company_the_ai_recognises_is_genuine(db):
    job = _job(db, company="Infosys", description="")
    assert jv.assess(db, job)["verdict"] == "doubt"  # rules alone cannot vouch for it
    _review(db, job)
    result = jv.assess(db, job)
    assert result["verdict"] == "genuine" and "ai_verified_company" in result["signals"] and result["flags"] == []


def test_the_ai_never_clears_a_posting_the_rules_call_a_scam(db):
    job = _job(db, company="Infosys", description=FULL_JD + " Pay a registration fee of Rs 999 to confirm your seat.")
    _review(db, job)
    assert jv.assess(db, job)["verdict"] == "scam"


def test_a_recognised_company_with_an_unrelated_contact_domain_is_not_genuine(db):
    job = _job(db, company="Infosys", description=FULL_JD + " Send your CV to hr@infosys-careers-now.xyz today.")
    _review(db, job)
    result = jv.assess(db, job)
    assert result["verdict"] == "doubt" and "ai_domain_mismatch" in result["flags"]


def test_the_ais_own_domain_is_accepted_as_the_contact(db):
    job = _job(db, company="Infosys", description=FULL_JD + " Send your CV to talent@infosys.com today.")
    _review(db, job)
    assert jv.assess(db, job)["verdict"] == "genuine"


def test_the_ai_calls_a_scam_only_when_sure_and_specific(db):
    sure = _job(db, company="Infosyss Technologies")
    _review(db, sure, verdict="scam", confidence=92, recognised=False, red_flags=["Look-alike of Infosys"])
    assert jv.assess(db, sure)["verdict"] == "scam"
    unsure = _job(db, company="Odd Co")
    _review(db, unsure, verdict="scam", confidence=55, recognised=False, red_flags=["Looks odd"])
    result = jv.assess(db, unsure)
    assert result["verdict"] == "doubt" and "ai_doubts_company" in result["flags"]


def test_an_unknown_company_stays_doubt_and_the_reason_is_kept(db):
    job = _job(db, company="Quik Hire Staffing", description="")
    _review(db, job, **UNKNOWN)
    result = jv.assess(db, job)
    assert result["verdict"] == "doubt" and "ai_verified_company" not in result["signals"]


def test_the_models_reply_is_read_safely():
    fenced = "```json\n" + '{"recognised": false, "verdict": "genuine", "confidence": 99, "legitimacy": 99}' + "\n```"
    out = ai.parse(fenced)
    assert out["verdict"] == "doubt"  # a model that does not recognise the company cannot vouch for it
    parsed = ai.parse('{"recognised": true, "verdict": "bogus", "company_type": "alien", "official_domains": ["https://www.TCS.com/x", "not a domain"]}')
    assert parsed["verdict"] == "doubt" and parsed["company_type"] == "unknown" and parsed["official_domains"] == ["tcs.com"]
    with pytest.raises(AppError):
        ai.parse("sorry, I cannot help")


def test_one_review_per_company_is_asked_once_and_reused(db, ai_on):
    ai_on.answers["Infosys"] = GOOD
    a, b = _job(db, company="Infosys", description=""), _job(db, company="Infosys", description="", title="QA Engineer")
    reviews, fresh = ai.review_companies(db, [a, b])
    assert ai_on.calls == ["Infosys"] and fresh == {ai.key_for(a)}
    again, fresh_again = ai.review_companies(db, [a, b])
    assert ai_on.calls == ["Infosys"] and fresh_again == set() and ai.key_for(a) in again


def test_a_failing_provider_never_breaks_a_check_and_is_not_hammered(db, ai_on):
    job = _job(db, company="Mystery Corp", description="")
    row = jv.verify_job(db, job, ai=True)
    assert row.verdict == "doubt" and row.ai_review_at is None
    jv.verify_job(db, job, ai=True, force=True)
    assert ai_on.calls == ["Mystery Corp"]  # paused after the first failure


def test_gate_asks_the_ai_so_a_known_company_can_be_applied_to(db, ai_on):
    ai_on.answers["Infosys"] = GOOD
    job = _job(db, company="Infosys", description="")
    assert jv.gate(db, job).verdict == "genuine"
    state = jv.view(jv.verify_job(db, job))
    assert state["status"] == "genuine" and state["ai"]["checked"] and state["ai"]["confidence"] == 95


def test_one_review_moves_every_job_of_that_company(db, ai_on):
    ai_on.answers["Infosys"] = GOOD
    first, second = _job(db, company="Infosys", description="", company_key="infosys"), _job(db, company="Infosys", description="", company_key="")
    jv.views_for(db, [first, second])
    assert jv.view(jv.verify_job(db, second))["status"] == "doubt"
    other = _job(db, company="Infosys", description="", title="Not on the page", company_key="")
    jv.views_for(db, [first], ai_new=3)
    for job in (first, second, other):
        assert jv.view(jv.verify_job(db, job))["status"] == "genuine"
    assert ai.pending(db, [first, second]) == 0


def test_verify_now_asks_the_ai_again(db, ai_on):
    ai_on.answers["Infosys"] = GOOD
    job = _job(db, company="Infosys", description="")
    jv.verify_job(db, job, ai=True)
    jv.verify_job(db, job, force=True, ai=True, refresh_ai=True)
    assert ai_on.calls == ["Infosys", "Infosys"]


def test_a_job_board_or_job_title_in_the_company_field_is_not_an_employer(db, ai_on):
    for name in ("Linkedin", "Internshala", "Senior Developer"):
        job = _job(db, company=name, description="")
        _review(db, job)  # even a stored review cannot make a placeholder a company
        result = jv.assess(db, job)
        assert "company_name_missing" in result["flags"] and "ai_verified_company" not in result["signals"]
        assert not ai.reviewable(job)
    assert ai_on.calls == []


def test_directory_only_company_can_be_reviewed_without_a_job(db, ai_on):
    from backend.app.services import admin_service, company_directory_service as directory

    directory.record_details(
        db, "MLYMPIX", website="https://mlympix.example", location="Bengaluru",
        industry="Software company", about="A Bengaluru software firm.",
    )
    db.commit()
    ai_on.answers["MLYMPIX"] = {
        **GOOD, "company_type": "product_company", "official_domains": ["mlympix.example"],
        "summary": "Looks like a small product company in Bengaluru.",
    }
    row = ai.review_directory_company(db, "MLYMPIX")
    assert row is not None and row.verdict == "genuine"
    assert ai_on.calls == ["MLYMPIX"]
    profile = directory.get_profile(db, "MLYMPIX")
    assert profile.website == "https://mlympix.example"

    out = admin_service.run_company_ai_check_one(db, "MLYMPIX")
    assert out["reviewed"] == 0  # fresh review already present
    assert out["ai"]["verdict"] == "genuine"
    assert out["detail"]["location"] == "Bengaluru"

    forced = admin_service.run_company_ai_check_one(db, "MLYMPIX", force=True)
    assert forced["reviewed"] == 1 and ai_on.calls == ["MLYMPIX", "MLYMPIX"]


def test_new_company_profile_queues_a_mandatory_ai_check(db, monkeypatch):
    from backend.app.services import company_directory_service as directory

    queued: list[str] = []
    monkeypatch.setattr(ai, "schedule_ai_check", lambda name, force=False: queued.append(name))
    directory.get_or_create_profile(db, "Acme Robotics")
    db.commit()
    assert queued == ["Acme Robotics"]
    directory.get_or_create_profile(db, "Acme Robotics")
    assert queued == ["Acme Robotics"], "existing profiles must not re-queue"


def test_bulk_ai_check_covers_directory_only_companies(db, ai_on):
    from backend.app.services import admin_service, company_directory_service as directory

    directory.record_details(db, "MLYMPIX", website="https://mlympix.example", location="Bengaluru")
    db.commit()
    ai_on.answers["MLYMPIX"] = {
        **GOOD, "company_type": "product_company", "official_domains": ["mlympix.example"],
        "summary": "Looks like a small product company in Bengaluru.",
    }
    out = admin_service.run_company_ai_checks(db, limit=5, filter="ai_unchecked")
    assert out["reviewed"] >= 1
    assert ai_on.calls == ["MLYMPIX"]
