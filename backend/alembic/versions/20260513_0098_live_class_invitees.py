"""Live class invitee list + agenda notes."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0098"
down_revision: Union[str, None] = "0097"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = set()
    if bind.dialect.name == "sqlite":
        cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(institute_live_classes)")).fetchall()}

    def add(name: str, col: sa.Column) -> None:
        if name in cols:
            return
        try:
            op.add_column("institute_live_classes", col)
        except Exception:
            pass

    add("invitee_user_ids", sa.Column("invitee_user_ids", sa.JSON(), server_default="[]", nullable=False))
    add("agenda", sa.Column("agenda", sa.Text(), server_default="", nullable=False))
    add("meeting_mode", sa.Column("meeting_mode", sa.String(length=16), server_default="online", nullable=False))


def downgrade() -> None:
    for name in ("meeting_mode", "agenda", "invitee_user_ids"):
        try:
            op.drop_column("institute_live_classes", name)
        except Exception:
            pass
