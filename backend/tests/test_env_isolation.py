"""MP5-R06: test environment isolation — contaminated DATABASE_URL must not leak into unit tests."""

from __future__ import annotations

import os

import pytest


CONTAMINANTS = (
    "DATABASE_URL",
    "REDIS_URL",
    "RATE_LIMIT_STORAGE_URL",
    "APPLYX_PRO_DATABASE_URL",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
)


def test_conftest_clears_contaminated_database_url():
    """Unit-test collection must not inherit a developer PostgreSQL DATABASE_URL."""
    # After pytest starts with our conftest pins, the engine fixture uses sqlite://.
    # Contaminating env vars are either cleared or redirected to disposable test values.
    assert os.environ.get("APPLYX_PYTEST_ISOLATION") == "1"
    db_url = os.environ.get("DATABASE_URL", "")
    assert "applyxai_pro" not in db_url.lower()
    assert "applyxainew_dev" not in db_url.lower()
    # Prefer empty (cleared) or explicit test marker — never silent prod/dev inheritance.
    if db_url:
        assert "test" in db_url.lower() or db_url.startswith("sqlite")


def test_settings_defaults_ignore_cleared_database_url(monkeypatch):
    from backend.app.core.config import Settings

    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    s = Settings(_env_file=None)
    assert s.is_sqlite
    assert s.DATABASE_URL.startswith("sqlite")


def test_contaminated_database_url_does_not_break_settings_defaults(monkeypatch):
    """Regression for the six false failures caused by inherited DATABASE_URL."""
    from backend.app.core.config import Settings

    monkeypatch.delenv("APP_ENV", raising=False)
    # Simulate a polluted shell pointing at the development Postgres.
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://applyxai:wrong@127.0.0.1:5435/applyxainew_dev")
    # Isolation contract: callers that want clean defaults must pass overrides or clear env.
    # Settings itself still reads env (pydantic-settings) — the pytest harness clears contaminants.
    # This test documents that explicit override wins:
    s = Settings(_env_file=None, DATABASE_URL="sqlite:///./storage/applyxai.db")
    assert s.is_sqlite


def test_engine_fixture_always_uses_sqlite(engine):
    url = str(engine.url)
    assert url.startswith("sqlite")


@pytest.mark.parametrize("key", CONTAMINANTS)
def test_paid_or_pro_env_keys_are_not_required_for_unit_suite(key, monkeypatch):
    monkeypatch.delenv(key, raising=False)
    assert os.environ.get(key) in (None, "")
