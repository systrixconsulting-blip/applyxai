"""Job site auto-signup jobs."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0071"
down_revision: Union[str, None] = "0070"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_site_signup_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("site_key", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="queued", nullable=False),
        sa.Column("step", sa.String(length=64), server_default="", nullable=False),
        sa.Column("error_summary", sa.String(length=500), server_default="", nullable=False),
        sa.Column("password_ciphertext", sa.Text(), server_default="", nullable=False),
        sa.Column("username", sa.String(length=255), server_default="", nullable=False),
        sa.Column("staff_user_id", sa.Uuid(), nullable=True),
        sa.Column("otp_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("chat_message_id", sa.Uuid(), nullable=True),
        sa.Column("detail", sa.Text(), server_default="", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_job_site_signup_jobs_candidate_user_id", "job_site_signup_jobs", ["candidate_user_id"])
    op.create_index("ix_job_site_signup_jobs_site_key", "job_site_signup_jobs", ["site_key"])
    op.create_index("ix_job_site_signup_jobs_status", "job_site_signup_jobs", ["status"])


def downgrade() -> None:
    op.drop_index("ix_job_site_signup_jobs_status", table_name="job_site_signup_jobs")
    op.drop_index("ix_job_site_signup_jobs_site_key", table_name="job_site_signup_jobs")
    op.drop_index("ix_job_site_signup_jobs_candidate_user_id", table_name="job_site_signup_jobs")
    op.drop_table("job_site_signup_jobs")
