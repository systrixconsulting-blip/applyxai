"""R0 — fail-closed gates for unauthorized external side effects."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.core.external_actions import (
    assert_destination_submit_allowed,
    assert_discovery_schedule_allowed,
    assert_signup_automation_allowed,
)
from backend.app.core.startup_validation import assert_production_runtime, configuration_health
from backend.app.services import browser_pool_service, job_signup_service


STRONG = "x" * 40
PRODUCTION_OK = dict(
    _env_file=None,
    APP_ENV="production",
    SECRET_KEY=STRONG,
    JWT_SECRET=STRONG,
    DATABASE_URL="postgresql+psycopg://u:p@db/applyxai",
    PAYMENT_PROVIDER="razorpay",
    SMTP_HOST="smtp.example.com",
    REDIS_URL="redis://redis:6379/0",
    RATE_LIMIT_STORAGE_URL="redis://redis:6379/1",
    PAYMENT_KEY_ID="rzp_live_x",
    PAYMENT_SECRET="s",
    PAYMENT_WEBHOOK_SECRET="w",
    WHATSAPP_BRIDGE_SECRET=STRONG,
    OUTREACH_AUTOMATION_ENABLED=True,
    CORS_ORIGINS="https://app.applyxai.com",
)


def test_defaults_server_career_automation_on_monetization_off(monkeypatch):
    """Owner product defaults: server apply/signup/discovery ON; monetization/workforce still gated."""
    for key in (
        "JOB_DISCOVERY_ENABLED",
        "DESTINATION_INTEGRATIONS_ENABLED",
        "PLAYWRIGHT_RUNTIME_ENABLED",
        "JOB_SIGNUP_AUTOMATION_ENABLED",
        "ALLOW_LIVE_EXTERNAL_ACTIONS",
        "BROWSER_WORKERS_ENABLED",
        "ENABLE_NAUKRI",
        "ENABLE_MONETIZATION_CHECKOUT_V2",
        "PAYMENT_DEV_INSTANT_CHECKOUT",
        "ENABLE_AI_WORKFORCE",
        "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED",
        "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED",
        "CAPTCHA_SOLVER_ENABLED",
    ):
        monkeypatch.delenv(key, raising=False)
    s = Settings(_env_file=None)
    assert s.JOB_DISCOVERY_ENABLED is True
    assert s.DESTINATION_INTEGRATIONS_ENABLED is True
    assert s.PLAYWRIGHT_RUNTIME_ENABLED is True
    assert s.JOB_SIGNUP_AUTOMATION_ENABLED is True
    assert s.ALLOW_LIVE_EXTERNAL_ACTIONS is True
    assert s.BROWSER_WORKERS_ENABLED is True
    assert s.ENABLE_NAUKRI is False
    assert s.ENABLE_MONETIZATION_CHECKOUT_V2 is False
    assert s.PAYMENT_DEV_INSTANT_CHECKOUT is False
    assert s.ENABLE_AI_WORKFORCE is False
    assert s.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED is False
    assert s.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED is False
    assert s.CAPTCHA_SOLVER_ENABLED is False


def test_production_rejects_live_flags_without_break_glass():
    with pytest.raises(ValidationError, match="ALLOW_LIVE_EXTERNAL_ACTIONS"):
        Settings(**PRODUCTION_OK, DESTINATION_INTEGRATIONS_ENABLED=True)
    with pytest.raises(ValidationError, match="ALLOW_LIVE_EXTERNAL_ACTIONS"):
        Settings(**PRODUCTION_OK, PLAYWRIGHT_RUNTIME_ENABLED=True)
    with pytest.raises(ValidationError, match="ALLOW_LIVE_EXTERNAL_ACTIONS"):
        Settings(**PRODUCTION_OK, JOB_SIGNUP_AUTOMATION_ENABLED=True)


def test_production_allows_live_flags_with_break_glass():
    s = Settings(
        **PRODUCTION_OK,
        ALLOW_LIVE_EXTERNAL_ACTIONS=True,
        DESTINATION_INTEGRATIONS_ENABLED=True,
        PLAYWRIGHT_RUNTIME_ENABLED=True,
    )
    assert s.ALLOW_LIVE_EXTERNAL_ACTIONS is True
    assert s.DESTINATION_INTEGRATIONS_ENABLED is True


def test_production_monetization_does_not_require_live_external_actions():
    """Form F / checkout must not share the career-automation break-glass flag."""
    s = Settings(
        **PRODUCTION_OK,
        ENABLE_MONETIZATION_CATALOGUE=True,
        ENABLE_MONETIZATION_CHECKOUT_V2=True,
        ALLOW_LIVE_EXTERNAL_ACTIONS=False,
        DESTINATION_INTEGRATIONS_ENABLED=False,
        PLAYWRIGHT_RUNTIME_ENABLED=False,
        JOB_SIGNUP_AUTOMATION_ENABLED=False,
    )
    assert s.ENABLE_MONETIZATION_CHECKOUT_V2 is True
    assert s.ALLOW_LIVE_EXTERNAL_ACTIONS is False


def test_payment_enablement_does_not_authorize_live_submit_or_signup(monkeypatch):
    """Regression: monetization-on config must leave destination/signup gates fail-closed."""
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "ENABLE_MONETIZATION_CHECKOUT_V2", True)
    monkeypatch.setattr(config_module.settings, "ENABLE_MONETIZATION_CATALOGUE", True)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    monkeypatch.setattr(config_module.settings, "DESTINATION_INTEGRATIONS_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "PLAYWRIGHT_RUNTIME_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "JOB_SIGNUP_AUTOMATION_ENABLED", False)
    with pytest.raises(AppError) as submit:
        assert_destination_submit_allowed()
    assert submit.value.code == "EXTERNAL_ACTION_DISABLED"
    with pytest.raises(AppError) as signup:
        assert_signup_automation_allowed()
    assert signup.value.code == "EXTERNAL_ACTION_DISABLED"
    with pytest.raises(AppError):
        browser_pool_service.allowlist_check("https://www.linkedin.com/jobs/view/1")
    with pytest.raises(AppError):
        browser_pool_service.allowlist_check("https://www.naukri.com/job-listings")


def test_submit_and_signup_gates_when_disabled(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "DESTINATION_INTEGRATIONS_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "PLAYWRIGHT_RUNTIME_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "JOB_SIGNUP_AUTOMATION_ENABLED", False)
    with pytest.raises(AppError) as submit:
        assert_destination_submit_allowed()
    assert submit.value.code == "EXTERNAL_ACTION_DISABLED"
    with pytest.raises(AppError) as signup:
        assert_signup_automation_allowed()
    assert signup.value.code == "EXTERNAL_ACTION_DISABLED"
    assert assert_discovery_schedule_allowed() is False


def test_browser_pool_blocks_boards_when_flags_off():
    with pytest.raises(AppError) as err:
        browser_pool_service.allowlist_check("https://www.linkedin.com/jobs/view/1")
    assert err.value.code == "DESTINATION_BLOCKED"
    with pytest.raises(AppError):
        browser_pool_service.allowlist_check("https://www.naukri.com/job-listings")
    with pytest.raises(AppError):
        browser_pool_service.allowlist_check("https://www.facebook.com/jobs")


def test_signup_enqueue_blocked_without_flag(db, monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "JOB_SIGNUP_AUTOMATION_ENABLED", False)
    agent = SimpleNamespace(id=uuid4())
    with pytest.raises(AppError) as err:
        job_signup_service.enqueue(db, agent, agent.id, "naukri")
    assert err.value.code == "EXTERNAL_ACTION_DISABLED"


def test_configuration_health_reports_live_submission_off(monkeypatch):
    from backend.app.core import config as config_module

    monkeypatch.setattr(config_module.settings, "DESTINATION_INTEGRATIONS_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "PLAYWRIGHT_RUNTIME_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    health = configuration_health()
    assert health["live_submission_enabled"] is False
    assert health["destination_integrations_enabled"] is False
    assert health["playwright_runtime_enabled"] is False


def test_production_runtime_refuses_live_without_break_glass(monkeypatch):
    from backend.app.core import config as config_module
    from backend.app.core import startup_validation

    monkeypatch.setattr(config_module.settings, "APP_ENV", "production")
    monkeypatch.setattr(config_module.settings, "DESTINATION_INTEGRATIONS_ENABLED", True)
    monkeypatch.setattr(config_module.settings, "PLAYWRIGHT_RUNTIME_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "JOB_SIGNUP_AUTOMATION_ENABLED", False)
    monkeypatch.setattr(config_module.settings, "ALLOW_LIVE_EXTERNAL_ACTIONS", False)
    monkeypatch.setattr(config_module.settings, "PAYMENT_DEV_INSTANT_CHECKOUT", False)
    monkeypatch.setattr(config_module.settings, "REDIS_URL", "redis://redis:6379/0")
    monkeypatch.setattr(config_module.settings, "SECRET_KEY", STRONG)
    monkeypatch.setattr(config_module.settings, "JWT_SECRET", STRONG)

    class _OkSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, *_a, **_k):
            return None

    monkeypatch.setattr(startup_validation, "SessionLocal", lambda: _OkSession())
    with pytest.raises(RuntimeError) as err:
        assert_production_runtime()
    assert "ALLOW_LIVE_EXTERNAL_ACTIONS" in str(err.value) or "live apply" in str(err.value).lower()
