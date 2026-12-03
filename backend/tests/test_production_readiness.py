"""Phase 15 fail-closed configuration and encryption key ring."""

import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings, settings
from backend.app.core.startup_validation import configuration_health
from backend.app.services import platform_settings_service as secrets_service


def _production(**overrides):
    values = dict(
        APP_ENV="production",
        SECRET_KEY="a" * 32,
        JWT_SECRET="b" * 32,
        DATABASE_URL="postgresql+psycopg://applyxai@127.0.0.1:5433/disposable",
        PAYMENT_PROVIDER="razorpay",
        PAYMENT_KEY_ID="phase15",
        PAYMENT_SECRET="phase15",
        PAYMENT_WEBHOOK_SECRET="phase15",
        CORS_ORIGINS="https://app.example.test",
        REDIS_URL="redis://127.0.0.1:6379/0",
        RATE_LIMIT_STORAGE_URL="redis://127.0.0.1:6379/1",
        DATABASE_ECHO=False,
    )
    values.update(overrides)
    return Settings(**values)


def test_production_accepts_explicit_secure_config():
    configured = _production()
    assert configured.is_sqlite is False
    assert configured.cookie_secure is True


def test_production_rejects_sqlite_wildcard_cors_and_missing_redis():
    with pytest.raises(ValidationError):
        _production(DATABASE_URL="sqlite:///storage/applyxai.db")
    with pytest.raises(ValidationError):
        _production(CORS_ORIGINS="*")
    with pytest.raises(ValidationError):
        _production(REDIS_URL="")


def test_diagnostics_hide_secrets():
    health = configuration_health()
    assert health["live_submission_enabled"] is False
    assert health["job_discovery_enabled"] is False
    assert health["browser_workers_enabled"] is False
    assert health["tenant_enforcement"] is False
    assert health["playwright_runtime_enabled"] is False
    assert health["destination_integrations_enabled"] is False
    assert health["malware_scanning_operational"] is False
    blob = str(health)
    assert "phase15" not in blob
    assert settings.SECRET_KEY not in blob


def test_encryption_round_trip_rotation_and_rejection(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "c" * 32)
    monkeypatch.setattr(settings, "FERNET_PREVIOUS_SECRETS", "")
    token = secrets_service.encrypt_secret("candidate-scoped-value")
    assert secrets_service.decrypt_secret(token) == "candidate-scoped-value"
    monkeypatch.setattr(settings, "SECRET_KEY", "d" * 32)
    assert secrets_service.decrypt_secret(token) == ""
    monkeypatch.setattr(settings, "FERNET_PREVIOUS_SECRETS", "c" * 32)
    assert secrets_service.decrypt_secret(token) == "candidate-scoped-value"
    assert secrets_service.decrypt_secret("not-valid-ciphertext") == ""
    fresh = secrets_service.encrypt_secret("new-value")
    assert fresh != token
