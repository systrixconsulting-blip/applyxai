"""Raise daily apply cap defaults to 100."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0089"
down_revision: Union[str, None] = "0088"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _set_server_default(table: str, column: str, default: str) -> None:
    """SQLite rejects ALTER COLUMN … SET DEFAULT; batch mode rebuilds the table."""
    bind = op.get_bind()
    dialect = bind.dialect.name if bind is not None else ""
    if dialect == "sqlite":
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                column,
                existing_type=sa.Integer(),
                server_default=default,
                existing_nullable=False,
            )
    else:
        op.alter_column(
            table,
            column,
            existing_type=sa.Integer(),
            server_default=default,
            existing_nullable=False,
        )


def upgrade() -> None:
    _set_server_default("job_briefs", "daily_cap", "100")
    _set_server_default("career_workflows", "daily_cap", "100")
    # Existing rows keep their saved preference unless still on the old product default (5 / 20).
    op.execute(sa.text("UPDATE job_briefs SET daily_cap = 100 WHERE daily_cap IN (5)"))
    op.execute(sa.text("UPDATE career_workflows SET daily_cap = 100 WHERE daily_cap IN (5, 20)"))


def downgrade() -> None:
    _set_server_default("job_briefs", "daily_cap", "5")
    _set_server_default("career_workflows", "daily_cap", "20")
