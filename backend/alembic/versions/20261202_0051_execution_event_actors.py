"""Record actor type and worker name on execution events."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0051"
down_revision: Union[str, None] = "0050"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("application_execution_events", sa.Column("actor_type", sa.String(32), nullable=False, server_default=""))
    op.add_column("application_execution_events", sa.Column("worker_name", sa.String(64), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("application_execution_events", "worker_name")
    op.drop_column("application_execution_events", "actor_type")
