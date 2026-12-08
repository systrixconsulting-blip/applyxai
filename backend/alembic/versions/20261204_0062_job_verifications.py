"""Job verification: strict genuine / doubt / scam verdict per job posting."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0062"
down_revision: Union[str, None] = "0061"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_verifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("job_id", sa.Uuid(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("verdict", sa.String(length=16), nullable=False, server_default="doubt"),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("red_flags", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("positive_signals", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("fingerprint", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("decision_note", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("decided_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_job_verifications_job_id", "job_verifications", ["job_id"], unique=True)
    op.create_index("ix_job_verifications_verdict", "job_verifications", ["verdict"])
    op.create_index("ix_job_verifications_checked_at", "job_verifications", ["checked_at"])


def downgrade() -> None:
    op.drop_index("ix_job_verifications_checked_at", table_name="job_verifications")
    op.drop_index("ix_job_verifications_verdict", table_name="job_verifications")
    op.drop_index("ix_job_verifications_job_id", table_name="job_verifications")
    op.drop_table("job_verifications")
