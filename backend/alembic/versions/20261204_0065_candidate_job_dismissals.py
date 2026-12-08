"""Jobs an agent removed from a candidate's list because they do not fit what the candidate asked for."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0065"
down_revision: Union[str, None] = "0064"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "candidate_job_dismissals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", sa.Uuid(), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("staff_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reason", sa.String(length=255), nullable=False, server_default=""),
        sa.UniqueConstraint("user_id", "job_id", name="uq_candidate_job_dismissal"),
    )
    op.create_index("ix_candidate_job_dismissals_user_id", "candidate_job_dismissals", ["user_id"])
    op.create_index("ix_candidate_job_dismissals_job_id", "candidate_job_dismissals", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_candidate_job_dismissals_job_id", table_name="candidate_job_dismissals")
    op.drop_index("ix_candidate_job_dismissals_user_id", table_name="candidate_job_dismissals")
    op.drop_table("candidate_job_dismissals")
