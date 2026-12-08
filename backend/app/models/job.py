import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin, utcnow


class Job(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """
    Shared catalogue of postings, one row per (platform, external_id). Users never list
    this table directly: user-facing queries always join through their own applications.
    """

    __tablename__ = "jobs"

    external_id: Mapped[str] = mapped_column(String(64), index=True)
    platform: Mapped[str] = mapped_column(String(32), default="linkedin", index=True)
    title: Mapped[str] = mapped_column(String(500), index=True)
    company: Mapped[str] = mapped_column(String(255), default="", index=True)
    location: Mapped[str] = mapped_column(String(255), default="")
    job_url: Mapped[str] = mapped_column(String(1024), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    # Name, email, or phone the posting itself published. Not the applicant.
    published_contacts: Mapped[list] = mapped_column(JSONType, default=list)
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    employment_type: Mapped[str] = mapped_column(String(32), default="")
    work_setting: Mapped[str] = mapped_column(String(32), default="")
    experience_level: Mapped[str] = mapped_column(String(32), default="")
    discovered_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, index=True)
    # Catalogue lifecycle. Existing desktop-ingested rows stay active.
    listing_status: Mapped[str] = mapped_column(String(32), default="active", server_default="active", index=True)
    canonical_job_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    country: Mapped[str] = mapped_column(String(80), default="", server_default="")
    city: Mapped[str] = mapped_column(String(120), default="", server_default="")
    employer_website: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    application_url: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    responsibilities: Mapped[str] = mapped_column(Text, default="", server_default="")
    required_skills: Mapped[list] = mapped_column(JSONType, default=list)
    preferred_skills: Mapped[list] = mapped_column(JSONType, default=list)
    experience_min: Mapped[int | None] = mapped_column(Integer)
    experience_max: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str] = mapped_column(String(8), default="", server_default="")
    salary_period: Mapped[str] = mapped_column(String(16), default="", server_default="")
    education: Mapped[str] = mapped_column(String(255), default="", server_default="")
    industry: Mapped[str] = mapped_column(String(120), default="", server_default="")
    posted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_refreshed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    completeness: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified", server_default="unverified")
    company_key: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    title_key: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    jd_status: Mapped[str] = mapped_column(String(16), default="", server_default="")
    jd_source: Mapped[str] = mapped_column(String(16), default="", server_default="")
    jd_error: Mapped[str] = mapped_column(String(255), default="", server_default="")
    jd_captured_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    __table_args__ = (UniqueConstraint("platform", "external_id"),)
