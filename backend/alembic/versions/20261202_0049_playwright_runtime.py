"""Playwright worker lease columns. No new queue table."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0049"
down_revision: Union[str, None] = "0048"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("application_execution_requests", sa.Column("lease_owner", sa.String(64), nullable=False, server_default=""))
    op.add_column("application_execution_requests", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "application_execution_requests",
        sa.Column("simulated_confirmation", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("application_execution_attempts", sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("application_execution_attempts", sa.Column("lease_token", sa.String(64), nullable=False, server_default=""))
    op.add_column("browser_workers", sa.Column("process_id", sa.Integer(), nullable=True))
    op.add_column("browser_workers", sa.Column("runtime_engine", sa.String(32), nullable=False, server_default=""))
    op.add_column("browser_workers", sa.Column("runtime_version", sa.String(32), nullable=False, server_default=""))
    op.add_column("browser_workers", sa.Column("browser_version", sa.String(64), nullable=False, server_default=""))
    op.add_column("browser_workers", sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("browser_workers", sa.Column("crashed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("browser_workers", "crashed_at")
    op.drop_column("browser_workers", "failure_count")
    op.drop_column("browser_workers", "browser_version")
    op.drop_column("browser_workers", "runtime_version")
    op.drop_column("browser_workers", "runtime_engine")
    op.drop_column("browser_workers", "process_id")
    op.drop_column("application_execution_attempts", "lease_token")
    op.drop_column("application_execution_attempts", "heartbeat_at")
    op.drop_column("application_execution_requests", "simulated_confirmation")
    op.drop_column("application_execution_requests", "lease_expires_at")
    op.drop_column("application_execution_requests", "lease_owner")
