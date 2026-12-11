"""Discovery sources, runs, and candidate matches. Jobs stay in the shared jobs catalogue."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class JobSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_sources"

    key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    access_method: Mapped[str] = mapped_column(String(64), default="")
    permission_status: Mapped[str] = mapped_column(String(32), default="unsupported")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    capabilities: Mapped[dict] = mapped_column(JSONType, default=dict)
    settings: Mapped[dict] = mapped_column(JSONType, default=dict)
    secret_ciphertext: Mapped[str] = mapped_column(Text, default="", server_default="")
    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, default=30, server_default="30")
    last_success_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_failure_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_error: Mapped[str] = mapped_column(String(255), default="", server_default="")
    discovered_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    failure_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    rate_limit_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    authorization_status: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending")
    permission_basis: Mapped[str] = mapped_column(String(500), default="", server_default="")
    terms_reference: Mapped[str] = mapped_column(String(500), default="", server_default="")
    authorized_url: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_due_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    suspension_reason: Mapped[str] = mapped_column(String(255), default="", server_default="")
    robots_decision: Mapped[str] = mapped_column(String(32), default="unchecked", server_default="unchecked")
    robots_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_fetch_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    run_lease_owner: Mapped[str] = mapped_column(String(80), default="", server_default="")
    run_lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # 1.3.0 tiered interval discovery
    crawl_tier: Mapped[str] = mapped_column(String(16), default="normal", server_default="normal", index=True)
    next_crawl_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    last_yield_score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class TelegramChannelPost(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Bot API channel_post staging before discovery ingest."""

    __tablename__ = "telegram_channel_posts"
    __table_args__ = (UniqueConstraint("chat_id", "telegram_message_id", name="uq_telegram_channel_posts_chat_msg"),)

    job_source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_sources.id", ondelete="CASCADE"), index=True)
    telegram_message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    chat_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    posted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    text: Mapped[str] = mapped_column(Text, default="", server_default="")
    raw_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ingest_status: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending", index=True)


class JobDiscoveryRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_discovery_runs"

    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_sources.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    jobs_discovered: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_updated: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_rejected: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    duplicates: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    expired: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    companies_created: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    failure_category: Mapped[str] = mapped_column(String(64), default="", server_default="")
    error_message: Mapped[str] = mapped_column(String(255), default="", server_default="")


class JobMatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_matches"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_job_matches_user_job"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    matched_skills: Mapped[list] = mapped_column(JSONType, default=list)
    missing_skills: Mapped[list] = mapped_column(JSONType, default=list)
    experience_compatibility: Mapped[str] = mapped_column(String(32), default="unknown")
    location_compatibility: Mapped[str] = mapped_column(String(32), default="unknown")
    education_compatibility: Mapped[str] = mapped_column(String(32), default="unknown")
    explanation: Mapped[str] = mapped_column(Text, default="")
    engine_version: Mapped[str] = mapped_column(String(32), default="baseline-1")
    matched_at: Mapped[datetime] = mapped_column(UTCDateTime())
    detail: Mapped[dict] = mapped_column(JSONType, default=dict)


class JobFieldChange(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_field_changes"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    source_key: Mapped[str] = mapped_column(String(64), default="")
    field_name: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(32))
    previous_value: Mapped[str] = mapped_column(Text, default="")
    incoming_value: Mapped[str] = mapped_column(Text, default="")
