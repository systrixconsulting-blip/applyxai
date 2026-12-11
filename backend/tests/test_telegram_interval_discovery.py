"""1.3.0 tiered due-batch discovery + Telegram channel JobSources."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models import Job, JobSource, TelegramChannelPost
from backend.app.services import job_discovery, telegram_service

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _flags(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", False)
    monkeypatch.setattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", False)
    monkeypatch.setattr(settings, "JOB_DISCOVERY_BATCH_SIZE", 50)
    job_discovery.reset_rate_limits()


def _tg_source(db, *, key="tg-jobs-india", channel="jobs_india", enabled=True):
    row = JobSource(
        key=key,
        name="Jobs India TG",
        access_method="telegram_channel",
        permission_status="operator_recorded",
        authorization_status="approved",
        robots_decision="allow",
        enabled=enabled,
        crawl_tier="normal",
        next_crawl_at=None,
        review_due_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        settings={"channel": channel, "chat_id": "-100123"},
        capabilities={"discover": True, "telegram": True},
    )
    db.add(row)
    db.flush()
    return row


def test_due_sources_respects_tier_and_next_crawl(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", True)
    hot = JobSource(
        key="feed-hot", name="hot", access_method="public_feed", permission_status="operator_recorded",
        authorization_status="approved", robots_decision="allow", enabled=True, crawl_tier="hot",
        next_crawl_at=None, settings={"feed_url": "https://jobs.example.com/feed.xml"},
        review_due_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    later = JobSource(
        key="feed-later", name="later", access_method="public_feed", permission_status="operator_recorded",
        authorization_status="approved", robots_decision="allow", enabled=True, crawl_tier="normal",
        next_crawl_at=NOW + timedelta(hours=5), settings={"feed_url": "https://jobs.example.com/b.xml"},
        review_due_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    paused = JobSource(
        key="feed-paused", name="paused", access_method="public_feed", permission_status="operator_recorded",
        authorization_status="approved", robots_decision="allow", enabled=True, crawl_tier="paused",
        next_crawl_at=None, settings={"feed_url": "https://jobs.example.com/c.xml"},
        review_due_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    db.add_all([hot, later, paused])
    db.flush()
    due = job_discovery.due_sources(db, now=NOW, limit=10)
    keys = {r.key for r in due}
    assert "feed-hot" in keys
    assert "feed-later" not in keys
    assert "feed-paused" not in keys


def test_schedule_next_crawl_and_yield_demote(db):
    row = _tg_source(db)
    row.crawl_tier = "hot"
    job_discovery.schedule_next_crawl(row, NOW)
    assert row.next_crawl_at is not None
    assert row.next_crawl_at > NOW
    from backend.app.models import JobDiscoveryRun

    run = JobDiscoveryRun(source_id=row.id, status="completed", idempotency_key="y1", jobs_discovered=0)
    job_discovery.apply_yield_heuristic(row, run)
    assert (row.settings or {}).get("zero_yield_streak") == 1
    for i in range(5):
        job_discovery.apply_yield_heuristic(row, run)
    assert row.crawl_tier in {"normal", "quiet"}


def test_telegram_post_to_listing_and_ingest(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", True)
    monkeypatch.setattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", True)
    source = _tg_source(db)
    post = TelegramChannelPost(
        job_source_id=source.id,
        telegram_message_id=42,
        chat_id="-100123",
        text="Hiring: Backend Engineer at Acme\nApply https://jobs.example.com/role-42\nhr@acme.com",
        raw_json={"message_id": 42},
        ingest_status="pending",
        posted_at=NOW,
    )
    db.add(post)
    db.flush()
    listing = telegram_service.post_to_listing(post, source)
    assert listing is not None
    assert listing["external_id"] == "tg-42"
    assert "jobs.example.com" in listing["job_url"]
    assert listing["published_contacts"]
    outcome = job_discovery.ingest_listing(db, source, listing, NOW)
    assert outcome == "discovered"
    job = db.scalar(select(Job).where(Job.platform == source.key, Job.external_id == "tg-42"))
    assert job is not None
    assert job.published_contacts


def test_force_scrape_fails_when_telegram_disconnected(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", True)
    monkeypatch.setattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", True)
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "")
    source = _tg_source(db)
    monkeypatch.setattr(
        "backend.app.services.telegram_user_client.is_user_connected",
        lambda: False,
    )
    run = job_discovery.run_source(db, source, idempotency_key="tg-force-empty", now=NOW, force=True)
    assert run.status == "failed"
    assert run.failure_category == "auth_required"
    assert "disconnected" in (run.error_message or "").lower()


def test_telegram_run_source_consumes_pending_posts(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", True)
    monkeypatch.setattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", True)
    source = _tg_source(db)
    db.add(
        TelegramChannelPost(
            job_source_id=source.id,
            telegram_message_id=7,
            chat_id="-100123",
            text="Job: QA Lead\nhttps://careers.example.com/qa\napply@example.com",
            raw_json={},
            ingest_status="pending",
        )
    )
    db.add(
        TelegramChannelPost(
            job_source_id=source.id,
            telegram_message_id=8,
            chat_id="-100123",
            text="Good morning team!",
            raw_json={},
            ingest_status="pending",
        )
    )
    db.flush()
    run = job_discovery.run_source(db, source, idempotency_key="tg-run-1", now=NOW)
    assert run.status == "completed"
    assert run.jobs_discovered >= 1
    posts = list(db.scalars(select(TelegramChannelPost).where(TelegramChannelPost.job_source_id == source.id)).all())
    statuses = {p.telegram_message_id: p.ingest_status for p in posts}
    assert statuses[7] in {"ingested", "duplicate", "updated"} or statuses[7] == "ingested"
    assert statuses[8] == "rejected"
    assert source.next_crawl_at is not None


def test_store_channel_post_requires_registered_source(db):
    source = _tg_source(db, enabled=False)
    stored = telegram_service.store_channel_post(
        db,
        {
            "message_id": 99,
            "date": int(NOW.timestamp()),
            "text": "Hiring https://jobs.example.com/x",
            "chat": {"id": -100123, "username": "jobs_india"},
        },
    )
    assert stored is not None
    assert stored.job_source_id == source.id
    ignored = telegram_service.store_channel_post(
        db,
        {
            "message_id": 100,
            "text": "x",
            "chat": {"id": -999, "username": "unknown_channel"},
        },
    )
    assert ignored is None


def test_scheduled_discover_fail_closed(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", False)
    _tg_source(db)
    assert job_discovery.scheduled_discover(db) == 0


def test_scheduled_discover_due_batch(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", True)
    monkeypatch.setattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", True)
    source = _tg_source(db)
    db.add(
        TelegramChannelPost(
            job_source_id=source.id,
            telegram_message_id=1,
            chat_id="-100123",
            text="Role: Dev\nhttps://jobs.example.com/dev",
            raw_json={},
            ingest_status="pending",
        )
    )
    db.flush()
    started = job_discovery.scheduled_discover(db)
    assert started >= 1
    assert source.next_crawl_at is not None


def test_register_telegram_and_public_source(db):
    row = job_discovery.register_telegram_channel(db, channel="@HiringNow", name="Hiring Now", crawl_tier="hot")
    assert row.key.startswith("tg-")
    assert row.access_method == "telegram_channel"
    assert row.crawl_tier == "hot"
    pub = job_discovery.public_source(row)
    assert pub["source_kind"] == "telegram_channel"
    assert pub["telegram_channel"] == "hiringnow"


def test_beat_discover_jobs_is_fifteen_minutes():
    from backend.app.worker import celery_app

    entry = celery_app.conf.beat_schedule["discover-jobs"]
    assert entry["schedule"] == 900.0
    assert "applyxai.telegram_channel_updates" in {e["task"] for e in celery_app.conf.beat_schedule.values()}


def test_crawl_status_payload_for_admin_ui(db):
    source = _tg_source(db)
    source.crawl_tier = "hot"
    source.next_crawl_at = NOW + timedelta(hours=2)
    source.run_lease_owner = ""
    payload = job_discovery.crawl_status_for(source, now=NOW)
    assert payload["crawl_status"] == "scheduled"
    assert payload["crawl_priority"] == 1
    assert payload["crawl_interval_hours"] == 3
    source.run_lease_owner = "lease-1"
    source.run_lease_expires_at = NOW + timedelta(seconds=60)
    crawling = job_discovery.crawl_status_for(source, now=NOW)
    assert crawling["crawl_status"] == "crawling"
    assert crawling["crawl_started_at"] is not None
    pub = job_discovery.public_source(source)
    assert pub["crawl_status"] == "crawling"
    assert pub["crawl_priority"] == 1
