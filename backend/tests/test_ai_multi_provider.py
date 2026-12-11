"""Multi-provider AI: migrate-on-read, Gemini adapters, busy failover."""

from __future__ import annotations

import base64

import httpx
import pytest

from backend.app.core.errors import AppError
from backend.app.schemas.platform_settings import AiIn, AiModelsIn, AiProviderSlotIn
from backend.app.services import ai_service
from backend.app.services import platform_settings_service as pss
from backend.app.services.platform_settings_service import EffectiveAi, normalize_ai_settings
from backend.tests.conftest import csrf_headers


def test_normalize_migrates_legacy_single_provider():
    raw = {
        "enabled": True,
        "provider": "openai",
        "base_url": "https://api.openai.com/v1",
        "api_key_encrypted": "enc-legacy",
        "models": {"fast": "gpt-4o-mini", "strong": "gpt-4o", "embedding": "text-embedding-3-small"},
        "features": {"applications": True, "resume": True},
    }
    norm = normalize_ai_settings(raw)
    assert norm["primary_provider"] == "openai"
    assert norm["providers"]["openai"]["enabled"] is True
    assert norm["providers"]["openai"]["api_key_encrypted"] == "enc-legacy"
    assert norm["providers"]["gemini"]["enabled"] is False
    assert "openai" in norm["failover_order"]


def test_admin_ai_multi_provider_round_trip(api, make_user, engine, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    admin = make_user("ai-multi-admin@example.com")
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from backend.app.models import User

    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == "ai-multi-admin@example.com"))
        user.is_admin = True
        session.commit()

    payload = AiIn(
        enabled=True,
        primary_provider="openai",
        failover_order=["openai", "gemini", "openai_compatible"],
        providers={
            "openai": AiProviderSlotIn(
                enabled=True,
                api_key="sk-openai",
                base_url="https://api.openai.com/v1",
                models=AiModelsIn(fast="gpt-4o-mini", strong="gpt-4o", embedding="text-embedding-3-small"),
            ),
            "gemini": AiProviderSlotIn(
                enabled=True,
                api_key="AIza-gemini",
                models=AiModelsIn(
                    fast="gemini-2.0-flash", strong="gemini-1.5-pro", embedding="text-embedding-004"
                ),
            ),
            "openai_compatible": AiProviderSlotIn(enabled=False),
        },
        models=AiModelsIn(fast="gpt-4o-mini", strong="gpt-4o", embedding="text-embedding-3-small"),
    )
    resp = admin.put(
        "/api/admin/settings/ai",
        json=payload.model_dump(),
        headers=csrf_headers(admin),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]["ai"]
    assert data["primary_provider"] == "openai"
    assert data["providers"]["openai"]["api_key_configured"] is True
    assert data["providers"]["gemini"]["api_key_configured"] is True
    assert data["providers"]["gemini"]["enabled"] is True
    assert data["supports_stt"] is True
    assert data["supports_tts"] is True
    assert data["supports_embeddings"] is True
    assert data["capability_notes"] == []
    assert data["workforce_provider_compatible"] is True


def test_gemini_json_and_embed(monkeypatch):
    cfg = EffectiveAi(
        enabled=True,
        provider="gemini",
        base_url="",
        api_key="AIza-test",
        models={"fast": "gemini-2.0-flash", "strong": "gemini-1.5-pro", "embedding": "text-embedding-004"},
        features={"applications": True, "resume": True},
        workforce_models={},
        slot_enabled=True,
    )

    def post(url, headers=None, json=None, timeout=None, params=None):
        url_s = str(url)
        if "embedContent" in url_s:
            return httpx.Response(200, json={"embedding": {"values": [0.1, 0.2, 0.3]}})
        if "generateContent" in url_s:
            assert (json or {}).get("generationConfig", {}).get("responseMimeType") == "application/json"
            return httpx.Response(
                200,
                json={
                    "candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}],
                    "usageMetadata": {"promptTokenCount": 2, "candidatesTokenCount": 1},
                },
            )
        raise AssertionError(url_s)

    monkeypatch.setattr(ai_service._http, "post", post)
    parsed = ai_service.complete_json_messages(
        cfg, model="gemini-2.0-flash", messages=[{"role": "user", "content": "hi"}]
    )
    assert parsed == {"ok": True}
    vectors = ai_service._gemini_embed(cfg, ["hello"])
    assert vectors == [[0.1, 0.2, 0.3]]


def test_gemini_transcribe(monkeypatch):
    cfg = EffectiveAi(
        enabled=True,
        provider="gemini",
        base_url="",
        api_key="AIza-test",
        models={"fast": "gemini-2.0-flash", "strong": "gemini-1.5-pro", "embedding": "text-embedding-004"},
        features={"mock_interview": True},
        workforce_models={},
        slot_enabled=True,
    )

    def post(url, headers=None, json=None, timeout=None, params=None):
        parts = (json or {})["contents"][0]["parts"]
        assert any("inline_data" in p for p in parts)
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "hello from audio"}]}}]},
        )

    monkeypatch.setattr(ai_service._http, "post", post)
    text = ai_service._gemini_transcribe(cfg, b"fake-audio", "clip.webm")
    assert text == "hello from audio"


def test_failover_primary_busy_then_secondary(db, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    monkeypatch.setattr(ai_service, "_CHAT_ATTEMPTS", 1)
    monkeypatch.setattr(ai_service, "_retry_pause", lambda _a: None)
    pss.update_ai(
        db,
        AiIn(
            enabled=True,
            primary_provider="openai",
            failover_order=["openai", "gemini"],
            providers={
                "openai": AiProviderSlotIn(
                    enabled=True,
                    api_key="sk-primary",
                    base_url="https://api.openai.com/v1",
                    models=AiModelsIn(fast="gpt-4o-mini", strong="gpt-4o", embedding="text-embedding-3-small"),
                ),
                "gemini": AiProviderSlotIn(
                    enabled=True,
                    api_key="AIza-secondary",
                    models=AiModelsIn(
                        fast="gemini-2.0-flash", strong="gemini-1.5-pro", embedding="text-embedding-004"
                    ),
                ),
            },
            models=AiModelsIn(fast="gpt-4o-mini", strong="gpt-4o", embedding="text-embedding-3-small"),
            features={"applications": True, "resume": True, "mock_interview": True},
        ),
    )
    db.commit()

    calls: list[str] = []

    def post(url, headers=None, json=None, timeout=None, params=None):
        url_s = str(url)
        calls.append(url_s)
        if "api.openai.com" in url_s:
            return httpx.Response(429, text="rate_limit_exceeded")
        if "generativelanguage.googleapis.com" in url_s:
            return httpx.Response(
                200,
                json={
                    "candidates": [{"content": {"parts": [{"text": "from-gemini"}]}}],
                    "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1},
                },
            )
        raise AssertionError(url_s)

    monkeypatch.setattr(ai_service._http, "post", post)
    out = ai_service.complete(db, ai_service.AiTask.TEST, system="s", user="u")
    assert out == "from-gemini"
    assert any("api.openai.com" in c for c in calls)
    assert any("generativelanguage.googleapis.com" in c for c in calls)


def test_failover_all_busy_raises(db, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    monkeypatch.setattr(ai_service, "_CHAT_ATTEMPTS", 1)
    monkeypatch.setattr(ai_service, "_retry_pause", lambda _a: None)
    pss.update_ai(
        db,
        AiIn(
            enabled=True,
            primary_provider="openai",
            failover_order=["openai", "gemini"],
            providers={
                "openai": AiProviderSlotIn(
                    enabled=True,
                    api_key="sk-primary",
                    base_url="https://api.openai.com/v1",
                    models=AiModelsIn(fast="gpt-4o-mini", strong="gpt-4o", embedding="text-embedding-3-small"),
                ),
                "gemini": AiProviderSlotIn(
                    enabled=True,
                    api_key="AIza-secondary",
                    models=AiModelsIn(
                        fast="gemini-2.0-flash", strong="gemini-1.5-pro", embedding="text-embedding-004"
                    ),
                ),
            },
            models=AiModelsIn(fast="gpt-4o-mini", strong="gpt-4o", embedding="text-embedding-3-small"),
            features={"applications": True},
        ),
    )
    db.commit()

    def post(url, headers=None, json=None, timeout=None, params=None):
        return httpx.Response(503, text="overloaded")

    monkeypatch.setattr(ai_service._http, "post", post)
    with pytest.raises(AppError) as err:
        ai_service.complete(db, ai_service.AiTask.TEST, system="s", user="u")
    assert err.value.code in {"AI_UNAVAILABLE", "AI_RATE_LIMIT", "AI_ERROR"}


def test_gemini_tts_wraps_pcm(monkeypatch):
    cfg = EffectiveAi(
        enabled=True,
        provider="gemini",
        base_url="",
        api_key="AIza-test",
        models={"fast": "gemini-2.0-flash", "strong": "gemini-1.5-pro", "embedding": "text-embedding-004"},
        features={"mock_interview": True},
        workforce_models={},
        slot_enabled=True,
    )
    pcm = b"\x00\x01" * 100

    def post(url, headers=None, json=None, timeout=None, params=None):
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": "audio/L16;codec=pcm;rate=24000",
                                        "data": base64.b64encode(pcm).decode("ascii"),
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(ai_service._http, "post", post)
    audio = ai_service._gemini_synthesize(cfg, "Hello")
    assert audio[:4] == b"RIFF"
    assert len(audio) > len(pcm)
