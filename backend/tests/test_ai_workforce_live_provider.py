"""MP-S5 Live OpenAI workforce provider — mocked HTTP only; never hits real OpenAI."""

from __future__ import annotations

import json
import httpx
import pytest

from backend.app.core.errors import AppError
from backend.app.services import ai_workforce_provider as provider
from backend.app.services.platform_settings_service import EffectiveAi


@pytest.fixture
def workforce_on(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_AI_WORKFORCE", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 0.0)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PROVIDER_MODE", "MOCK")
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)


def _eff(**overrides) -> EffectiveAi:
    base = dict(
        enabled=True,
        provider="openai",
        base_url="https://api.openai.com/v1",
        api_key="sk-test-not-real",
        models={"fast": "gpt-4o-mini", "strong": "gpt-4o", "embedding": "text-embedding-3-small"},
        features={"applications": True, "resume": True, "mock_interview": True, "profile_sync": True, "outreach": True},
        workforce_models={
            "default": "",
            "planning": "",
            "conversation": "",
            "documents": "",
            "classification": "",
            "semantic_qc": "",
        },
        slot_enabled=True,
    )
    base.update(overrides)
    return EffectiveAi(**base)


def _patch_platform_ai(monkeypatch, eff: EffectiveAi) -> None:
    """Patch both settings service and ai_service registry resolvers used by LIVE."""
    from backend.app.services import ai_service
    from backend.app.services import platform_settings_service as pss
    from backend.app.services.platform_settings_service import EffectiveAiRegistry

    ready = [eff] if eff.enabled and eff.configured and eff.slot_enabled else []
    registry = EffectiveAiRegistry(
        enabled=eff.enabled,
        primary_provider=eff.provider,
        failover_order=(eff.provider,),
        features=eff.features,
        slots={eff.provider: eff},
    )
    monkeypatch.setattr(pss, "get_effective_ai", lambda _db: eff)
    monkeypatch.setattr(pss, "get_ai_registry", lambda _db: registry)
    monkeypatch.setattr(pss, "resolve_providers_for_call", lambda _db: list(ready))
    monkeypatch.setattr(ai_service, "get_ai_registry", lambda _db: registry)
    monkeypatch.setattr(ai_service, "resolve_providers_for_call", lambda _db: list(ready))


def _user(db, email: str = "live@example.com", *, budget: float = 5.0):
    from backend.app.core.security import hash_password
    from backend.app.models import User
    from backend.app.services import ai_workforce_mode as mode_svc

    user = User(email=email, password_hash=hash_password("correct horse battery"), is_active=True, is_verified=True)
    db.add(user)
    db.flush()
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="WORKFORCE",
        assigned_by_user_id=user.id,
        reason="live provider test",
        enabled_workers=None,
        workforce_eligible=True,
        candidate_budget_usd_monthly=budget,
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    return user


def _enable_live(monkeypatch, *, budget: float = 5.0):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", budget)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PROVIDER_MODE", "MOCK")  # LIVE comes from live flag


def test_platform_key_reuse_live_success(db, workforce_on, monkeypatch):
    from backend.app.services import ai_service

    _enable_live(monkeypatch)
    user = _user(db)
    _patch_platform_ai(monkeypatch, _eff())

    def post(url, headers=None, json=None, timeout=None, params=None):
        assert headers["Authorization"] == "Bearer sk-test-not-real"
        assert json.get("response_format") == {"type": "json_object"}
        content = __import__("json").dumps({"reply": "ok", "verified_only": True, "clarifications": []})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    monkeypatch.setattr(ai_service._http, "post", post)

    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": "hello"}],
            response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
            candidate_user_id=user.id,
            estimated_cost_usd=0.02,
        ),
    )
    assert resp.mode == provider.ProviderMode.LIVE
    assert resp.billable is True
    assert resp.provider == "openai"
    assert resp.content["reply"] == "ok"
    assert resp.cost_usd > 0


def test_missing_credentials_no_silent_mock(db, workforce_on, monkeypatch):
    _enable_live(monkeypatch)
    user = _user(db)
    _patch_platform_ai(monkeypatch, _eff(api_key="", enabled=True))
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code == "AI_DISABLED"
    # Ensure no LIVE-labeled mock usage slipped through
    from backend.app.models.ai_workforce import AiProviderUsage
    from sqlalchemy import select

    live_mock = db.scalars(select(AiProviderUsage).where(AiProviderUsage.mode == "LIVE", AiProviderUsage.provider == "mock")).all()
    assert live_mock == []


def test_gemini_provider_allowed_for_live(db, workforce_on, monkeypatch):
    """Gemini is a first-class LIVE provider (JSON via generateContent)."""
    from backend.app.services import ai_service

    _enable_live(monkeypatch)
    user = _user(db)
    gem = _eff(
        provider="gemini",
        api_key="AIza-test",
        base_url="",
        models={"fast": "gemini-2.0-flash", "strong": "gemini-1.5-pro", "embedding": "text-embedding-004"},
    )
    _patch_platform_ai(monkeypatch, gem)

    def post(url, headers=None, json=None, timeout=None, params=None):
        assert "generativelanguage.googleapis.com" in str(url)
        assert (json or {}).get("generationConfig", {}).get("responseMimeType") == "application/json"
        content = __import__("json").dumps({"reply": "gemini-ok", "verified_only": True, "clarifications": []})
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": content}]}}],
                "usageMetadata": {"promptTokenCount": 8, "candidatesTokenCount": 4},
            },
        )

    monkeypatch.setattr(ai_service._http, "post", post)
    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": "hi"}],
            response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
            candidate_user_id=user.id,
            estimated_cost_usd=0.02,
        ),
    )
    assert resp.mode == provider.ProviderMode.LIVE
    assert resp.content["reply"] == "gemini-ok"


def test_invalid_model_rejected(db, workforce_on, monkeypatch):
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db)
    _patch_platform_ai(monkeypatch, _eff())
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                model="totally-fake-model-xyz",
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code == "INVALID_MODEL"


def test_schema_reject_live(db, workforce_on, monkeypatch):
    from backend.app.services import ai_service
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db, email="schema-live@example.com")
    _patch_platform_ai(monkeypatch, _eff())

    def post(url, headers=None, json=None, timeout=None):
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "{\"not_reply\": true}"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 2},
            },
        )

    monkeypatch.setattr(ai_service._http, "post", post)
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code in {"INVALID_MODEL_OUTPUT", "PROVIDER_INVALID_RESPONSE"}


def test_rate_limit_mapped(db, workforce_on, monkeypatch):
    from backend.app.services import ai_service
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db, email="rl@example.com")
    _patch_platform_ai(monkeypatch, _eff())
    monkeypatch.setattr(ai_service, "_CHAT_ATTEMPTS", 1)

    def post(url, headers=None, json=None, timeout=None):
        return httpx.Response(429, json={"error": {"message": "rate"}})

    monkeypatch.setattr(ai_service._http, "post", post)
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code in {"PROVIDER_RATE_LIMITED", "PROVIDER_UNAVAILABLE", "AI_RATE_LIMIT", "AI_UNAVAILABLE"}


def test_auth_failure_mapped(db, workforce_on, monkeypatch):
    from backend.app.services import ai_service
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db, email="auth@example.com")
    _patch_platform_ai(monkeypatch, _eff())

    def post(url, headers=None, json=None, timeout=None):
        return httpx.Response(401, text="unauthorized")

    monkeypatch.setattr(ai_service._http, "post", post)
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code == "PROVIDER_AUTH_FAILED"


def test_budget_exhaustion_blocks(db, workforce_on, monkeypatch):
    _enable_live(monkeypatch, budget=0.0)
    with pytest.raises(AppError) as err:
        provider.resolve_mode()
    assert err.value.code == "BUDGET_EXHAUSTED"


def test_candidate_budget_zero_blocks_live(db, workforce_on, monkeypatch):
    from backend.app.services import platform_settings_service as pss

    user = _user(db, email="nobudget@example.com", budget=0.0)
    _enable_live(monkeypatch, budget=5.0)
    _patch_platform_ai(monkeypatch, _eff())
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code == "CANDIDATE_BUDGET_EXHAUSTED"


def test_emergency_suspend_blocks_live(db, workforce_on, monkeypatch):
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db, email="suspend@example.com")
    mode_svc.set_emergency_suspension(db, suspended=True, reason="audit drill", actor_user_id=user.id)
    _patch_platform_ai(monkeypatch, _eff())
    with pytest.raises(AppError) as err:
        provider.complete_structured(
            db,
            provider.ProviderRequest(
                task_key="career_analyst_chat",
                messages=[{"role": "user", "content": "hi"}],
                candidate_user_id=user.id,
                estimated_cost_usd=0.02,
            ),
        )
    assert err.value.code in {"WORKFORCE_SUSPENDED", "WORKFORCE_EMERGENCY_SUSPENDED"}


def test_cover_letter_does_not_silent_fallback_on_live(db, workforce_on, monkeypatch):
    from backend.app.services import ai_workforce_specialists as specialists
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db, email="cover@example.com")
    _patch_platform_ai(monkeypatch, _eff(api_key=""))
    with pytest.raises(AppError) as err:
        specialists.cover_letter_specialist_prepare(
            db,
            candidate_user_id=user.id,
            resume_ref="resume-1",
            job_context={"title": "Engineer", "company": "Acme"},
        )
    assert err.value.code in {"AI_DISABLED", "BUDGET_EXHAUSTED", "CANDIDATE_BUDGET_EXHAUSTED", "PROVIDER_AUTH_FAILED"}


def test_external_flags_remain_off_during_live_path(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.services import ai_service
    from backend.app.services import platform_settings_service as pss

    _enable_live(monkeypatch)
    user = _user(db, email="ext@example.com")
    _patch_platform_ai(monkeypatch, _eff())

    def post(url, headers=None, json=None, timeout=None):
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "{\"reply\": \"ok\", \"verified_only\": true, \"clarifications\": []}"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 2},
            },
        )

    monkeypatch.setattr(ai_service._http, "post", post)
    provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": "hi"}],
            candidate_user_id=user.id,
            response_schema={"required": ["reply"], "properties": {"reply": {"type": "string"}}},
            estimated_cost_usd=0.02,
        ),
    )
    assert config_module.settings.ALLOW_LIVE_EXTERNAL_ACTIONS is False
    assert config_module.settings.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED is False
    assert config_module.settings.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED is False
    assert config_module.settings.ENABLE_MONETIZATION_CHECKOUT_V2 is False


def test_provider_runtime_snapshot_hides_secrets(db, workforce_on):
    snap = provider.provider_runtime_snapshot(db)
    blob = json.dumps(snap)
    assert "sk-" not in blob
    assert "sk-test" not in blob
    assert "Bearer" not in blob
    # Must never expose decrypted credential values
    assert snap.get("api_key") is None
    assert "api_key_encrypted" not in blob


def test_test_mode_never_labeled_live(db, workforce_on, monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_BUDGET_USD_MONTHLY", 5.0)
    monkeypatch.setattr(config_module.settings, "AI_WORKFORCE_PROVIDER_MODE", "TEST")
    user = _user(db, email="testmode@example.com")
    resp = provider.complete_structured(
        db,
        provider.ProviderRequest(
            task_key="career_analyst_chat",
            messages=[{"role": "user", "content": "hi"}],
            candidate_user_id=user.id,
        ),
    )
    assert resp.mode == provider.ProviderMode.TEST
    assert resp.billable is False
    assert resp.provider == "test-fixture"
