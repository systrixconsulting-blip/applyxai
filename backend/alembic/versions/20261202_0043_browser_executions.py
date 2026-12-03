"""Central browser execution queue.

Revision ID: 0043
Revises: 0042

Creates execution, worker, event, credential, consent, and intervention tables.
Does not change candidate, institute, or desktop automation rows.
Downgrade drops only these new tables.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0043"
down_revision: Union[str, None] = "0042"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _enum(name: str, values: tuple[str, ...]) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def upgrade() -> None:
    op.create_table(
        "browser_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("institute_id", sa.Uuid(), nullable=True),
        sa.Column("staff_user_id", sa.Uuid(), nullable=True),
        sa.Column("execution_type", sa.String(length=64), nullable=False),
        sa.Column("status", _enum("browser_execution_status", (
            "queued", "scheduled", "starting", "running", "waiting_for_human",
            "retrying", "completed", "failed", "cancelled", "expired",
        )), nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="3", nullable=False),
        sa.Column("failure_category", sa.String(length=64), nullable=False),
        sa.Column("failure_retryable", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("lease_owner", sa.String(length=64), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("timeout_seconds", sa.Integer(), server_default="300", nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_requested", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("result_ref", sa.String(length=120), nullable=False),
        sa.Column("outcome_uncertain", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("external_submitted", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("context_id", sa.String(length=64), nullable=False),
        sa.Column("source_key", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_browser_executions_candidate_user_id", "browser_executions", ["candidate_user_id"])
    op.create_index("ix_browser_executions_actor_user_id", "browser_executions", ["actor_user_id"])
    op.create_index("ix_browser_executions_institute_id", "browser_executions", ["institute_id"])
    op.create_index("ix_browser_executions_staff_user_id", "browser_executions", ["staff_user_id"])
    op.create_index("ix_browser_executions_status", "browser_executions", ["status"])
    op.create_index("ix_browser_executions_claim", "browser_executions", ["status", "lease_expires_at"])

    op.create_table(
        "browser_workers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("state", _enum("browser_worker_state", ("active", "draining", "offline")), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_concurrent", sa.Integer(), server_default="1", nullable=False),
        sa.Column("current_load", sa.Integer(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "browser_execution_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("execution_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=False),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["execution_id"], ["browser_executions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_browser_execution_events_execution_id", "browser_execution_events", ["execution_id"])

    op.create_table(
        "browser_credentials",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_browser_credentials_candidate_user_id", "browser_credentials", ["candidate_user_id"])

    op.create_table(
        "browser_consents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_user_id"),
    )

    op.create_table(
        "browser_interventions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("execution_id", sa.Uuid(), nullable=False),
        sa.Column("reason_code", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["execution_id"], ["browser_executions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_browser_interventions_execution_id", "browser_interventions", ["execution_id"])


def downgrade() -> None:
    op.drop_index("ix_browser_interventions_execution_id", table_name="browser_interventions")
    op.drop_table("browser_interventions")
    op.drop_table("browser_consents")
    op.drop_index("ix_browser_credentials_candidate_user_id", table_name="browser_credentials")
    op.drop_table("browser_credentials")
    op.drop_index("ix_browser_execution_events_execution_id", table_name="browser_execution_events")
    op.drop_table("browser_execution_events")
    op.drop_table("browser_workers")
    op.drop_index("ix_browser_executions_claim", table_name="browser_executions")
    op.drop_index("ix_browser_executions_status", table_name="browser_executions")
    op.drop_index("ix_browser_executions_staff_user_id", table_name="browser_executions")
    op.drop_index("ix_browser_executions_institute_id", table_name="browser_executions")
    op.drop_index("ix_browser_executions_actor_user_id", table_name="browser_executions")
    op.drop_index("ix_browser_executions_candidate_user_id", table_name="browser_executions")
    op.drop_table("browser_executions")
