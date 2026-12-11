"""MP-S5 foundation — eleven-worker registry, flags, and containment."""

from __future__ import annotations

import pytest

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.core.external_actions import assert_destination_submit_allowed, assert_signup_automation_allowed
from backend.app.services import ai_workforce_registry as registry


def test_workforce_flags_default_off(monkeypatch):
    for key in (
        "ENABLE_AI_WORKFORCE",
        "AI_WORKFORCE_SCHEDULES_ENABLED",
        "AI_WORKFORCE_LIVE_PROVIDER_ENABLED",
        "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED",
        "AI_WORKFORCE_EMAIL_ACCESS_ENABLED",
        "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED",
        "AI_WORKFORCE_BUDGET_USD_MONTHLY",
    ):
        monkeypatch.delenv(key, raising=False)
    s = Settings(_env_file=None)
    assert s.ENABLE_AI_WORKFORCE is False
    assert s.AI_WORKFORCE_SCHEDULES_ENABLED is False
    assert s.AI_WORKFORCE_LIVE_PROVIDER_ENABLED is False
    assert s.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED is False
    assert s.AI_WORKFORCE_EMAIL_ACCESS_ENABLED is False
    assert s.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED is False
    assert s.AI_WORKFORCE_BUDGET_USD_MONTHLY == 0.0


def test_enabling_workforce_does_not_unlock_live_external_actions(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    monkeypatch.setattr(config_module.settings, "JOB_SIGNUP_AUTOMATION_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "DESTINATION_INTEGRATIONS_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "PLAYWRIGHT_RUNTIME_ENABLED", False)
    with pytest.raises(AppError) as signup:
        assert_signup_automation_allowed()
    assert signup.value.code == "EXTERNAL_ACTION_DISABLED"
    with pytest.raises(AppError) as submit:
        assert_destination_submit_allowed()
    assert submit.value.code == "EXTERNAL_ACTION_DISABLED"


def test_registry_seeds_exactly_eleven_and_is_idempotent(db):
    first = registry.ensure_registry(db)
    assert len(first) == 11
    keys = [row.worker_key for row in first]
    assert keys == [spec["worker_key"] for spec in registry.WORKER_SPECS]
    assert "career_manager" in keys and "account_creation" in keys and "quality_control" in keys
    second = registry.ensure_registry(db)
    assert len(second) == 11
    assert {row.id for row in first} == {row.id for row in second}
    assert registry.registry_count(db) == 11


def test_capability_matrix_matches_registry_statuses():
    """Registry implementation_status is the single source for provider_capability_matrix classes."""
    from backend.app.services.ai_workforce_provider import provider_capability_matrix

    by_key = {spec["worker_key"]: spec for spec in registry.WORKER_SPECS}
    assert by_key["account_creation"]["implementation_status"] == "FUNCTIONAL_MOCK"
    assert by_key["application_manager"]["implementation_status"] == "FUNCTIONAL_MOCK"
    assert by_key["cover_letter_specialist"]["implementation_status"] == "LIVE_INTEGRATED"
    assert by_key["mail_manager"]["implementation_status"] == "FUNCTIONAL_MOCK"

    caps = provider_capability_matrix()["capabilities"]
    derived = registry.capability_matrix_from_registry()
    assert caps == derived
    for spec in registry.WORKER_SPECS:
        matrix_key = spec["matrix_key"]
        assert caps[matrix_key]["class"] == spec["implementation_status"]
        assert caps[matrix_key]["worker_key"] == spec["worker_key"]
        assert caps[matrix_key]["validated_live"] is False


def test_workers_api_requires_workforce_flag(api, make_user, monkeypatch):
    from backend.app.core import config as config_module

    client = make_user("workforce-flag@example.com")
    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", False)
    denied = client.get("/api/ai/workers")
    assert denied.status_code == 409
    assert denied.json()["error"]["code"] == "WORKFORCE_DISABLED"

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    ok_resp = client.get("/api/ai/workers")
    assert ok_resp.status_code == 200
    body = ok_resp.json()["data"]
    assert body["count"] == 11
    assert len(body["items"]) == 11
    assert all(item["activity"] == [] for item in body["items"])
    assert body["flags"]["enable_ai_workforce"] is True
    assert body["flags"]["allow_live_external_actions"] is False


def test_workforce_overview_scoped_to_candidate(api, make_user, db, monkeypatch):
    from sqlalchemy import select

    from backend.app.core import config as config_module
    from backend.app.models import User

    client = make_user("workforce-overview@example.com")
    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    user = db.scalar(select(User).where(User.email == "workforce-overview@example.com"))
    assert user is not None
    resp = client.get("/api/ai/workforce")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["candidate_user_id"] == str(user.id)
    assert data["workflows"] == []
    assert data["tasks"] == []
    assert len(data["workers"]) == 11
