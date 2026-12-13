"""Parent link relationship + details fields."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0102"
down_revision: Union[str, None] = "0101"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    def cols(table: str) -> set[str]:
        if bind.dialect.name == "sqlite":
            return {row[1] for row in bind.execute(sa.text(f"PRAGMA table_info({table})")).fetchall()}
        return set()

    def add(table: str, name: str, col: sa.Column, existing: set[str]) -> None:
        if name in existing:
            return
        try:
            op.add_column(table, col)
        except Exception:
            pass

    t_cols = cols("institute_parent_links")
    add(
        "institute_parent_links",
        "relationship",
        sa.Column("relationship", sa.String(length=40), server_default="guardian", nullable=False),
        t_cols,
    )
    add(
        "institute_parent_links",
        "details",
        sa.Column("details", sa.JSON(), server_default="{}", nullable=False),
        t_cols,
    )


def downgrade() -> None:
    for name in ("details", "relationship"):
        try:
            op.drop_column("institute_parent_links", name)
        except Exception:
            pass
