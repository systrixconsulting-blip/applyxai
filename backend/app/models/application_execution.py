"""Authorized application execution. This is not an automatic employer submission."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin

AUTH_STATUSES = (
    "awaiting_candidate_authorization",
    "authorized",
    "revoked",
    "expired",
    "consumed",
)
REQUEST_STATUSES = (
    "awaiting_authorization",
    "authorized",
    "queued",
    "claimed",
    "browser_starting",
    "context_created",
    "navigating",
    "executing",
    "resuming",
    "preflight",
    "running",
    "human_intervention_required",
    "submission_pending_confirmation",
    "submitted",
    "submission_failed",
    "cancelled",
    "expired",
    "blocked",
    "outcome_uncertain",
    "worker_lost",
)
ACTIVE_REQUESTS = (
    "awaiting_authorization",
    "authorized",
    "queued",
    "claimed",
    "browser_starting",
    "context_created",
    "navigating",
    "executing",
    "resuming",
    "preflight",
    "running",
    "human_intervention_required",
    "submission_pending_confirmation",
)
DESTINATION_CAPABILITIES = (
    "supported_api",
    "authorized_browser",
    "human_assisted",
    "unsupported",
    "blocked",
)
INTEGRATION_METHODS = (
    "official_api",
    "employer_api",
    "authorized_portal",
    "oauth",
    "authorized_browser",
    "local_mock",
)
PERMISSION_STATUSES = (
    "unregistered",
    "pending_review",
    "operator_recorded",
    "provider_verified",
    "approved",
    "suspended",
    "rejected",
    "expired",
)
_ACTIVE_SQL = "status IN (" + ", ".join(f"'{item}'" for item in ACTIVE_REQUESTS) + ")"


class ApplicationDestination(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_destinations"
    __table_args__ = (
        CheckConstraint(
            "capability IN (" + ", ".join(f"'{item}'" for item in DESTINATION_CAPABILITIES) + ")",
            name="ck_application_destination_capability",
        ),
    )

    host: Mapped[str] = mapped_column(String(255), unique=True)
    employer_name: Mapped[str] = mapped_column(String(255), default="")
    display_name: Mapped[str] = mapped_column(String(255), default="")
    capability: Mapped[str] = mapped_column(String(32), default="unsupported")
    integration_method: Mapped[str] = mapped_column(String(32), default="local_mock")
    provider_name: Mapped[str] = mapped_column(String(255), default="")
    permission_status: Mapped[str] = mapped_column(String(32), default="unregistered")
    terms_reference: Mapped[str] = mapped_column(String(255), default="")
    operations: Mapped[str] = mapped_column(String(255), default="")
    data_categories: Mapped[str] = mapped_column(String(255), default="")
    credential_required: Mapped[bool] = mapped_column(default=False)
    oauth_required: Mapped[bool] = mapped_column(default=False)
    human_intervention: Mapped[bool] = mapped_column(default=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=0)
    review_due_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    enabled: Mapped[bool] = mapped_column(default=False)
    last_validated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, default=0)
    credential_configured: Mapped[bool] = mapped_column(default=False)
    mock_only: Mapped[bool] = mapped_column(default=True)
    automation_allowed: Mapped[bool] = mapped_column(default=False)


class ApplicationExecutionAuthorization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_execution_authorizations"
    __table_args__ = (
        CheckConstraint(
            "status IN (" + ", ".join(f"'{item}'" for item in AUTH_STATUSES) + ")",
            name="ck_execution_authorization_status",
        ),
        Index(
            "uq_execution_authorization_open",
            "preparation_id",
            "version",
            unique=True,
            sqlite_where=text("status IN ('awaiting_candidate_authorization', 'authorized')"),
            postgresql_where=text("status IN ('awaiting_candidate_authorization', 'authorized')"),
        ),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    preparation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_preparations.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_destinations.id", ondelete="RESTRICT"), index=True
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resumes.id", ondelete="RESTRICT"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), default="awaiting_candidate_authorization", index=True)
    action: Mapped[str] = mapped_column(String(32), default="submit_application")
    statement: Mapped[str] = mapped_column(Text, default="")
    authorized_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class ApplicationExecutionRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_execution_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN (" + ", ".join(f"'{item}'" for item in REQUEST_STATUSES) + ")",
            name="ck_execution_request_status",
        ),
        Index(
            "uq_execution_active_preparation",
            "preparation_id",
            unique=True,
            sqlite_where=text(_ACTIVE_SQL),
            postgresql_where=text(_ACTIVE_SQL),
        ),
        Index(
            "uq_execution_confirmed_job",
            "candidate_user_id",
            "job_id",
            unique=True,
            sqlite_where=text("status = 'submitted'"),
            postgresql_where=text("status = 'submitted'"),
        ),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    preparation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_preparations.id", ondelete="CASCADE"), index=True
    )
    authorization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_execution_authorizations.id", ondelete="RESTRICT"), index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    destination_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("application_destinations.id", ondelete="RESTRICT"))
    resume_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resumes.id", ondelete="RESTRICT"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), default="queued", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    mode: Mapped[str] = mapped_column(String(16), default="mock")
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    outcome_uncertain: Mapped[bool] = mapped_column(default=False)
    confirmation_ref: Mapped[str] = mapped_column(String(120), default="")
    lease_owner: Mapped[str] = mapped_column(String(64), default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    simulated_confirmation: Mapped[bool] = mapped_column(default=False)
    browser_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("browser_executions.id", ondelete="SET NULL")
    )


class ApplicationExecutionAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_execution_attempts"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_execution_requests.id", ondelete="CASCADE"), index=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), default="claimed")
    worker_name: Mapped[str] = mapped_column(String(64), default="mock")
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    result: Mapped[str] = mapped_column(String(64), default="")
    heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    lease_token: Mapped[str] = mapped_column(String(64), default="")


class ApplicationExecutionEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_execution_events"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_execution_requests.id", ondelete="CASCADE"), index=True
    )
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application_execution_attempts.id", ondelete="SET NULL")
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_type: Mapped[str] = mapped_column(String(32), default="")
    worker_name: Mapped[str] = mapped_column(String(64), default="")
    from_status: Mapped[str] = mapped_column(String(40), default="")
    to_status: Mapped[str] = mapped_column(String(40), default="")
    reason: Mapped[str] = mapped_column(String(120), default="")
    correlation_id: Mapped[str] = mapped_column(String(64), default="")


class ApplicationExecutionEvidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_execution_evidence"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_execution_requests.id", ondelete="CASCADE"), index=True
    )
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application_execution_attempts.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(String(32), default="confirmation_id")
    reference: Mapped[str] = mapped_column(String(120), default="")


class ApplicationExecutionIntervention(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_execution_interventions"

    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_execution_requests.id", ondelete="CASCADE"), index=True
    )
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application_execution_attempts.id", ondelete="SET NULL")
    )
    intervention_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(16), default="open")
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime())
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    detail: Mapped[dict] = mapped_column(JSONType, default=dict)


class ApplicationDestinationReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_destination_reviews"

    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_destinations.id", ondelete="CASCADE"), index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(32))
    permission_status: Mapped[str] = mapped_column(String(32))
    note: Mapped[str] = mapped_column(String(255), default="")


class ApplicationDestinationCredential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_destination_credentials"

    destination_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("application_destinations.id", ondelete="CASCADE"), index=True
    )
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scope: Mapped[str] = mapped_column(String(64), default="provider")
    ciphertext: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
