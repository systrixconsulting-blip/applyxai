"""Platform AI service."""

import pytest

from backend.app.core.errors import AppError
from backend.app.schemas.platform_settings import AiIn
from backend.app.services import ai_service, platform_settings_service as ps
from backend.tests.conftest import csrf_headers


def test_admin_ai_settings_round_trip(api, make_user, engine, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    admin = make_user("ai-admin@example.com")
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from backend.app.models import User

    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == "ai-admin@example.com"))
        user.is_admin = True
        session.commit()

    resp = admin.put(
        "/api/admin/settings/ai",
        json=AiIn(
            enabled=True,
            provider="openai",
            base_url="https://api.openai.com/v1",
            api_key="sk-test-key",
            models={"fast": "gpt-4o-mini", "strong": "gpt-4o", "embedding": "text-embedding-3-small"},
        ).model_dump(),
        headers=csrf_headers(admin),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]["ai"]
    assert data["enabled"] is True
    assert data["api_key_configured"] is True
    assert "sk-test" not in str(data)

    overview = admin.get("/api/admin/settings").json()["data"]
    assert overview["ai"]["ready"] is True


def test_provider_401_maps_to_auth_failed():
    import httpx

    from backend.app.services.ai_service import _raise_for_provider_response

    resp = httpx.Response(401, request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"))
    with pytest.raises(AppError) as err:
        _raise_for_provider_response(resp)
    assert err.value.code == "AI_AUTH_FAILED"


def test_complete_requires_feature(db, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    ps.update_ai(
        db,
        AiIn(
            enabled=False,
            api_key="sk-x",
            models={"fast": "gpt-4o-mini", "strong": "gpt-4o", "embedding": "text-embedding-3-small"},
        ),
    )
    db.commit()
    with pytest.raises(AppError) as err:
        ai_service.complete(db, ai_service.AiTask.TEST, system="s", user="u")
    assert err.value.code == "AI_DISABLED"


def test_estimate_cost_usd_from_tokens():
    cost = ai_service.estimate_cost_usd("gpt-4o-mini", 1_000_000, 1_000_000)
    assert cost == pytest.approx(0.15 + 0.60)
    assert ai_service.estimate_cost_usd("gpt-4o-mini", None, None) is None


def test_ai_base_url_blocks_private_hosts():
    from backend.app.services.ai_url_safety import assert_ai_base_url_safe

    with pytest.raises(AppError) as err:
        assert_ai_base_url_safe("http://127.0.0.1:8080/v1", provider="openai")
    assert err.value.code == "AI_BASE_URL_BLOCKED"

    with pytest.raises(AppError) as err2:
        assert_ai_base_url_safe("http://169.254.169.254/", provider="openai_compatible")
    assert err2.value.code == "AI_BASE_URL_BLOCKED"

    assert assert_ai_base_url_safe("https://api.openai.com/v1", provider="openai") == "https://api.openai.com/v1"


def test_admin_ai_rejects_private_base_url(api, make_user, engine, monkeypatch):
    monkeypatch.setattr("backend.app.core.config.settings.SECRET_KEY", "x" * 32)
    admin = make_user("ai-ssrf-admin@example.com")
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from backend.app.models import User

    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == "ai-ssrf-admin@example.com"))
        user.is_admin = True
        session.commit()

    resp = admin.put(
        "/api/admin/settings/ai",
        json={
            "enabled": True,
            "provider": "openai",
            "base_url": "http://127.0.0.1/v1",
            "api_key": "sk-test-key",
            "models": {"fast": "gpt-4o-mini", "strong": "gpt-4o", "embedding": "text-embedding-3-small"},
            "features": {
                "applications": True,
                "resume": True,
                "mock_interview": True,
                "profile_sync": True,
                "outreach": True,
            },
        },
        headers=csrf_headers(admin),
    )
    assert resp.status_code == 422
