"""Advanced institute event fields + details JSON."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0100"
down_revision: Union[str, None] = "0099"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = set()
    if bind.dialect.name == "sqlite":
        cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(institute_events)")).fetchall()}

    def add(name: str, col: sa.Column) -> None:
        if name in cols:
            return
        try:
            op.add_column("institute_events", col)
        except Exception:
            pass

    add("event_code", sa.Column("event_code", sa.String(length=64), server_default="", nullable=False))
    add("event_type", sa.Column("event_type", sa.String(length=64), server_default="", nullable=False))
    add("category", sa.Column("category", sa.String(length=120), server_default="", nullable=False))
    add("cover_url", sa.Column("cover_url", sa.String(length=500), server_default="", nullable=False))
    add("meeting_url", sa.Column("meeting_url", sa.String(length=500), server_default="", nullable=False))
    add("venue", sa.Column("venue", sa.String(length=255), server_default="", nullable=False))
    add("status", sa.Column("status", sa.String(length=16), server_default="draft", nullable=False))
    add("capacity", sa.Column("capacity", sa.Integer(), server_default="0", nullable=False))
    add("details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False))
    try:
        op.create_index("ix_institute_events_event_code", "institute_events", ["event_code"])
        op.create_index("ix_institute_events_status", "institute_events", ["status"])
    except Exception:
        pass


def downgrade() -> None:
    for name in (
        "details", "capacity", "status", "venue", "meeting_url", "cover_url",
        "category", "event_type", "event_code",
    ):
        try:
            op.drop_column("institute_events", name)
        except Exception:
            pass
