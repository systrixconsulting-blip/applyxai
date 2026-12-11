"""Admin Telegram QR account + dialog sync (mocked Telethon)."""

from datetime import datetime, timezone

import pytest

from backend.app.core.config import settings
from backend.app.models import JobSource
from backend.app.services import job_discovery, telegram_user_client
from sqlalchemy import select


@pytest.fixture(autouse=True)
def _flags(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)
    monkeypatch.setattr(settings, "TELEGRAM_API_ID", 12345)
    monkeypatch.setattr(settings, "TELEGRAM_API_HASH", "hashhashhash")
    monkeypatch.setattr(settings, "TELEGRAM_AUTO_ENABLE_SYNCED_CHANNELS", False)
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", False)
    monkeypatch.setattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", False)
    # Reset runtime state between tests
    with telegram_user_client._lock:
        telegram_user_client._state.update(
            {
                "status": "disconnected",
                "qr_data_url": "",
                "qr_url": "",
                "error": "",
                "user": None,
                "connected_at": None,
                "last_sync_at": None,
                "last_sync": None,
            }
        )


def test_api_configured(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "TELEGRAM_API_ID", 0)
    monkeypatch.setattr(settings, "TELEGRAM_API_HASH", "")
    monkeypatch.setattr(settings, "STORAGE_DIR", str(tmp_path))
    # Fallback Desktop credentials keep QR usable without admin app registration.
    assert telegram_user_client.api_configured() is True
    assert telegram_user_client.resolve_api_credentials()[0] == telegram_user_client._FALLBACK_API_ID
    telegram_user_client.save_api_credentials(99, "abcabcabc")
    assert telegram_user_client.resolve_api_credentials() == (99, "abcabcabc")
    monkeypatch.setattr(settings, "TELEGRAM_API_ID", 12345)
    monkeypatch.setattr(settings, "TELEGRAM_API_HASH", "envhashenv")
    assert telegram_user_client.resolve_api_credentials() == (12345, "envhashenv")


def test_sync_dialogs_creates_job_sources(db, monkeypatch):
    monkeypatch.setattr(
        telegram_user_client,
        "list_joined_dialogs",
        lambda: [
            {"chat_id": "-1001", "title": "Jobs India", "username": "jobs_india", "kind": "channel"},
            {"chat_id": "-1002", "title": "Hiring Group", "username": "", "kind": "supergroup"},
        ],
    )
    with telegram_user_client._lock:
        telegram_user_client._state["status"] = "connected"
        telegram_user_client._state["user"] = {"id": 1, "username": "admin", "first_name": "A", "phone": ""}

    summary = telegram_user_client.sync_dialogs_to_sources(db)
    db.commit()
    assert summary["created"] == 2
    rows = list(db.scalars(select(JobSource).where(JobSource.access_method == "telegram_channel")).all())
    assert len(rows) >= 2
    assert all(r.authorization_status == "approved" for r in rows)
    assert all(r.enabled is True for r in rows)
    assert summary.get("enabled", 0) >= 2
    # Second sync is idempotent
    summary2 = telegram_user_client.sync_dialogs_to_sources(db)
    assert summary2["created"] == 0


def test_sync_picks_up_future_join(db, monkeypatch):
    calls = {"n": 0}

    def dialogs():
        calls["n"] += 1
        base = [{"chat_id": "-1001", "title": "Jobs India", "username": "jobs_india", "kind": "channel"}]
        if calls["n"] >= 2:
            base.append({"chat_id": "-1009", "title": "New Jobs", "username": "new_jobs", "kind": "channel"})
        return base

    monkeypatch.setattr(telegram_user_client, "list_joined_dialogs", dialogs)
    with telegram_user_client._lock:
        telegram_user_client._state["status"] = "connected"

    telegram_user_client.sync_dialogs_to_sources(db)
    db.commit()
    keys1 = {r.key for r in db.scalars(select(JobSource).where(JobSource.access_method == "telegram_channel")).all()}
    telegram_user_client.sync_dialogs_to_sources(db)
    db.commit()
    keys2 = {r.key for r in db.scalars(select(JobSource).where(JobSource.access_method == "telegram_channel")).all()}
    assert len(keys2) == len(keys1) + 1
    assert job_discovery.telegram_source_key("new_jobs") in keys2
