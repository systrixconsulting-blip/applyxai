"""Job site profile completions for Master Profile → account fill."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0088"
down_revision: Union[str, None] = "0087"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_site_profile_completions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("site_key", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("percent", sa.Integer(), server_default="0", nullable=False),
        sa.Column("missing_sections", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("filled_sections", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=500), server_default="", nullable=False),
        sa.Column("evidence", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("intervention_type", sa.String(length=32), server_default="", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_id", "site_key", name="uq_job_site_profile_completions_candidate_site"),
    )
    op.create_index("ix_job_site_profile_completions_candidate_id", "job_site_profile_completions", ["candidate_id"])
    op.create_index("ix_job_site_profile_completions_site_key", "job_site_profile_completions", ["site_key"])


def downgrade() -> None:
    op.drop_index("ix_job_site_profile_completions_site_key", table_name="job_site_profile_completions")
    op.drop_index("ix_job_site_profile_completions_candidate_id", table_name="job_site_profile_completions")
    op.drop_table("job_site_profile_completions")
