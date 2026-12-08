"""Job description capture: where the JD came from and when it was read from the job link."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0060"
down_revision: Union[str, None] = "0059"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("jd_status", sa.String(length=16), nullable=False, server_default=""))
        batch.add_column(sa.Column("jd_source", sa.String(length=16), nullable=False, server_default=""))
        batch.add_column(sa.Column("jd_error", sa.String(length=255), nullable=False, server_default=""))
        batch.add_column(sa.Column("jd_captured_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.drop_column("jd_captured_at")
        batch.drop_column("jd_error")
        batch.drop_column("jd_source")
        batch.drop_column("jd_status")
