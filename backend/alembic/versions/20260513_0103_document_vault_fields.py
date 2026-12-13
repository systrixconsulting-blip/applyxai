"""Document vault status, dates, visibility, and details."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0103"
down_revision: Union[str, None] = "0102"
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

    t_cols = cols("institute_documents")
    add("institute_documents", "description", sa.Column("description", sa.Text(), server_default="", nullable=False), t_cols)
    add("institute_documents", "status", sa.Column("status", sa.String(length=16), server_default="active", nullable=False), t_cols)
    add("institute_documents", "issued_on", sa.Column("issued_on", sa.String(length=10), server_default="", nullable=False), t_cols)
    add("institute_documents", "expires_on", sa.Column("expires_on", sa.String(length=10), server_default="", nullable=False), t_cols)
    add("institute_documents", "visibility", sa.Column("visibility", sa.String(length=32), server_default="staff", nullable=False), t_cols)
    add("institute_documents", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), t_cols)


def downgrade() -> None:
    for name in ("details", "visibility", "expires_on", "issued_on", "status", "description"):
        try:
            op.drop_column("institute_documents", name)
        except Exception:
            pass
