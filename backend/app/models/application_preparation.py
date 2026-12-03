"""Candidate application preparation. This is not an employer submission."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class ApplicationPreparation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_preparations"
    __table_args__ = (
        Index(
            "uq_application_preparations_active_job",
            "user_id",
            "job_id",
            unique=True,
            sqlite_where=text("status NOT IN ('cancelled', 'rejected')"),
            postgresql_where=text("status NOT IN ('cancelled', 'rejected')"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    institute_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institutes.id", ondelete="SET NULL"), index=True)
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    status: Mapped[str] = mapped_column(String(40), default="draft", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    validation_status: Mapped[str] = mapped_column(String(32), default="not_started", server_default="not_started")
    candidate_approval_status: Mapped[str] = mapped_column(String(32), default="none", server_default="none")
    agent_approval_status: Mapped[str] = mapped_column(String(32), default="none", server_default="none")
    source_resume_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"))
    assessment: Mapped[dict] = mapped_column(JSONType, default=dict)
    package: Mapped[dict] = mapped_column(JSONType, default=dict)
    answers: Mapped[list] = mapped_column(JSONType, default=list)
    customized_resume: Mapped[dict] = mapped_column(JSONType, default=dict)


class ApplicationPreparationEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_preparation_events"

    preparation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_preparations.id", ondelete="CASCADE"), index=True
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(64))
    from_status: Mapped[str] = mapped_column(String(40), default="")
    to_status: Mapped[str] = mapped_column(String(40), default="")
    detail: Mapped[dict] = mapped_column(JSONType, default=dict)
    internal: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class ApplicationPreparationVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_preparation_versions"
    __table_args__ = (
        Index("uq_preparation_version", "preparation_id", "version", unique=True),
    )

    preparation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_preparations.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)
    package: Mapped[dict] = mapped_column(JSONType, default=dict)
    resume_text: Mapped[str] = mapped_column(Text, default="")
    questions: Mapped[list] = mapped_column(JSONType, default=list)
    provider: Mapped[str] = mapped_column(String(32), default="manual")
    ai_live: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class ApplicationPreparationApproval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_preparation_approvals"
    __table_args__ = (
        Index(
            "uq_preparation_approval_current",
            "preparation_id",
            "version",
            "role",
            unique=True,
            sqlite_where=text("withdrawn_at IS NULL"),
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
    )

    preparation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_preparations.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))
    actor_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    consent_text: Mapped[str] = mapped_column(Text, default="")
    withdrawn_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
