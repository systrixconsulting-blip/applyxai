"""Candidate job-site logins (encrypted passwords)."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0055"
down_revision: Union[str, None] = "0054"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "job_site_logins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("site_key", sa.String(length=48), nullable=False),
        sa.Column("site_name", sa.String(length=80), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("password_ciphertext", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "site_key", name="uq_job_site_logins_user_site"),
    )
    op.create_index("ix_job_site_logins_user_id", "job_site_logins", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_job_site_logins_user_id", table_name="job_site_logins")
    op.drop_table("job_site_logins")
