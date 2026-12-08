"""MP-S5 hybrid AI workforce registry and durable orchestration entities (additive)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class AiWorker(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Stable logical worker definition. Exactly eleven rows are seeded; startup must not duplicate."""

    __tablename__ = "ai_workers"
    __table_args__ = (UniqueConstraint("worker_key", name="uq_ai_workers_worker_key"),)

    worker_key: Mapped[str] = mapped_column(String(64), index=True)
    display_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    role_summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    config_version: Mapped[str] = mapped_column(String(32), default="1", server_default="1")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    # interview coaching stays outside this registry by design
    allowed_tools: Mapped[list] = mapped_column(JSONType, default=list)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, server_default="60")
    max_retries: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class AiWorkflow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_workflows"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="created", server_default="created", index=True)
    goal_summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    plan_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    config_version: Mapped[str] = mapped_column(String(32), default="1", server_default="1")
    paused: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_tasks"
    __table_args__ = (
        UniqueConstraint("workflow_id", "idempotency_key", name="uq_ai_tasks_workflow_idempotency"),
    )

    workflow_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_workflows.id", ondelete="CASCADE"), index=True)
    worker_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_workers.id", ondelete="RESTRICT"), index=True)
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # CREATED | QUEUED | RUNNING | COMPLETED | FAILED | WAITING_APPROVAL | WAITING_USER | BLOCKED | CANCELLED
    status: Mapped[str] = mapped_column(String(32), default="CREATED", server_default="CREATED", index=True)
    task_type: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), default="", server_default="")
    input_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    output_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    error_code: Mapped[str] = mapped_column(String(64), default="", server_default="")
    error_summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    lease_owner: Mapped[str] = mapped_column(String(64), default="", server_default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiTaskDependency(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_task_dependencies"
    __table_args__ = (
        UniqueConstraint("task_id", "depends_on_task_id", name="uq_ai_task_dependencies_edge"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_tasks.id", ondelete="CASCADE"), index=True)
    depends_on_task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_tasks.id", ondelete="CASCADE"), index=True)


class AiTaskAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_task_attempts"

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_tasks.id", ondelete="CASCADE"), index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    status: Mapped[str] = mapped_column(String(32), default="RUNNING", server_default="RUNNING", index=True)
    worker_key: Mapped[str] = mapped_column(String(64), default="", server_default="")
    detail_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    error_summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiAuditEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_audit_events"

    candidate_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_tasks.id", ondelete="SET NULL"), index=True)
    actor_type: Mapped[str] = mapped_column(String(32), default="system", server_default="system")
    event_type: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    # Never store secrets, OTPs, passwords, or session tokens here.
    detail_json: Mapped[dict] = mapped_column(JSONType, default=dict)
