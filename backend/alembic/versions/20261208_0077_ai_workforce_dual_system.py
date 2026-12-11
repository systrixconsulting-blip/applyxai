"""MP-S5 dual-system: candidate operating modes, shared ledger, schedules, control plane."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0077"
down_revision: Union[str, None] = "0076"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_candidate_service_configs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("operating_mode", sa.String(length=32), server_default="STANDARD", nullable=False),
        sa.Column("responsible_internal_agent_id", sa.Uuid(), nullable=True),
        sa.Column("workforce_eligible", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("enabled_workers", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("candidate_budget_usd_monthly", sa.Float(), server_default="0", nullable=False),
        sa.Column("autonomy_level", sa.String(length=32), server_default="manual", nullable=False),
        sa.Column("consent_state", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assignment_reason", sa.Text(), server_default="", nullable=False),
        sa.Column("assignment_status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("execution_paused", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("config_revision", sa.Integer(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["responsible_internal_agent_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_user_id", name="uq_ai_candidate_service_configs_user"),
    )
    op.create_index("ix_ai_candidate_service_configs_candidate_user_id", "ai_candidate_service_configs", ["candidate_user_id"])
    op.create_index("ix_ai_candidate_service_configs_operating_mode", "ai_candidate_service_configs", ["operating_mode"])
    op.create_index("ix_ai_candidate_service_configs_responsible_internal_agent_id", "ai_candidate_service_configs", ["responsible_internal_agent_id"])
    op.create_index("ix_ai_candidate_service_configs_consent_state", "ai_candidate_service_configs", ["consent_state"])
    op.create_index("ix_ai_candidate_service_configs_assignment_status", "ai_candidate_service_configs", ["assignment_status"])

    op.create_table(
        "ai_candidate_service_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("previous_mode", sa.String(length=32), server_default="STANDARD", nullable=False),
        sa.Column("new_mode", sa.String(length=32), server_default="STANDARD", nullable=False),
        sa.Column("enabled_workers", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("candidate_budget_usd_monthly", sa.Float(), server_default="0", nullable=False),
        sa.Column("autonomy_level", sa.String(length=32), server_default="manual", nullable=False),
        sa.Column("consent_state", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("reason", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="applied", nullable=False),
        sa.Column("config_revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("snapshot_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_candidate_service_assignments_candidate_user_id", "ai_candidate_service_assignments", ["candidate_user_id"])
    op.create_index("ix_ai_candidate_service_assignments_assigned_by_user_id", "ai_candidate_service_assignments", ["assigned_by_user_id"])
    op.create_index("ix_ai_candidate_service_assignments_new_mode", "ai_candidate_service_assignments", ["new_mode"])
    op.create_index("ix_ai_candidate_service_assignments_status", "ai_candidate_service_assignments", ["status"])

    op.create_table(
        "ai_shared_execution_ledger",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("action_kind", sa.String(length=64), server_default="", nullable=False),
        sa.Column("resource_key", sa.String(length=255), server_default="", nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), server_default="", nullable=False),
        sa.Column("owner_system", sa.String(length=32), server_default="STANDARD", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="claimed", nullable=False),
        sa.Column("owner_ref", sa.String(length=255), server_default="", nullable=False),
        sa.Column("evidence_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("fencing_token", sa.Integer(), server_default="0", nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "candidate_user_id", "action_kind", "resource_key", "idempotency_key",
            name="uq_ai_shared_execution_ledger_idem",
        ),
    )
    op.create_index("ix_ai_shared_execution_ledger_candidate_user_id", "ai_shared_execution_ledger", ["candidate_user_id"])
    op.create_index("ix_ai_shared_execution_ledger_action_kind", "ai_shared_execution_ledger", ["action_kind"])
    op.create_index("ix_ai_shared_execution_ledger_resource_key", "ai_shared_execution_ledger", ["resource_key"])
    op.create_index("ix_ai_shared_execution_ledger_owner_system", "ai_shared_execution_ledger", ["owner_system"])
    op.create_index("ix_ai_shared_execution_ledger_status", "ai_shared_execution_ledger", ["status"])

    op.create_table(
        "ai_workforce_schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("template_key", sa.String(length=64), server_default="mock_vertical_v1", nullable=False),
        sa.Column("schedule_kind", sa.String(length=32), server_default="once", nullable=False),
        sa.Column("cron_expr", sa.String(length=64), server_default="", nullable=False),
        sa.Column("interval_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_key", sa.String(length=128), server_default="", nullable=False),
        sa.Column("config_revision_required", sa.Integer(), server_default="0", nullable=False),
        sa.Column("payload_json", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_workforce_schedules_candidate_user_id", "ai_workforce_schedules", ["candidate_user_id"])
    op.create_index("ix_ai_workforce_schedules_status", "ai_workforce_schedules", ["status"])
    op.create_index("ix_ai_workforce_schedules_next_run_at", "ai_workforce_schedules", ["next_run_at"])

    op.create_table(
        "ai_workforce_control_plane",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("control_key", sa.String(length=64), server_default="global", nullable=False),
        sa.Column("emergency_suspended", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("suspend_reason", sa.Text(), server_default="", nullable=False),
        sa.Column("suspended_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["suspended_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("control_key", name="uq_ai_workforce_control_key"),
    )


def downgrade() -> None:
    op.drop_table("ai_workforce_control_plane")
    op.drop_index("ix_ai_workforce_schedules_next_run_at", table_name="ai_workforce_schedules")
    op.drop_index("ix_ai_workforce_schedules_status", table_name="ai_workforce_schedules")
    op.drop_index("ix_ai_workforce_schedules_candidate_user_id", table_name="ai_workforce_schedules")
    op.drop_table("ai_workforce_schedules")
    op.drop_index("ix_ai_shared_execution_ledger_status", table_name="ai_shared_execution_ledger")
    op.drop_index("ix_ai_shared_execution_ledger_owner_system", table_name="ai_shared_execution_ledger")
    op.drop_index("ix_ai_shared_execution_ledger_resource_key", table_name="ai_shared_execution_ledger")
    op.drop_index("ix_ai_shared_execution_ledger_action_kind", table_name="ai_shared_execution_ledger")
    op.drop_index("ix_ai_shared_execution_ledger_candidate_user_id", table_name="ai_shared_execution_ledger")
    op.drop_table("ai_shared_execution_ledger")
    op.drop_index("ix_ai_candidate_service_assignments_status", table_name="ai_candidate_service_assignments")
    op.drop_index("ix_ai_candidate_service_assignments_new_mode", table_name="ai_candidate_service_assignments")
    op.drop_index("ix_ai_candidate_service_assignments_assigned_by_user_id", table_name="ai_candidate_service_assignments")
    op.drop_index("ix_ai_candidate_service_assignments_candidate_user_id", table_name="ai_candidate_service_assignments")
    op.drop_table("ai_candidate_service_assignments")
    op.drop_index("ix_ai_candidate_service_configs_assignment_status", table_name="ai_candidate_service_configs")
    op.drop_index("ix_ai_candidate_service_configs_consent_state", table_name="ai_candidate_service_configs")
    op.drop_index("ix_ai_candidate_service_configs_responsible_internal_agent_id", table_name="ai_candidate_service_configs")
    op.drop_index("ix_ai_candidate_service_configs_operating_mode", table_name="ai_candidate_service_configs")
    op.drop_index("ix_ai_candidate_service_configs_candidate_user_id", table_name="ai_candidate_service_configs")
    op.drop_table("ai_candidate_service_configs")
