"""Company website, location, industry and about on the directory profile."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0066"
down_revision: Union[str, None] = "0065"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("company_directory_profiles") as batch:
        batch.add_column(sa.Column("website", sa.String(length=512), nullable=False, server_default=""))
        batch.add_column(sa.Column("location", sa.String(length=255), nullable=False, server_default=""))
        batch.add_column(sa.Column("industry", sa.String(length=255), nullable=False, server_default=""))
        batch.add_column(sa.Column("about", sa.Text(), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("company_directory_profiles") as batch:
        batch.drop_column("about")
        batch.drop_column("industry")
        batch.drop_column("location")
        batch.drop_column("website")
