"""Durable server-side career automation workflows (post brief-verify orchestrator)."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class CareerWorkflow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "career_workflows"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False,
    )
    brief_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("job_briefs.id", ondelete="SET NULL"), nullable=True,
    )
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    daily_cap: Mapped[int] = mapped_column(Integer, default=100)
    applied_count: Mapped[int] = mapped_column(Integer, default=0)
    paused: Mapped[bool] = mapped_column(Boolean, default=False)
    started_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )
    last_error: Mapped[str] = mapped_column(String(500), default="")
    meta: Mapped[dict] = mapped_column(JSONType, default=dict)


class CareerWorkflowStep(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "career_workflow_steps"

    workflow_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("career_workflows.id", ondelete="CASCADE"), index=True, nullable=False,
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True,
    )
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    seq: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(String(500), default="")
    signup_job_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    preparation_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    execution_request_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    mail_log_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    detail: Mapped[dict] = mapped_column(JSONType, default=dict)
