"""Track new companies created during a discovery run."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0086"
down_revision: Union[str, None] = "0085"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "job_discovery_runs",
        sa.Column("companies_created", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("job_discovery_runs", "companies_created")
