import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings

STRONG = "x" * 40


def test_development_defaults_need_no_environment(monkeypatch):
    # Isolate from shell/CI APP_ENV pollution (e.g. APP_ENV=test left by a prior pytest run).
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    s = Settings(_env_file=None)
    assert s.APP_ENV == "development"
    assert s.is_sqlite
    assert "http://localhost:5173" in s.cors_origins


def test_env_example_works_as_a_dev_env_file(monkeypatch):
    '''Copying .env.example to .env unchanged must give a working development setup.'''
    from backend.app.core.config import PROJECT_ROOT

    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    s = Settings(_env_file=PROJECT_ROOT / ".env.example")
    assert s.APP_ENV == "development"
    assert s.DATABASE_URL.startswith("sqlite:///") and s.DATABASE_URL.endswith("storage/applyxai.db")
    assert s.PAYMENT_PROVIDER == "null"
    assert s.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_production_rejects_missing_secrets_and_sqlite():
    with pytest.raises(ValidationError) as err:
        Settings(_env_file=None, APP_ENV="production")
    message = str(err.value)
    assert "SECRET_KEY" in message and "JWT_SECRET" in message and "PostgreSQL" in message


PRODUCTION_OK = dict(
    _env_file=None, APP_ENV="production", SECRET_KEY=STRONG, JWT_SECRET=STRONG,
    DATABASE_URL="postgresql+psycopg://u:p@db/applyxai", PAYMENT_PROVIDER="razorpay",
    SMTP_HOST="smtp.example.com", REDIS_URL="redis://redis:6379/0",
    RATE_LIMIT_STORAGE_URL="redis://redis:6379/1",
    PAYMENT_KEY_ID="rzp_live_x", PAYMENT_SECRET="s", PAYMENT_WEBHOOK_SECRET="w",
    WHATSAPP_BRIDGE_SECRET=STRONG, OUTREACH_AUTOMATION_ENABLED=True,
)


@pytest.mark.parametrize("override, expected", [
    ({"ENABLE_MONETIZATION_CHECKOUT_V2": True, "ALLOW_LIVE_EXTERNAL_ACTIONS": True, "PAYMENT_PROVIDER": "null"}, "PAYMENT_PROVIDER"),
    ({"PAYMENT_WEBHOOK_SECRET": ""}, "PAYMENT_WEBHOOK_SECRET"),
    ({"COOKIE_SECURE": False}, "COOKIE_SECURE"),
    ({"RATE_LIMIT_STORAGE_URL": "memory://"}, "RATE_LIMIT_STORAGE_URL"),
    ({"REDIS_URL": ""}, "REDIS_URL"),
])
def test_production_rejects_unsafe_settings(override, expected):
    with pytest.raises(ValidationError, match=expected):
        Settings(**{**PRODUCTION_OK, **override})


def test_valid_production_configuration():
    s = Settings(**PRODUCTION_OK, CORS_ORIGINS="https://app.applyxai.com , https://applyxai.com")
    assert s.cors_origins == ["https://app.applyxai.com", "https://applyxai.com"]
    assert s.cookie_secure is True


def test_production_allows_null_payments_when_monetization_off():
    """Form F deferred: boot production with checkout/catalogue flags off and PAYMENT_PROVIDER=null."""
    s = Settings(
        **{
            **PRODUCTION_OK,
            "PAYMENT_PROVIDER": "null",
            "PAYMENT_KEY_ID": "",
            "PAYMENT_SECRET": "",
            "PAYMENT_WEBHOOK_SECRET": "",
            "ENABLE_MONETIZATION_CATALOGUE": False,
            "ENABLE_MONETIZATION_CHECKOUT_V2": False,
            "CORS_ORIGINS": "https://app.applyxai.com",
        }
    )
    assert s.PAYMENT_PROVIDER == "null"
    assert s.ENABLE_MONETIZATION_CHECKOUT_V2 is False


def test_cookies_are_not_secure_in_development(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert Settings(_env_file=None).cookie_secure is False


def test_app_version_defaults_to_repo_version_file(monkeypatch):
    """Authoritative product version is repo-root VERSION; Settings must not hardcode 0.1.0."""
    from backend.app.core.config import PROJECT_ROOT, _product_version_from_file

    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    file_version = (PROJECT_ROOT / "VERSION").read_text(encoding="utf-8").strip().splitlines()[0].strip()
    assert file_version == "1.2.27"
    assert _product_version_from_file() == file_version
    s = Settings(_env_file=None)
    assert s.APP_VERSION == file_version
    assert s.AGENT_LATEST_VERSION == file_version


def test_app_version_env_override_still_works(monkeypatch):
    monkeypatch.setenv("APP_VERSION", "9.9.9-test")
    s = Settings(_env_file=None)
    assert s.APP_VERSION == "9.9.9-test"
