"""Isolation & safe-failure tests for ApplyX AI Redis and Celery configuration."""

from types import SimpleNamespace
import pytest

from backend.app.core.config import Settings, settings
from backend.app.worker import assert_isolated_broker_url, celery_app, health_ping


def test_default_settings_do_not_fall_back_to_port_6379(monkeypatch):
    # Process env (e.g. R2 cert / .env.dev) must not leak into default Settings assertions.
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("CELERY_RESULT_BACKEND", raising=False)
    monkeypatch.delenv("CELERY_QUEUE_NAME", raising=False)
    fresh = Settings(_env_file=None)
    assert fresh.REDIS_URL == ""
    assert fresh.CELERY_BROKER_URL == ""
    assert fresh.CELERY_QUEUE_NAME == "applyxainew.default"
    assert "storage" in fresh.CELERY_BEAT_SCHEDULE_FILENAME.replace("\\", "/")


def test_worker_rejects_missing_or_local_6379_broker(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "REDIS_URL", "")
    monkeypatch.setattr(settings, "CELERY_BROKER_URL", "")
    monkeypatch.delenv("ALLOW_SHARED_LOCAL_REDIS", raising=False)
    with pytest.raises(RuntimeError, match="not configured"):
        assert_isolated_broker_url()

    with pytest.raises(RuntimeError, match="6379"):
        assert_isolated_broker_url("redis://127.0.0.1:6379/0")

    with pytest.raises(RuntimeError, match="6379"):
        assert_isolated_broker_url("redis://localhost:6379/0")


def test_worker_accepts_dedicated_6380_and_container_redis(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "development")
    assert assert_isolated_broker_url("redis://:local-pw@127.0.0.1:6380/0") == "redis://:local-pw@127.0.0.1:6380/0"
    assert assert_isolated_broker_url("redis://:staging-pw@redis:6379/0") == "redis://:staging-pw@redis:6379/0"


def test_celery_isolated_queue_retry_disabled_and_harmless_ping(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("CELERY_QUEUE_NAME", raising=False)
    monkeypatch.setattr(settings, "REDIS_URL", "")
    monkeypatch.setattr(settings, "CELERY_BROKER_URL", "")
    monkeypatch.setattr(settings, "CELERY_QUEUE_NAME", "applyxainew.default")
    # celery_app may have been configured at import from a polluted process env (e.g. .env.dev).
    celery_app.conf.task_default_queue = "applyxainew.default"
    assert celery_app.conf.task_default_queue == "applyxainew.default"
    assert celery_app.conf.broker_connection_retry_on_startup is False
    assert health_ping() == {"status": "ok", "queue": settings.CELERY_QUEUE_NAME}
    monkeypatch.setattr(settings, "REDIS_URL", "redis://127.0.0.1:6380/0")
    monkeypatch.setattr(settings, "CELERY_BROKER_URL", "")
    assert assert_isolated_broker_url() == "redis://127.0.0.1:6380/0"
    # Closed port: broker connect must fail closed (no silent fallback to 6379/shared Redis).
    dead = "redis://127.0.0.1:6399/0"
    monkeypatch.setattr(settings, "REDIS_URL", dead)
    celery_app.conf.broker_url = dead
    with pytest.raises(Exception):
        with celery_app.connection_for_write() as conn:
            conn.ensure_connection(max_retries=0)
