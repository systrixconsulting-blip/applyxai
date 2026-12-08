"""Job site logins: who added them and whether a test sign-in connected."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0061"
down_revision: Union[str, None] = "0060"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("job_site_logins") as batch:
        batch.add_column(sa.Column("added_by", sa.String(length=16), nullable=False, server_default="candidate"))
        batch.add_column(sa.Column("test_status", sa.String(length=16), nullable=False, server_default="untested"))
        batch.add_column(sa.Column("test_error", sa.String(length=255), nullable=False, server_default=""))
        batch.add_column(sa.Column("tested_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("job_site_logins") as batch:
        batch.drop_column("tested_at")
        batch.drop_column("test_error")
        batch.drop_column("test_status")
        batch.drop_column("added_by")
