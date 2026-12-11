"""Candidate job brief (the exact job requirement posting) and the agent-run searches against it."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class JobBrief(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_briefs"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    # draft -> submitted -> (clarification) -> verified. Any edit sends it back to draft.
    status: Mapped[str] = mapped_column(String(24), default="draft", server_default="draft", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    questions_confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    role_titles: Mapped[list] = mapped_column(JSONType, default=list)
    must_have_skills: Mapped[list] = mapped_column(JSONType, default=list)
    nice_to_have_skills: Mapped[list] = mapped_column(JSONType, default=list)
    locations: Mapped[list] = mapped_column(JSONType, default=list)
    work_settings: Mapped[list] = mapped_column(JSONType, default=list)
    job_types: Mapped[list] = mapped_column(JSONType, default=list)
    experience_levels: Mapped[list] = mapped_column(JSONType, default=list)
    industries: Mapped[list] = mapped_column(JSONType, default=list)
    companies_include: Mapped[list] = mapped_column(JSONType, default=list)
    companies_exclude: Mapped[list] = mapped_column(JSONType, default=list)
    sources: Mapped[list] = mapped_column(JSONType, default=list)
    experience_min: Mapped[int | None] = mapped_column(Integer)
    experience_max: Mapped[int | None] = mapped_column(Integer)
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str] = mapped_column(String(8), default="INR", server_default="INR")
    notice_period_days: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")

    # Standing consent. Bound to one brief version; any edit to the brief clears it.
    auto_apply_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    min_score: Mapped[int] = mapped_column(Integer, default=75, server_default="75")
    daily_cap: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    consent_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    consent_version: Mapped[int | None] = mapped_column(Integer)
    consented_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    consent_revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    agent_paused: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    submitted_version: Mapped[int | None] = mapped_column(Integer)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    verified_version: Mapped[int | None] = mapped_column(Integer)
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    review_note: Mapped[str] = mapped_column(String(1000), default="", server_default="")
    last_search_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    history: Mapped[list] = mapped_column(JSONType, default=list)


class JobSearchRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_search_runs"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    brief_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_briefs.id", ondelete="CASCADE"), index=True)
    brief_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(24), default="completed", server_default="completed")
    auto_apply: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    sources: Mapped[list] = mapped_column(JSONType, default=list)
    scanned: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    jobs_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    companies_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    source_stats: Mapped[list] = mapped_column(JSONType, default=list)
    matched: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    prepared: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    applied: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    skipped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    desktop_run_id: Mapped[uuid.UUID | None] = mapped_column()
    results: Mapped[list] = mapped_column(JSONType, default=list)
    notes: Mapped[list] = mapped_column(JSONType, default=list)


class CandidateJobDismissal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An agent took this job off a candidate's list: not relevant to what they asked for."""

    __tablename__ = "candidate_job_dismissals"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_candidate_job_dismissal"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(String(255), default="", server_default="")
