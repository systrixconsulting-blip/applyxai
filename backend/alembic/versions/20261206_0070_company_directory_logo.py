"""Company directory logo_url for employer marks."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0070"
down_revision: Union[str, None] = "0069"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("company_directory_profiles") as batch:
        batch.add_column(sa.Column("logo_url", sa.String(length=512), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("company_directory_profiles") as batch:
        batch.drop_column("logo_url")
