"""MP-S5 hybrid AI workforce registry and durable orchestration entities (additive)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin

# Authoritative task statuses for the workforce engine (reconciled with MP-S5.07).
TASK_STATUSES = frozenset({
    "CREATED",
    "QUEUED",
    "RUNNING",
    "WAITING_FOR_DEPENDENCY",
    "WAITING_FOR_APPROVAL",
    "WAITING_FOR_VERIFICATION",
    "RETRY_SCHEDULED",
    "COMPLETED",
    "FAILED",
    "BLOCKED",
    "CANCELLED",
    "EXPIRED",
})

LEGAL_TRANSITIONS: dict[str, frozenset[str]] = {
    "CREATED": frozenset({"QUEUED", "WAITING_FOR_DEPENDENCY", "CANCELLED", "BLOCKED"}),
    "QUEUED": frozenset({"RUNNING", "WAITING_FOR_DEPENDENCY", "CANCELLED", "EXPIRED", "BLOCKED"}),
    "RUNNING": frozenset({
        "COMPLETED", "FAILED", "WAITING_FOR_APPROVAL", "WAITING_FOR_VERIFICATION",
        "RETRY_SCHEDULED", "BLOCKED", "CANCELLED",
    }),
    "WAITING_FOR_DEPENDENCY": frozenset({"QUEUED", "BLOCKED", "CANCELLED", "EXPIRED"}),
    "WAITING_FOR_APPROVAL": frozenset({"QUEUED", "BLOCKED", "CANCELLED", "EXPIRED", "FAILED"}),
    "WAITING_FOR_VERIFICATION": frozenset({"QUEUED", "BLOCKED", "CANCELLED", "EXPIRED", "FAILED"}),
    "RETRY_SCHEDULED": frozenset({"QUEUED", "CANCELLED", "EXPIRED", "FAILED"}),
    "COMPLETED": frozenset(),
    "FAILED": frozenset({"QUEUED"}),  # only after explicit reconcile for side-effect tasks
    "BLOCKED": frozenset({"QUEUED", "CANCELLED"}),
    "CANCELLED": frozenset(),
    "EXPIRED": frozenset({"QUEUED", "CANCELLED"}),
}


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
    allowed_tools: Mapped[list] = mapped_column(JSONType, default=list)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, server_default="60")
    max_retries: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # REGISTRY_ONLY | PARTIALLY_IMPLEMENTED | FUNCTIONAL | …
    implementation_status: Mapped[str] = mapped_column(String(32), default="REGISTRY_ONLY", server_default="REGISTRY_ONLY")


class AiWorkflow(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_workflows"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(32), default="created", server_default="created", index=True)
    goal_summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    plan_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    config_version: Mapped[str] = mapped_column(String(32), default="1", server_default="1")
    template_key: Mapped[str] = mapped_column(String(64), default="", server_default="")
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
    status: Mapped[str] = mapped_column(String(32), default="CREATED", server_default="CREATED", index=True)
    task_type: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), default="", server_default="")
    priority: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    input_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    output_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    input_ref: Mapped[str] = mapped_column(String(255), default="", server_default="")
    output_ref: Mapped[str] = mapped_column(String(255), default="", server_default="")
    error_code: Mapped[str] = mapped_column(String(64), default="", server_default="")
    error_summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    failure_class: Mapped[str] = mapped_column(String(64), default="", server_default="")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    retry_limit: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, server_default="60")
    lease_owner: Mapped[str] = mapped_column(String(64), default="", server_default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    fencing_token: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    scheduled_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    next_retry_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # Soft references (avoid circular FK create order with reviews/approvals).
    quality_review_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    provider_usage_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    # True when the task performed/will perform mock external I/O (never silent live).
    mock_external: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    requires_reconcile: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class AiTaskDependency(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_task_dependencies"
    __table_args__ = (
        UniqueConstraint("task_id", "depends_on_task_id", name="uq_ai_task_dependencies_edge"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_tasks.id", ondelete="CASCADE"), index=True)
    depends_on_task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_tasks.id", ondelete="CASCADE"), index=True)
    # required | optional | quality_gate | approval_gate | verification_gate
    dependency_kind: Mapped[str] = mapped_column(String(32), default="required", server_default="required")


class AiTaskAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_task_attempts"

    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_tasks.id", ondelete="CASCADE"), index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    status: Mapped[str] = mapped_column(String(32), default="RUNNING", server_default="RUNNING", index=True)
    worker_key: Mapped[str] = mapped_column(String(64), default="", server_default="")
    fencing_token: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    detail_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    error_summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiQualityReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_quality_reviews"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_tasks.id", ondelete="SET NULL"), index=True)
    # PASS | PASS_WITH_WARNINGS | FAIL
    decision: Mapped[str] = mapped_column(String(32), default="FAIL", server_default="FAIL", index=True)
    stage: Mapped[str] = mapped_column(String(64), default="", server_default="")
    evidence_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    warnings: Mapped[list] = mapped_column(JSONType, default=list)
    blocking: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    # Never silently edits source — reviews are evidence only.
    reviewer: Mapped[str] = mapped_column(String(64), default="quality_control", server_default="quality_control")


class AiApproval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_approvals"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    # signup | application | other
    action_type: Mapped[str] = mapped_column(String(32), default="", server_default="", index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending", index=True)
    artifact_hash: Mapped[str] = mapped_column(String(128), default="", server_default="")
    payload_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiCandidateGoal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_candidate_goals"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), default="", server_default="")
    summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    structured_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="active", server_default="active", index=True)
    provenance: Mapped[str] = mapped_column(String(64), default="candidate", server_default="candidate")


class AiCandidateMemory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_candidate_memory"
    __table_args__ = (
        UniqueConstraint("candidate_user_id", "memory_key", name="uq_ai_candidate_memory_key"),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    memory_key: Mapped[str] = mapped_column(String(128), default="", server_default="")
    # verified_fact | preference | inference | feedback | outcome
    memory_kind: Mapped[str] = mapped_column(String(32), default="preference", server_default="preference", index=True)
    value_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    provenance: Mapped[str] = mapped_column(String(64), default="", server_default="")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class AiConversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_conversations"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    title: Mapped[str] = mapped_column(String(255), default="Career Analyst", server_default="Career Analyst")
    status: Mapped[str] = mapped_column(String(32), default="open", server_default="open", index=True)


class AiMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ai_conversations.id", ondelete="CASCADE"), index=True)
    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # candidate | career_analyst | system
    # Only career_analyst may write AI-generated primary-thread content.
    sender: Mapped[str] = mapped_column(String(32), default="system", server_default="system", index=True)
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    structured_json: Mapped[dict] = mapped_column(JSONType, default=dict)


class AiProviderUsage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_provider_usage"

    candidate_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_tasks.id", ondelete="SET NULL"), index=True)
    mode: Mapped[str] = mapped_column(String(16), default="MOCK", server_default="MOCK", index=True)
    provider: Mapped[str] = mapped_column(String(64), default="", server_default="")
    model: Mapped[str] = mapped_column(String(128), default="", server_default="")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    billable: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    error_code: Mapped[str] = mapped_column(String(64), default="", server_default="")


class AiBudgetReservation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_budget_reservations"

    candidate_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # open | consumed | released
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open", index=True)
    reserved_usd: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    consumed_usd: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    purpose: Mapped[str] = mapped_column(String(128), default="", server_default="")
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiAuditEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_audit_events"

    candidate_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_tasks.id", ondelete="SET NULL"), index=True)
    actor_type: Mapped[str] = mapped_column(String(32), default="system", server_default="system")
    event_type: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    detail_json: Mapped[dict] = mapped_column(JSONType, default=dict)


class AiPortalRegistrationAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Mock-first portal registration attempts for Account Creation Agent."""

    __tablename__ = "ai_portal_registration_attempts"
    __table_args__ = (
        UniqueConstraint("candidate_user_id", "portal_key", "idempotency_key", name="uq_ai_portal_reg_idem"),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    portal_key: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), default="", server_default="")
    # See MP-S5 account states
    account_state: Mapped[str] = mapped_column(String(32), default="APPROVAL_REQUIRED", server_default="APPROVAL_REQUIRED", index=True)
    capability_class: Mapped[str] = mapped_column(String(32), default="unsupported", server_default="unsupported")
    mock: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    approval_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    evidence_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    # Credential reference only — never plaintext secrets.
    credential_ref: Mapped[str] = mapped_column(String(255), default="", server_default="")
    readiness_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


# Dual-system operating modes — existing STANDARD path coexists permanently with HYBRID / WORKFORCE.
OPERATING_MODES = frozenset({"STANDARD", "HYBRID", "WORKFORCE"})
AUTONOMY_LEVELS = frozenset({"manual", "assisted", "supervised", "full_workforce"})


class AiCandidateServiceConfig(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Current candidate-level dual-system service configuration (one active row per candidate)."""

    __tablename__ = "ai_candidate_service_configs"
    __table_args__ = (UniqueConstraint("candidate_user_id", name="uq_ai_candidate_service_configs_user"),)

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # STANDARD | HYBRID | WORKFORCE
    operating_mode: Mapped[str] = mapped_column(String(32), default="STANDARD", server_default="STANDARD", index=True)
    responsible_internal_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    workforce_eligible: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # Worker keys enabled for HYBRID / WORKFORCE. QC cannot be removed when workforce tasks run.
    enabled_workers: Mapped[list] = mapped_column(JSONType, default=list)
    candidate_budget_usd_monthly: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    autonomy_level: Mapped[str] = mapped_column(String(32), default="manual", server_default="manual")
    # pending | granted | declined | revoked
    consent_state: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending", index=True)
    consent_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    assignment_reason: Mapped[str] = mapped_column(Text, default="", server_default="")
    assignment_status: Mapped[str] = mapped_column(String(32), default="active", server_default="active", index=True)
    # paused when IA pauses workforce execution without changing mode
    execution_paused: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    assigned_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    effective_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # Fencing revision — stale workers must not execute under outdated mode permissions.
    config_revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class AiCandidateServiceAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable assignment history for operating-mode changes."""

    __tablename__ = "ai_candidate_service_assignments"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    previous_mode: Mapped[str] = mapped_column(String(32), default="STANDARD", server_default="STANDARD")
    new_mode: Mapped[str] = mapped_column(String(32), default="STANDARD", server_default="STANDARD", index=True)
    enabled_workers: Mapped[list] = mapped_column(JSONType, default=list)
    candidate_budget_usd_monthly: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    autonomy_level: Mapped[str] = mapped_column(String(32), default="manual", server_default="manual")
    consent_state: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending")
    reason: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(32), default="applied", server_default="applied", index=True)
    config_revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    snapshot_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    effective_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiSharedExecutionLedger(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Shared consequential-action ledger used by STANDARD and WORKFORCE paths."""

    __tablename__ = "ai_shared_execution_ledger"
    __table_args__ = (
        UniqueConstraint(
            "candidate_user_id", "action_kind", "resource_key", "idempotency_key",
            name="uq_ai_shared_execution_ledger_idem",
        ),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # portal_registration | application_prepare | application_submit | outbound_email | scheduled_run
    action_kind: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    resource_key: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), default="", server_default="")
    # STANDARD | WORKFORCE | HYBRID
    owner_system: Mapped[str] = mapped_column(String(32), default="STANDARD", server_default="STANDARD", index=True)
    # claimed | completed | failed | cancelled | needs_reconcile
    status: Mapped[str] = mapped_column(String(32), default="claimed", server_default="claimed", index=True)
    owner_ref: Mapped[str] = mapped_column(String(255), default="", server_default="")
    evidence_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    fencing_token: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    claimed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiCandidateFeedback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persisted candidate/agent feedback — never used as fabricated outcomes."""

    __tablename__ = "ai_candidate_feedback"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_tasks.id", ondelete="SET NULL"), index=True)
    # job_relevance | match_quality | resume_quality | cover_letter_quality | preference |
    # career_analyst | application_outcome | satisfaction | worker_task_quality
    feedback_kind: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    rating: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    comment: Mapped[str] = mapped_column(Text, default="", server_default="")
    target_ref: Mapped[str] = mapped_column(String(255), default="", server_default="")
    # candidate | internal_agent | system
    provenance: Mapped[str] = mapped_column(String(64), default="candidate", server_default="candidate")
    # observed_outcome | preference | inference — inferences never become facts automatically
    evidence_class: Mapped[str] = mapped_column(String(32), default="preference", server_default="preference")
    payload_json: Mapped[dict] = mapped_column(JSONType, default=dict)


class AiWorkforceSchedule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Persistent workforce schedules — disabled globally by default via feature flag."""

    __tablename__ = "ai_workforce_schedules"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    template_key: Mapped[str] = mapped_column(String(64), default="mock_vertical_v1", server_default="mock_vertical_v1")
    # once | recurring
    schedule_kind: Mapped[str] = mapped_column(String(32), default="once", server_default="once")
    cron_expr: Mapped[str] = mapped_column(String(64), default="", server_default="")
    interval_minutes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # active | suspended | cancelled
    status: Mapped[str] = mapped_column(String(32), default="active", server_default="active", index=True)
    next_run_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_run_key: Mapped[str] = mapped_column(String(128), default="", server_default="")
    config_revision_required: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    payload_json: Mapped[dict] = mapped_column(JSONType, default=dict)


class AiWorkforceControlPlane(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Global workforce control (emergency suspension). Singleton row keyed by control_key."""

    __tablename__ = "ai_workforce_control_plane"
    __table_args__ = (UniqueConstraint("control_key", name="uq_ai_workforce_control_key"),)

    control_key: Mapped[str] = mapped_column(String(64), default="global", server_default="global")
    emergency_suspended: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    suspend_reason: Mapped[str] = mapped_column(Text, default="", server_default="")
    suspended_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    suspended_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class AiCoverLetterDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Candidate-owned cover letter document artifacts (not memory-only)."""

    __tablename__ = "ai_cover_letter_documents"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), index=True)
    workflow_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_workflows.id", ondelete="SET NULL"), index=True)
    quality_review_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_quality_reviews.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(255), default="", server_default="")
    company: Mapped[str] = mapped_column(String(255), default="", server_default="")
    job_title: Mapped[str] = mapped_column(String(255), default="", server_default="")
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # draft | pending_review | approved | superseded
    status: Mapped[str] = mapped_column(String(32), default="draft", server_default="draft", index=True)
    artifact_hash: Mapped[str] = mapped_column(String(64), default="", server_default="", index=True)
    resume_ref: Mapped[str] = mapped_column(String(255), default="", server_default="")
    provenance: Mapped[str] = mapped_column(String(64), default="cover_letter_specialist", server_default="cover_letter_specialist")
    content_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    fabricated: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
