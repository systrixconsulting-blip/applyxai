"""Job briefs (exact job requirement posting) and agent-run job searches."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0054"
down_revision: Union[str, None] = "0053"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _list(name: str) -> sa.Column:
    return sa.Column(name, JSON, nullable=False)


def upgrade() -> None:
    op.create_table(
        "job_briefs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("questions_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        _list("role_titles"),
        _list("must_have_skills"),
        _list("nice_to_have_skills"),
        _list("locations"),
        _list("work_settings"),
        _list("job_types"),
        _list("experience_levels"),
        _list("industries"),
        _list("companies_include"),
        _list("companies_exclude"),
        _list("sources"),
        sa.Column("experience_min", sa.Integer(), nullable=True),
        sa.Column("experience_max", sa.Integer(), nullable=True),
        sa.Column("salary_min", sa.Integer(), nullable=True),
        sa.Column("salary_max", sa.Integer(), nullable=True),
        sa.Column("salary_currency", sa.String(length=8), server_default="INR", nullable=False),
        sa.Column("notice_period_days", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("auto_apply_enabled", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("min_score", sa.Integer(), server_default="75", nullable=False),
        sa.Column("daily_cap", sa.Integer(), server_default="5", nullable=False),
        sa.Column("consent_text", sa.Text(), server_default="", nullable=False),
        sa.Column("consent_version", sa.Integer(), nullable=True),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("agent_paused", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_version", sa.Integer(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_version", sa.Integer(), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("review_note", sa.String(length=1000), server_default="", nullable=False),
        sa.Column("last_search_at", sa.DateTime(timezone=True), nullable=True),
        _list("history"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["verified_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_briefs_user_id", "job_briefs", ["user_id"], unique=True)
    op.create_index("ix_job_briefs_status", "job_briefs", ["status"])

    op.create_table(
        "job_search_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("brief_id", sa.Uuid(), nullable=False),
        sa.Column("brief_version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("staff_user_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="completed", nullable=False),
        sa.Column("auto_apply", sa.Boolean(), server_default="0", nullable=False),
        _list("sources"),
        sa.Column("scanned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("matched", sa.Integer(), server_default="0", nullable=False),
        sa.Column("prepared", sa.Integer(), server_default="0", nullable=False),
        sa.Column("applied", sa.Integer(), server_default="0", nullable=False),
        sa.Column("skipped", sa.Integer(), server_default="0", nullable=False),
        sa.Column("desktop_run_id", sa.Uuid(), nullable=True),
        _list("results"),
        _list("notes"),
        sa.ForeignKeyConstraint(["brief_id"], ["job_briefs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_search_runs_user_id", "job_search_runs", ["user_id"])
    op.create_index("ix_job_search_runs_brief_id", "job_search_runs", ["brief_id"])


def downgrade() -> None:
    op.drop_index("ix_job_search_runs_brief_id", table_name="job_search_runs")
    op.drop_index("ix_job_search_runs_user_id", table_name="job_search_runs")
    op.drop_table("job_search_runs")
    op.drop_index("ix_job_briefs_status", table_name="job_briefs")
    op.drop_index("ix_job_briefs_user_id", table_name="job_briefs")
    op.drop_table("job_briefs")
