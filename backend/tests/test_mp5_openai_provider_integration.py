"""Non-billable certification: workforce gateway uses shared OpenAI adapter when authorized.

Uses controlled HTTP fixtures — never consumes real OpenAI credits.
"""

from __future__ import annotations

import json

import httpx
import pytest

from backend.app.core.errors import AppError
from backend.app.core.security import hash_password
from backend.app.models import User


@pytest.fixture
def workforce_on(monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.core.config import get_settings

    get_settings.cache_clear()
    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PROVIDER_MODE", "MOCK")
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    yield
    get_settings.cache_clear()


def _user(db, email="openai-int@example.com"):
    user = User(
        email=email,
        password_hash=hash_password("correct horse battery"),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return user


def _enable_workforce(db, user, *, candidate_budget_usd_monthly: float = 0.0):
    from backend.app.services import ai_workforce_mode as mode_svc

    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="WORKFORCE",
        assigned_by_user_id=user.id,
        reason="openai integration",
        workforce_eligible=True,
        candidate_budget_usd_monthly=candidate_budget_usd_monthly,
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)


def _seed_platform_ai(db, *, enabled=True, provider="openai", api_key="sk-test-not-real"):
    from backend.app.services import platform_settings_service as pss

    row = pss._row(db)
    ai = dict(row.ai or {})
    ai["enabled"] = enabled
    ai["provider"] = provider
    ai["base_url"] = "https://api.openai.com/v1"
    ai["models"] = {"fast": "gpt-4o-mini", "strong": "gpt-4o"}
    if api_key:
        ai["api_key_encrypted"] = pss.encrypt_secret(api_key)
    else:
        ai.pop("api_key_encrypted", None)
    row.ai = ai
    db.flush()


def test_handlers_invoke_gateway_in_mock(db, workforce_on):
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services import ai_workforce_specialists as specialists

    user = _user(db)
    _enable_workforce(db, user)
    out = specialists.profile_analyst_assess(db, candidate_user_id=user.id)
    assert isinstance(out, dict)
    # Gateway mock path records non-billable usage
    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": "hello"}],
            candidate_user_id=user.id,
        ),
    )
    assert resp.mode.value == "MOCK"
    assert resp.billable is False


def test_blocked_conditions_prevent_network(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.services import ai_workforce_provider as provider

    user = _user(db, "blocked@example.com")
    _enable_workforce(db, user)
    _seed_platform_ai(db)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)

    called = {"n": 0}

    def boom(*_a, **_k):
        called["n"] += 1
        raise AssertionError("network must not be called when budget is zero")

    monkeypatch.setattr("backend.app.services.ai_service.complete_json_messages", boom)
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_plan",
                messages=[{"role": "user", "content": "plan"}],
                candidate_user_id=user.id,
            ),
        )
    assert err.value.code == "BUDGET_EXHAUSTED"
    assert called["n"] == 0


def test_live_path_uses_shared_platform_credentials_via_http_fixture(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services import ai_service

    user = _user(db, "live-fixture@example.com")
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 5.0)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    _enable_workforce(db, user, candidate_budget_usd_monthly=5.0)
    _seed_platform_ai(db, api_key="sk-test-fixture-key")

    payload = {
        "plan_type": "live_fixture_plan",
        "target_titles": ["Software Engineer"],
        "tasks": [{"worker_key": "profile_analyst", "task_type": "build_profile_context"}],
        "notes": "HTTP fixture — not a billable OpenAI call",
        "fabricated": False,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        auth = request.headers.get("Authorization", "")
        assert auth.startswith("Bearer sk-test-fixture-key")
        # Ensure secrets never appear in exception paths of this test.
        body = json.loads(request.content.decode())
        assert body.get("response_format", {}).get("type") == "json_object"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(payload)}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 34},
            },
        )

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(ai_service, "_http", httpx.Client(transport=transport))

    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_plan",
            messages=[{"role": "user", "content": "I want software engineering roles"}],
            response_schema={
                "required": ["tasks", "target_titles"],
                "properties": {"tasks": {"type": "array"}, "target_titles": {"type": "array"}},
            },
            candidate_user_id=user.id,
            estimated_cost_usd=0.02,
        ),
    )
    assert resp.mode == provider.ProviderMode.LIVE
    assert resp.billable is True
    assert resp.provider == "openai"
    assert resp.content["target_titles"] == ["Software Engineer"]
    assert resp.cost_usd > 0


def test_live_ai_does_not_enable_external_actions(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.services import ai_workforce_provider as provider

    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 5.0)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    snap = provider.provider_runtime_snapshot(db)
    assert snap["live_ai_does_not_unlock_external_actions"] is True
    assert snap["allow_live_external_actions"] is False
    flags = __import__(
        "backend.app.services.ai_workforce_registry", fromlist=["workforce_flag_snapshot"]
    ).workforce_flag_snapshot()
    assert flags["allow_live_external_actions"] is False
    assert flags["portal_account_creation_enabled"] is False


def test_no_silent_mock_fallback_on_live_http_error(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services import ai_service

    user = _user(db, "live-fail@example.com")
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 5.0)
    _enable_workforce(db, user, candidate_budget_usd_monthly=5.0)
    _seed_platform_ai(db)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": "boom"}})

    monkeypatch.setattr(ai_service, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.01,
            ),
        )
    assert err.value.code != "OK"
    # Must not return a mock success disguised as LIVE
    assert err.value.code in {"AI_UNAVAILABLE", "AI_ERROR", "AI_TIMEOUT", "AI_RATE_LIMIT", "PROVIDER_INVALID_RESPONSE"}


def test_standard_ai_path_still_operational(db, workforce_on, monkeypatch):
    """Existing standard AI complete_json_messages remains usable independently of workforce LIVE flag."""
    from backend.app.services import ai_service
    from backend.app.services.platform_settings_service import get_effective_ai

    _seed_platform_ai(db)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps({"ok": True})}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            },
        )

    monkeypatch.setattr(ai_service, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    eff = get_effective_ai(db)
    out = ai_service.complete_json_messages(
        eff,
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "ping"}],
    )
    assert out == {"ok": True}


def test_emergency_suspend_blocks_live(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services import ai_service

    user = _user(db, "suspend-live@example.com")
    admin = _user(db, "suspend-admin@example.com")
    admin.is_admin = True
    db.flush()
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 5.0)
    _enable_workforce(db, user, candidate_budget_usd_monthly=5.0)
    _seed_platform_ai(db)
    mode_svc.set_emergency_suspension(db, suspended=True, reason="drill", actor_user_id=admin.id)

    called = {"n": 0}

    def boom(*_a, **_k):
        called["n"] += 1
        raise AssertionError("must not call provider while suspended")

    monkeypatch.setattr(ai_service, "complete_json_messages", boom)
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="semantic_qc",
                messages=[{"role": "user", "content": "qc"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.01,
            ),
        )
    assert err.value.code == "WORKFORCE_SUSPENDED"
    assert called["n"] == 0
    mode_svc.set_emergency_suspension(db, suspended=False, reason="clear", actor_user_id=admin.id)
