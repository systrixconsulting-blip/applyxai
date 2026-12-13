"""Add institute_courses.attachments JSON for multiple media files."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0095"
down_revision: Union[str, None] = "0094"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = set()
    if bind.dialect.name == "sqlite":
        cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(institute_courses)")).fetchall()}
    if "attachments" not in cols:
        try:
            op.add_column(
                "institute_courses",
                sa.Column("attachments", sa.JSON(), server_default="[]", nullable=False),
            )
        except Exception:
            pass


def downgrade() -> None:
    try:
        op.drop_column("institute_courses", "attachments")
    except Exception:
        pass
