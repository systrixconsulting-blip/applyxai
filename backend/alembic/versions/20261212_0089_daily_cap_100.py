"""Raise daily apply cap defaults to 100."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0089"
down_revision: Union[str, None] = "0088"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "job_briefs",
        "daily_cap",
        existing_type=sa.Integer(),
        server_default="100",
        existing_nullable=False,
    )
    op.alter_column(
        "career_workflows",
        "daily_cap",
        existing_type=sa.Integer(),
        server_default="100",
        existing_nullable=False,
    )
    # Existing rows keep their saved preference unless still on the old product default (5 / 20).
    op.execute(sa.text("UPDATE job_briefs SET daily_cap = 100 WHERE daily_cap IN (5)"))
    op.execute(sa.text("UPDATE career_workflows SET daily_cap = 100 WHERE daily_cap IN (5, 20)"))


def downgrade() -> None:
    op.alter_column(
        "job_briefs",
        "daily_cap",
        existing_type=sa.Integer(),
        server_default="5",
        existing_nullable=False,
    )
    op.alter_column(
        "career_workflows",
        "daily_cap",
        existing_type=sa.Integer(),
        server_default="20",
        existing_nullable=False,
    )
