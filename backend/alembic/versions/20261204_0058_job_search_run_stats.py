"""Job search run stats: jobs searched, companies found and a per-source breakdown."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0058"
down_revision: Union[str, None] = "0057"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("job_search_runs") as batch:
        batch.add_column(sa.Column("jobs_found", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("companies_found", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("source_stats", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("job_search_runs") as batch:
        batch.drop_column("source_stats")
        batch.drop_column("companies_found")
        batch.drop_column("jobs_found")
