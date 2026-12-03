"""Central browser executions. These are not desktop automation runs.

Desktop applies stay on ``automation_jobs`` and the candidate's own agent.
This queue is claimed by central workers. Workers do not run unless
``BROWSER_WORKERS_ENABLED`` is true, and they do not open job websites.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin, str_enum


class BrowserExecutionStatus(str, enum.Enum):
    QUEUED = "queued"
    SCHEDULED = "scheduled"
    STARTING = "starting"
    RUNNING = "running"
    WAITING_FOR_HUMAN = "waiting_for_human"
    RETRYING = "retrying"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class BrowserWorkerState(str, enum.Enum):
    ACTIVE = "active"
    DRAINING = "draining"
    OFFLINE = "offline"


class BrowserExecution(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "browser_executions"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    institute_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institutes.id", ondelete="SET NULL"), index=True)
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    execution_type: Mapped[str] = mapped_column(String(64), default="authorized_workflow")
    status: Mapped[BrowserExecutionStatus] = mapped_column(
        str_enum(BrowserExecutionStatus, "browser_execution_status"),
        default=BrowserExecutionStatus.QUEUED,
        index=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    failure_category: Mapped[str] = mapped_column(String(64), default="")
    failure_retryable: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    lease_owner: Mapped[str] = mapped_column(String(64), default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=300, server_default="300")
    scheduled_for: Mapped[datetime | None] = mapped_column(UTCDateTime())
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    result_ref: Mapped[str] = mapped_column(String(120), default="")
    outcome_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    external_submitted: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    context_id: Mapped[str] = mapped_column(String(64), default="")
    source_key: Mapped[str] = mapped_column(String(64), default="general")

    __table_args__ = (
        Index("ix_browser_executions_claim", "status", "lease_expires_at"),
    )


class BrowserWorker(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "browser_workers"

    name: Mapped[str] = mapped_column(String(64), unique=True)
    state: Mapped[BrowserWorkerState] = mapped_column(
        str_enum(BrowserWorkerState, "browser_worker_state"),
        default=BrowserWorkerState.ACTIVE,
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    max_concurrent: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    current_load: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    process_id: Mapped[int | None] = mapped_column(Integer)
    runtime_engine: Mapped[str] = mapped_column(String(32), default="")
    runtime_version: Mapped[str] = mapped_column(String(32), default="")
    browser_version: Mapped[str] = mapped_column(String(64), default="")
    failure_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    crashed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class BrowserExecutionEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "browser_execution_events"

    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("browser_executions.id", ondelete="CASCADE"), index=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(64))
    from_status: Mapped[str] = mapped_column(String(32), default="")
    to_status: Mapped[str] = mapped_column(String(32), default="")
    message: Mapped[str] = mapped_column(Text, default="")


class BrowserCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Ciphertext only. The API never selects this column into a response."""

    __tablename__ = "browser_credentials"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(64))
    ciphertext: Mapped[str] = mapped_column(Text)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class BrowserConsent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "browser_consents"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    granted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class BrowserIntervention(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "browser_interventions"

    execution_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("browser_executions.id", ondelete="CASCADE"), index=True,
    )
    reason_code: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="open")
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
