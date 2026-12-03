"""Application preparation workflow.

Revision ID: 0046
Revises: 0045

Downgrade drops only the preparation tables.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0046"
down_revision: Union[str, None] = "0045"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "application_preparations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("institute_id", sa.Uuid(), nullable=True),
        sa.Column("staff_user_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=False),
        sa.Column("validation_status", sa.String(length=32), server_default="not_started", nullable=False),
        sa.Column("candidate_approval_status", sa.String(length=32), server_default="none", nullable=False),
        sa.Column("agent_approval_status", sa.String(length=32), server_default="none", nullable=False),
        sa.Column("source_resume_id", sa.Uuid(), nullable=True),
        sa.Column("assessment", JSON, nullable=False),
        sa.Column("package", JSON, nullable=False),
        sa.Column("answers", JSON, nullable=False),
        sa.Column("customized_resume", JSON, nullable=False),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_resume_id"], ["resumes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_application_preparations_user_id", "application_preparations", ["user_id"])
    op.create_index("ix_application_preparations_job_id", "application_preparations", ["job_id"])
    op.create_index("ix_application_preparations_status", "application_preparations", ["status"])
    op.create_index(
        "uq_application_preparations_active_job",
        "application_preparations",
        ["user_id", "job_id"],
        unique=True,
        sqlite_where=sa.text("status NOT IN ('cancelled', 'rejected')"),
        postgresql_where=sa.text("status NOT IN ('cancelled', 'rejected')"),
    )
    op.create_table(
        "application_preparation_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("preparation_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=40), nullable=False),
        sa.Column("to_status", sa.String(length=40), nullable=False),
        sa.Column("detail", JSON, nullable=False),
        sa.Column("internal", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["preparation_id"], ["application_preparations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_application_preparation_events_preparation_id", "application_preparation_events", ["preparation_id"])
    op.create_table(
        "application_preparation_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("preparation_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("package", JSON, nullable=False),
        sa.Column("resume_text", sa.Text(), nullable=False),
        sa.Column("questions", JSON, nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("ai_live", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["preparation_id"], ["application_preparations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("preparation_id", "version", name="uq_preparation_version"),
    )
    op.create_table(
        "application_preparation_approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("preparation_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("consent_text", sa.Text(), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["preparation_id"], ["application_preparations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("application_preparation_approvals")
    op.drop_table("application_preparation_versions")
    op.drop_index("ix_application_preparation_events_preparation_id", table_name="application_preparation_events")
    op.drop_table("application_preparation_events")
    op.drop_index("uq_application_preparations_active_job", table_name="application_preparations")
    op.drop_index("ix_application_preparations_status", table_name="application_preparations")
    op.drop_index("ix_application_preparations_job_id", table_name="application_preparations")
    op.drop_index("ix_application_preparations_user_id", table_name="application_preparations")
    op.drop_table("application_preparations")
