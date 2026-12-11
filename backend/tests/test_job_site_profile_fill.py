"""Server profile fill framework + LinkedIn readiness without desktop."""

from __future__ import annotations

from sqlalchemy import select

from backend.app.models import User
from backend.app.services import job_site_profile_fill_service as fill
from backend.app.services import linkedin_profile_sync_service as lp_sync
from backend.app.services.job_login_service import SIGNUP_URLS


def _user(db, email: str) -> User:
    return db.scalar(select(User).where(User.email == email))


def test_adapters_registered_for_all_signup_urls():
    for key in SIGNUP_URLS:
        assert key in fill._ADAPTERS, f"missing adapter for {key}"
    assert "generic" in fill._ADAPTERS
    assert fill._ADAPTERS["linkedin"].site_key == "linkedin"
    assert fill._ADAPTERS["naukri"].site_key == "naukri"


def test_build_fill_plan_from_master(make_user, db):
    make_user("fill-plan@example.com")
    user = _user(db, "fill-plan@example.com")
    plan = fill.build_fill_plan(db, user, "naukri")
    assert plan["site_key"] == "naukri"
    assert isinstance(plan["sections"], list)
    assert any(s["section"] == "skills" for s in plan["sections"])


def test_linkedin_readiness_no_device_requires_vault(make_user, db):
    make_user("fill-ready@example.com")
    user = _user(db, "fill-ready@example.com")
    problems = lp_sync.readiness_problems(db, user)
    assert any("Vault" in p or "LinkedIn login" in p for p in problems)
    assert not any("desktop" in p.lower() for p in problems)


def test_apply_gate_blocks_missing_vault(make_user, db):
    make_user("fill-gate@example.com")
    user = _user(db, "fill-gate@example.com")
    reason = fill.apply_gate_blocks(db, user.id, "naukri")
    assert reason is not None
    assert "Vault" in reason or "missing" in reason.lower()


def test_report_for_candidate_empty(make_user, db):
    make_user("fill-report@example.com")
    user = _user(db, "fill-report@example.com")
    report = fill.report_for_candidate(db, user.id)
    assert "items" in report
    assert report["apply_gate_percent"] >= 0


def test_naukri_adapter_unit_missing_creds(make_user, db, monkeypatch):
    make_user("fill-naukri@example.com")
    user = _user(db, "fill-naukri@example.com")
    plan = fill.build_fill_plan(db, user, "naukri")
    result = fill._ADAPTERS["naukri"].fill(db, user, plan)
    assert result.outcome == "paused"
    assert result.intervention_type == "identity"
