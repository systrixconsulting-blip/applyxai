"""Legal page advanced fields for campus site policies."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0105"
down_revision: Union[str, None] = "0104"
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

    t_cols = cols("institute_legal_pages")
    add("institute_legal_pages", "summary", sa.Column("summary", sa.Text(), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "version", sa.Column("version", sa.String(length=32), server_default="1.0", nullable=False), t_cols)
    add("institute_legal_pages", "effective_on", sa.Column("effective_on", sa.String(length=32), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "last_reviewed_on", sa.Column("last_reviewed_on", sa.String(length=32), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "legal_entity_name", sa.Column("legal_entity_name", sa.String(length=200), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "jurisdiction", sa.Column("jurisdiction", sa.String(length=120), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "contact_email", sa.Column("contact_email", sa.String(length=200), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "contact_phone", sa.Column("contact_phone", sa.String(length=40), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "seo_title", sa.Column("seo_title", sa.String(length=200), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "seo_description", sa.Column("seo_description", sa.String(length=320), server_default="", nullable=False), t_cols)
    add("institute_legal_pages", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), t_cols)


def downgrade() -> None:
    for name in (
        "details",
        "seo_description",
        "seo_title",
        "contact_phone",
        "contact_email",
        "jurisdiction",
        "legal_entity_name",
        "last_reviewed_on",
        "effective_on",
        "version",
        "summary",
    ):
        try:
            op.drop_column("institute_legal_pages", name)
        except Exception:
            pass
