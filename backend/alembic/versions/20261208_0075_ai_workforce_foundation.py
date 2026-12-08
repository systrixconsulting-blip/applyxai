"""MP-S5 foundation: ai worker registry, workflows, tasks, dependencies, attempts, audit."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0075"
down_revision: Union[str, None] = "0074"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_workers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("worker_key", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=128), server_default="", nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("role_summary", sa.Text(), server_default="", nullable=False),
        sa.Column("config_version", sa.String(length=32), server_default="1", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("allowed_tools", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), server_default="60", nullable=False),
        sa.Column("max_retries", sa.Integer(), server_default="1", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("worker_key", name="uq_ai_workers_worker_key"),
    )
    op.create_index("ix_ai_workers_worker_key", "ai_workers", ["worker_key"])

    op.create_table(
        "ai_workflows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="created", nullable=False),
        sa.Column("goal_summary", sa.Text(), server_default="", nullable=False),
        sa.Column("plan_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("config_version", sa.String(length=32), server_default="1", nullable=False),
        sa.Column("paused", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_workflows_candidate_user_id", "ai_workflows", ["candidate_user_id"])
    op.create_index("ix_ai_workflows_status", "ai_workflows", ["status"])

    op.create_table(
        "ai_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), nullable=False),
        sa.Column("worker_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="CREATED", nullable=False),
        sa.Column("task_type", sa.String(length=64), server_default="", nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), server_default="", nullable=False),
        sa.Column("input_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("output_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("error_code", sa.String(length=64), server_default="", nullable=False),
        sa.Column("error_summary", sa.String(length=500), server_default="", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("lease_owner", sa.String(length=64), server_default="", nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["worker_id"], ["ai_workers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_id", "idempotency_key", name="uq_ai_tasks_workflow_idempotency"),
    )
    op.create_index("ix_ai_tasks_workflow_id", "ai_tasks", ["workflow_id"])
    op.create_index("ix_ai_tasks_worker_id", "ai_tasks", ["worker_id"])
    op.create_index("ix_ai_tasks_candidate_user_id", "ai_tasks", ["candidate_user_id"])
    op.create_index("ix_ai_tasks_status", "ai_tasks", ["status"])
    op.create_index("ix_ai_tasks_task_type", "ai_tasks", ["task_type"])

    op.create_table(
        "ai_task_dependencies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("depends_on_task_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["depends_on_task_id"], ["ai_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "depends_on_task_id", name="uq_ai_task_dependencies_edge"),
    )
    op.create_index("ix_ai_task_dependencies_task_id", "ai_task_dependencies", ["task_id"])
    op.create_index("ix_ai_task_dependencies_depends_on_task_id", "ai_task_dependencies", ["depends_on_task_id"])

    op.create_table(
        "ai_task_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), server_default="1", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="RUNNING", nullable=False),
        sa.Column("worker_key", sa.String(length=64), server_default="", nullable=False),
        sa.Column("detail_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("error_summary", sa.String(length=500), server_default="", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_task_attempts_task_id", "ai_task_attempts", ["task_id"])
    op.create_index("ix_ai_task_attempts_status", "ai_task_attempts", ["status"])

    op.create_table(
        "ai_audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=True),
        sa.Column("workflow_id", sa.Uuid(), nullable=True),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column("actor_type", sa.String(length=32), server_default="system", nullable=False),
        sa.Column("event_type", sa.String(length=64), server_default="", nullable=False),
        sa.Column("detail_json", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workflow_id"], ["ai_workflows.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["ai_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_audit_events_candidate_user_id", "ai_audit_events", ["candidate_user_id"])
    op.create_index("ix_ai_audit_events_workflow_id", "ai_audit_events", ["workflow_id"])
    op.create_index("ix_ai_audit_events_task_id", "ai_audit_events", ["task_id"])
    op.create_index("ix_ai_audit_events_event_type", "ai_audit_events", ["event_type"])


def downgrade() -> None:
    op.drop_index("ix_ai_audit_events_event_type", table_name="ai_audit_events")
    op.drop_index("ix_ai_audit_events_task_id", table_name="ai_audit_events")
    op.drop_index("ix_ai_audit_events_workflow_id", table_name="ai_audit_events")
    op.drop_index("ix_ai_audit_events_candidate_user_id", table_name="ai_audit_events")
    op.drop_table("ai_audit_events")

    op.drop_index("ix_ai_task_attempts_status", table_name="ai_task_attempts")
    op.drop_index("ix_ai_task_attempts_task_id", table_name="ai_task_attempts")
    op.drop_table("ai_task_attempts")

    op.drop_index("ix_ai_task_dependencies_depends_on_task_id", table_name="ai_task_dependencies")
    op.drop_index("ix_ai_task_dependencies_task_id", table_name="ai_task_dependencies")
    op.drop_table("ai_task_dependencies")

    op.drop_index("ix_ai_tasks_task_type", table_name="ai_tasks")
    op.drop_index("ix_ai_tasks_status", table_name="ai_tasks")
    op.drop_index("ix_ai_tasks_candidate_user_id", table_name="ai_tasks")
    op.drop_index("ix_ai_tasks_worker_id", table_name="ai_tasks")
    op.drop_index("ix_ai_tasks_workflow_id", table_name="ai_tasks")
    op.drop_table("ai_tasks")

    op.drop_index("ix_ai_workflows_status", table_name="ai_workflows")
    op.drop_index("ix_ai_workflows_candidate_user_id", table_name="ai_workflows")
    op.drop_table("ai_workflows")

    op.drop_index("ix_ai_workers_worker_key", table_name="ai_workers")
    op.drop_table("ai_workers")
