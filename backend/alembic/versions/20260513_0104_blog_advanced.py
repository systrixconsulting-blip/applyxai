"""Blog post author, SEO, status, gallery details."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0104"
down_revision: Union[str, None] = "0103"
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

    t_cols = cols("institute_blog_posts")
    add("institute_blog_posts", "author_name", sa.Column("author_name", sa.String(length=120), server_default="", nullable=False), t_cols)
    add("institute_blog_posts", "category", sa.Column("category", sa.String(length=80), server_default="", nullable=False), t_cols)
    add("institute_blog_posts", "status", sa.Column("status", sa.String(length=16), server_default="draft", nullable=False), t_cols)
    add("institute_blog_posts", "seo_title", sa.Column("seo_title", sa.String(length=200), server_default="", nullable=False), t_cols)
    add("institute_blog_posts", "seo_description", sa.Column("seo_description", sa.String(length=320), server_default="", nullable=False), t_cols)
    add("institute_blog_posts", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), t_cols)


def downgrade() -> None:
    for name in ("details", "seo_description", "seo_title", "status", "category", "author_name"):
        try:
            op.drop_column("institute_blog_posts", name)
        except Exception:
            pass
