"""Discovery approval, leases, dedupe keys, and field history.

Revision ID: 0045
Revises: 0044

Downgrade drops the new columns and job_field_changes. It does not delete jobs.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0045"
down_revision: Union[str, None] = "0044"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("company_key", sa.String(length=255), server_default="", nullable=False))
        batch.add_column(sa.Column("title_key", sa.String(length=255), server_default="", nullable=False))
        batch.create_index("ix_jobs_company_key", ["company_key"])
        batch.create_index("ix_jobs_title_key", ["title_key"])
        batch.create_index("ix_jobs_dedupe_signal", ["company_key", "title_key", "city"])
    with op.batch_alter_table("job_sources") as batch:
        batch.add_column(sa.Column("authorization_status", sa.String(length=32), server_default="pending", nullable=False))
        batch.add_column(sa.Column("permission_basis", sa.String(length=500), server_default="", nullable=False))
        batch.add_column(sa.Column("terms_reference", sa.String(length=500), server_default="", nullable=False))
        batch.add_column(sa.Column("authorized_url", sa.String(length=1024), server_default="", nullable=False))
        batch.add_column(sa.Column("approved_by_user_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("review_due_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("suspension_reason", sa.String(length=255), server_default="", nullable=False))
        batch.add_column(sa.Column("robots_decision", sa.String(length=32), server_default="unchecked", nullable=False))
        batch.add_column(sa.Column("robots_checked_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("last_fetch_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("run_lease_owner", sa.String(length=80), server_default="", nullable=False))
        batch.add_column(sa.Column("run_lease_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch.create_foreign_key("fk_job_sources_approved_by_user_id_users", "users", ["approved_by_user_id"], ["id"], ondelete="SET NULL")
    with op.batch_alter_table("job_matches") as batch:
        batch.add_column(sa.Column("detail", JSON, server_default=sa.text("'{}'"), nullable=False))
    op.create_table(
        "job_field_changes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("source_key", sa.String(length=64), nullable=False),
        sa.Column("field_name", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("previous_value", sa.Text(), nullable=False),
        sa.Column("incoming_value", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_field_changes_job_id", "job_field_changes", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_job_field_changes_job_id", table_name="job_field_changes")
    op.drop_table("job_field_changes")
    with op.batch_alter_table("job_matches") as batch:
        batch.drop_column("detail")
    with op.batch_alter_table("job_sources") as batch:
        batch.drop_constraint("fk_job_sources_approved_by_user_id_users", type_="foreignkey")
        for name in (
            "run_lease_expires_at", "run_lease_owner", "last_fetch_at", "robots_checked_at", "robots_decision",
            "suspension_reason", "review_due_at", "approved_at", "approved_by_user_id", "authorized_url",
            "terms_reference", "permission_basis", "authorization_status",
        ):
            batch.drop_column(name)
    with op.batch_alter_table("jobs") as batch:
        batch.drop_index("ix_jobs_dedupe_signal")
        batch.drop_index("ix_jobs_title_key")
        batch.drop_index("ix_jobs_company_key")
        batch.drop_column("title_key")
        batch.drop_column("company_key")
