"""MP-S5 engine: extend tasks, QC, approvals, memory, conversations, provider usage, portal attempts."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0076"
down_revision: Union[str, None] = "0075"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("ai_workers", sa.Column("implementation_status", sa.String(length=32), server_default="REGISTRY_ONLY", nullable=False))
    op.add_column("ai_workflows", sa.Column("template_key", sa.String(length=64), server_default="", nullable=False))

    op.add_column("ai_tasks", sa.Column("priority", sa.Integer(), server_default="100", nullable=False))
    op.add_column("ai_tasks", sa.Column("input_ref", sa.String(length=255), server_default="", nullable=False))
    op.add_column("ai_tasks", sa.Column("output_ref", sa.String(length=255), server_default="", nullable=False))
    op.add_column("ai_tasks", sa.Column("failure_class", sa.String(length=64), server_default="", nullable=False))
    op.add_column("ai_tasks", sa.Column("retry_limit", sa.Integer(), server_default="1", nullable=False))
    op.add_column("ai_tasks", sa.Column("timeout_seconds", sa.Integer(), server_default="60", nullable=False))
    op.add_column("ai_tasks", sa.Column("fencing_token", sa.Integer(), server_default="0", nullable=False))
    op.add_column("ai_tasks", sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_tasks", sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("ai_tasks", sa.Column("quality_review_id", sa.Uuid(), nullable=True))
    op.add_column("ai_tasks", sa.Column("approval_id", sa.Uuid(), nullable=True))
    op.add_column("ai_tasks", sa.Column("provider_usage_json", sa.JSON(), server_default="{}", nullable=False))
    op.add_column("ai_tasks", sa.Column("mock_external", sa.Boolean(), server_default="1", nullable=False))
    op.add_column("ai_tasks", sa.Column("requires_reconcile", sa.Boolean(), server_default="0", nullable=False))
    op.create_index("ix_ai_tasks_quality_review_id", "ai_tasks", ["quality_review_id"])
    op.create_index("ix_ai_tasks_approval_id", "ai_tasks", ["approval_id"])

    op.add_column("ai_task_dependencies", sa.Column("dependency_kind", sa.String(length=32), server_default="required", nullable=False))
    op.add_column("ai_task_attempts", sa.Column("fencing_token", sa.Integer(), server_default="0", nullable=False))

    op.create_table(
        "ai_quality_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("decision", sa.String(length=32), server_default="FAIL", nullable=False),
        sa.Column("stage", sa.String(length=64), server_default="", nullable=False),
        sa.Column("evidence_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("warnings", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("blocking", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("reviewer", sa.String(length=64), server_default="quality_control", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_quality_reviews_candidate_user_id", "ai_quality_reviews", ["candidate_user_id"])
    op.create_index("ix_ai_quality_reviews_workflow_id", "ai_quality_reviews", ["workflow_id"])
    op.create_index("ix_ai_quality_reviews_task_id", "ai_quality_reviews", ["task_id"])
    op.create_index("ix_ai_quality_reviews_decision", "ai_quality_reviews", ["decision"])

    op.create_table(
        "ai_approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("action_type", sa.String(length=32), server_default="", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("artifact_hash", sa.String(length=128), server_default="", nullable=False),
        sa.Column("payload_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_approvals_candidate_user_id", "ai_approvals", ["candidate_user_id"])
    op.create_index("ix_ai_approvals_workflow_id", "ai_approvals", ["workflow_id"])
    op.create_index("ix_ai_approvals_action_type", "ai_approvals", ["action_type"])
    op.create_index("ix_ai_approvals_status", "ai_approvals", ["status"])

    op.create_table(
        "ai_candidate_goals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), server_default="", nullable=False),
        sa.Column("summary", sa.Text(), server_default="", nullable=False),
        sa.Column("structured_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("provenance", sa.String(length=64), server_default="candidate", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_candidate_goals_candidate_user_id", "ai_candidate_goals", ["candidate_user_id"])
    op.create_index("ix_ai_candidate_goals_status", "ai_candidate_goals", ["status"])

    op.create_table(
        "ai_candidate_memory",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("memory_key", sa.String(length=128), server_default="", nullable=False),
        sa.Column("memory_kind", sa.String(length=32), server_default="preference", nullable=False),
        sa.Column("value_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("provenance", sa.String(length=64), server_default="", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_user_id", "memory_key", name="uq_ai_candidate_memory_key"),
    )
    op.create_index("ix_ai_candidate_memory_candidate_user_id", "ai_candidate_memory", ["candidate_user_id"])
    op.create_index("ix_ai_candidate_memory_memory_kind", "ai_candidate_memory", ["memory_kind"])

    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=255), server_default="Career Analyst", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="open", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_conversations_candidate_user_id", "ai_conversations", ["candidate_user_id"])
    op.create_index("ix_ai_conversations_workflow_id", "ai_conversations", ["workflow_id"])
    op.create_index("ix_ai_conversations_status", "ai_conversations", ["status"])

    op.create_table(
        "ai_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("sender", sa.String(length=32), server_default="system", nullable=False),
        sa.Column("body", sa.Text(), server_default="", nullable=False),
        sa.Column("structured_json", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["ai_conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_messages_conversation_id", "ai_messages", ["conversation_id"])
    op.create_index("ix_ai_messages_candidate_user_id", "ai_messages", ["candidate_user_id"])
    op.create_index("ix_ai_messages_sender", "ai_messages", ["sender"])

    op.create_table(
        "ai_provider_usage",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("mode", sa.String(length=16), server_default="MOCK", nullable=False),
        sa.Column("provider", sa.String(length=64), server_default="", nullable=False),
        sa.Column("model", sa.String(length=128), server_default="", nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cost_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("billable", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("error_code", sa.String(length=64), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_provider_usage_candidate_user_id", "ai_provider_usage", ["candidate_user_id"])
    op.create_index("ix_ai_provider_usage_workflow_id", "ai_provider_usage", ["workflow_id"])
    op.create_index("ix_ai_provider_usage_task_id", "ai_provider_usage", ["task_id"])
    op.create_index("ix_ai_provider_usage_mode", "ai_provider_usage", ["mode"])

    op.create_table(
        "ai_budget_reservations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="open", nullable=False),
        sa.Column("reserved_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("consumed_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("purpose", sa.String(length=128), server_default="", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_budget_reservations_candidate_user_id", "ai_budget_reservations", ["candidate_user_id"])
    op.create_index("ix_ai_budget_reservations_status", "ai_budget_reservations", ["status"])

    op.create_table(
        "ai_portal_registration_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("portal_key", sa.String(length=64), server_default="", nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), server_default="", nullable=False),
        sa.Column("account_state", sa.String(length=32), server_default="APPROVAL_REQUIRED", nullable=False),
        sa.Column("capability_class", sa.String(length=32), server_default="unsupported", nullable=False),
        sa.Column("mock", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("approval_id", sa.Uuid(), nullable=True),
        sa.Column("evidence_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("credential_ref", sa.String(length=255), server_default="", nullable=False),
        sa.Column("readiness_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_user_id", "portal_key", "idempotency_key", name="uq_ai_portal_reg_idem"),
    )
    op.create_index("ix_ai_portal_registration_attempts_candidate_user_id", "ai_portal_registration_attempts", ["candidate_user_id"])
    op.create_index("ix_ai_portal_registration_attempts_workflow_id", "ai_portal_registration_attempts", ["workflow_id"])
    op.create_index("ix_ai_portal_registration_attempts_portal_key", "ai_portal_registration_attempts", ["portal_key"])
    op.create_index("ix_ai_portal_registration_attempts_account_state", "ai_portal_registration_attempts", ["account_state"])
    op.create_index("ix_ai_portal_registration_attempts_approval_id", "ai_portal_registration_attempts", ["approval_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_portal_registration_attempts_approval_id", table_name="ai_portal_registration_attempts")
    op.drop_index("ix_ai_portal_registration_attempts_account_state", table_name="ai_portal_registration_attempts")
    op.drop_index("ix_ai_portal_registration_attempts_portal_key", table_name="ai_portal_registration_attempts")
    op.drop_index("ix_ai_portal_registration_attempts_workflow_id", table_name="ai_portal_registration_attempts")
    op.drop_index("ix_ai_portal_registration_attempts_candidate_user_id", table_name="ai_portal_registration_attempts")
    op.drop_table("ai_portal_registration_attempts")

    op.drop_index("ix_ai_budget_reservations_status", table_name="ai_budget_reservations")
    op.drop_index("ix_ai_budget_reservations_candidate_user_id", table_name="ai_budget_reservations")
    op.drop_table("ai_budget_reservations")

    op.drop_index("ix_ai_provider_usage_mode", table_name="ai_provider_usage")
    op.drop_index("ix_ai_provider_usage_task_id", table_name="ai_provider_usage")
    op.drop_index("ix_ai_provider_usage_workflow_id", table_name="ai_provider_usage")
    op.drop_index("ix_ai_provider_usage_candidate_user_id", table_name="ai_provider_usage")
    op.drop_table("ai_provider_usage")

    op.drop_index("ix_ai_messages_sender", table_name="ai_messages")
    op.drop_index("ix_ai_messages_candidate_user_id", table_name="ai_messages")
    op.drop_index("ix_ai_messages_conversation_id", table_name="ai_messages")
    op.drop_table("ai_messages")

    op.drop_index("ix_ai_conversations_status", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_workflow_id", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_candidate_user_id", table_name="ai_conversations")
    op.drop_table("ai_conversations")

    op.drop_index("ix_ai_candidate_memory_memory_kind", table_name="ai_candidate_memory")
    op.drop_index("ix_ai_candidate_memory_candidate_user_id", table_name="ai_candidate_memory")
    op.drop_table("ai_candidate_memory")

    op.drop_index("ix_ai_candidate_goals_status", table_name="ai_candidate_goals")
    op.drop_index("ix_ai_candidate_goals_candidate_user_id", table_name="ai_candidate_goals")
    op.drop_table("ai_candidate_goals")

    op.drop_index("ix_ai_approvals_status", table_name="ai_approvals")
    op.drop_index("ix_ai_approvals_action_type", table_name="ai_approvals")
    op.drop_index("ix_ai_approvals_workflow_id", table_name="ai_approvals")
    op.drop_index("ix_ai_approvals_candidate_user_id", table_name="ai_approvals")
    op.drop_table("ai_approvals")

    op.drop_index("ix_ai_quality_reviews_decision", table_name="ai_quality_reviews")
    op.drop_index("ix_ai_quality_reviews_task_id", table_name="ai_quality_reviews")
    op.drop_index("ix_ai_quality_reviews_workflow_id", table_name="ai_quality_reviews")
    op.drop_index("ix_ai_quality_reviews_candidate_user_id", table_name="ai_quality_reviews")
    op.drop_table("ai_quality_reviews")

    op.drop_column("ai_task_attempts", "fencing_token")
    op.drop_column("ai_task_dependencies", "dependency_kind")
    op.drop_index("ix_ai_tasks_approval_id", table_name="ai_tasks")
    op.drop_index("ix_ai_tasks_quality_review_id", table_name="ai_tasks")
    for col in (
        "requires_reconcile", "mock_external", "provider_usage_json", "approval_id", "quality_review_id",
        "next_retry_at", "scheduled_at", "fencing_token", "timeout_seconds", "retry_limit", "failure_class",
        "output_ref", "input_ref", "priority",
    ):
        op.drop_column("ai_tasks", col)
    op.drop_column("ai_workflows", "template_key")
    op.drop_column("ai_workers", "implementation_status")
