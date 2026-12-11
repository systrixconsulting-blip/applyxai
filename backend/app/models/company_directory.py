"""Admin company directory — web-sourced HR contacts and job links."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UTCDateTime


class CompanyDirectoryProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "company_directory_profiles"

    company_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), default="")
    website: Mapped[str] = mapped_column(String(512), default="")
    location: Mapped[str] = mapped_column(String(255), default="")
    industry: Mapped[str] = mapped_column(String(255), default="")
    about: Mapped[str] = mapped_column(Text, default="")
    logo_url: Mapped[str] = mapped_column(String(512), default="")
    status: Mapped[str] = mapped_column(String(32), default="idle", index=True)
    contacts: Mapped[list] = mapped_column(JSONType, default=list)
    job_links: Mapped[list] = mapped_column(JSONType, default=list)
    source_pages: Mapped[list] = mapped_column(JSONType, default=list)
    # Structured firmographics / locations / careers / ATS extracted while profiling.
    intelligence: Mapped[dict] = mapped_column(JSONType, default=dict)
    last_enriched_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    error_message: Mapped[str] = mapped_column(Text, default="")


class CompanyMapsScrapeJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin Google Maps–oriented company discovery job (Firecrawl-backed)."""

    __tablename__ = "company_maps_scrape_jobs"

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    industry: Mapped[str] = mapped_column(String(190), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    state: Mapped[str] = mapped_column(String(120), default="")
    country: Mapped[str] = mapped_column(String(120), default="")
    limit: Mapped[int] = mapped_column(Integer, default=100)
    attestation: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    stats: Mapped[dict] = mapped_column(JSONType, default=dict)
    error_message: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
