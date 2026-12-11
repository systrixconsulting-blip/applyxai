"""Career workflows + platform browser/captcha settings."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0087"
down_revision: Union[str, None] = "0086"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "platform_settings",
        sa.Column("browser", sa.JSON(), server_default="{}", nullable=False),
    )
    op.create_table(
        "career_workflows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brief_id", sa.Uuid(), sa.ForeignKey("job_briefs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(32), server_default="queued", nullable=False),
        sa.Column("daily_cap", sa.Integer(), server_default="20", nullable=False),
        sa.Column("applied_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("paused", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("started_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("last_error", sa.String(500), server_default="", nullable=False),
        sa.Column("meta", sa.JSON(), server_default="{}", nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_career_workflows_candidate", "career_workflows", ["candidate_user_id"])
    op.create_index("ix_career_workflows_status", "career_workflows", ["status"])

    op.create_table(
        "career_workflow_steps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("workflow_id", sa.Uuid(), sa.ForeignKey("career_workflows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", sa.Uuid(), sa.ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("status", sa.String(32), server_default="queued", nullable=False),
        sa.Column("seq", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.String(500), server_default="", nullable=False),
        sa.Column("signup_job_id", sa.Uuid(), nullable=True),
        sa.Column("preparation_id", sa.Uuid(), nullable=True),
        sa.Column("execution_request_id", sa.Uuid(), nullable=True),
        sa.Column("mail_log_id", sa.Uuid(), nullable=True),
        sa.Column("detail", sa.JSON(), server_default="{}", nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_career_workflow_steps_workflow", "career_workflow_steps", ["workflow_id"])
    op.create_index("ix_career_workflow_steps_status", "career_workflow_steps", ["status"])


def downgrade() -> None:
    op.drop_index("ix_career_workflow_steps_status", table_name="career_workflow_steps")
    op.drop_index("ix_career_workflow_steps_workflow", table_name="career_workflow_steps")
    op.drop_table("career_workflow_steps")
    op.drop_index("ix_career_workflows_status", table_name="career_workflows")
    op.drop_index("ix_career_workflows_candidate", table_name="career_workflows")
    op.drop_table("career_workflows")
    op.drop_column("platform_settings", "browser")
