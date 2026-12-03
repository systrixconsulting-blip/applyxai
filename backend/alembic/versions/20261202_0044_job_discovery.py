"""Job discovery sources, runs, and catalogue fields.

Revision ID: 0044
Revises: 0043

Adds nullable catalogue columns and discovery tables.
Downgrade drops the new tables and columns. It does not delete job rows.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0044"
down_revision: Union[str, None] = "0043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("listing_status", sa.String(length=32), server_default="active", nullable=False))
        batch.add_column(sa.Column("canonical_job_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("country", sa.String(length=80), server_default="", nullable=False))
        batch.add_column(sa.Column("city", sa.String(length=120), server_default="", nullable=False))
        batch.add_column(sa.Column("employer_website", sa.String(length=1024), server_default="", nullable=False))
        batch.add_column(sa.Column("application_url", sa.String(length=1024), server_default="", nullable=False))
        batch.add_column(sa.Column("responsibilities", sa.Text(), server_default="", nullable=False))
        batch.add_column(sa.Column("required_skills", JSON, server_default=sa.text("'[]'"), nullable=False))
        batch.add_column(sa.Column("preferred_skills", JSON, server_default=sa.text("'[]'"), nullable=False))
        batch.add_column(sa.Column("experience_min", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("experience_max", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("salary_currency", sa.String(length=8), server_default="", nullable=False))
        batch.add_column(sa.Column("salary_period", sa.String(length=16), server_default="", nullable=False))
        batch.add_column(sa.Column("education", sa.String(length=255), server_default="", nullable=False))
        batch.add_column(sa.Column("industry", sa.String(length=120), server_default="", nullable=False))
        batch.add_column(sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("last_refreshed_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("completeness", sa.Integer(), server_default="0", nullable=False))
        batch.add_column(sa.Column("verification_status", sa.String(length=32), server_default="unverified", nullable=False))
        batch.create_foreign_key("fk_jobs_canonical_job_id_jobs", "jobs", ["canonical_job_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_jobs_listing_status", ["listing_status"])
        batch.create_index("ix_jobs_canonical_job_id", ["canonical_job_id"])
    op.create_table(
        "job_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("access_method", sa.String(length=64), nullable=False),
        sa.Column("permission_status", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("capabilities", JSON, nullable=False),
        sa.Column("settings", JSON, nullable=False),
        sa.Column("secret_ciphertext", sa.Text(), server_default="", nullable=False),
        sa.Column("rate_limit_per_minute", sa.Integer(), server_default="30", nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failure_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=255), server_default="", nullable=False),
        sa.Column("discovered_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("duplicate_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failure_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rate_limit_count", sa.Integer(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key"),
    )
    op.create_table(
        "job_discovery_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("jobs_discovered", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_updated", sa.Integer(), server_default="0", nullable=False),
        sa.Column("jobs_rejected", sa.Integer(), server_default="0", nullable=False),
        sa.Column("duplicates", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expired", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failure_category", sa.String(length=64), server_default="", nullable=False),
        sa.Column("error_message", sa.String(length=255), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["job_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_job_discovery_runs_source_id", "job_discovery_runs", ["source_id"])
    op.create_index("ix_job_discovery_runs_status", "job_discovery_runs", ["status"])
    op.create_table(
        "job_matches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Integer(), server_default="0", nullable=False),
        sa.Column("matched_skills", JSON, nullable=False),
        sa.Column("missing_skills", JSON, nullable=False),
        sa.Column("experience_compatibility", sa.String(length=32), nullable=False),
        sa.Column("location_compatibility", sa.String(length=32), nullable=False),
        sa.Column("education_compatibility", sa.String(length=32), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("engine_version", sa.String(length=32), nullable=False),
        sa.Column("matched_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "job_id", name="uq_job_matches_user_job"),
    )
    op.create_index("ix_job_matches_user_id", "job_matches", ["user_id"])
    op.create_index("ix_job_matches_job_id", "job_matches", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_job_matches_job_id", table_name="job_matches")
    op.drop_index("ix_job_matches_user_id", table_name="job_matches")
    op.drop_table("job_matches")
    op.drop_index("ix_job_discovery_runs_status", table_name="job_discovery_runs")
    op.drop_index("ix_job_discovery_runs_source_id", table_name="job_discovery_runs")
    op.drop_table("job_discovery_runs")
    op.drop_table("job_sources")
    with op.batch_alter_table("jobs") as batch:
        batch.drop_index("ix_jobs_canonical_job_id")
        batch.drop_index("ix_jobs_listing_status")
        batch.drop_constraint("fk_jobs_canonical_job_id_jobs", type_="foreignkey")
        for name in (
            "verification_status", "completeness", "last_refreshed_at", "expires_at", "posted_at", "industry",
            "education", "salary_period", "salary_currency", "experience_max", "experience_min", "preferred_skills",
            "required_skills", "responsibilities", "application_url", "employer_website", "city", "country",
            "canonical_job_id", "listing_status",
        ):
            batch.drop_column(name)
