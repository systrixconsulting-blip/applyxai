"""Advanced institute course catalogue fields + details JSON."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0096"
down_revision: Union[str, None] = "0095"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = set()
    if bind.dialect.name == "sqlite":
        cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(institute_courses)")).fetchall()}

    def add(name: str, col: sa.Column) -> None:
        if name in cols:
            return
        try:
            op.add_column("institute_courses", col)
        except Exception:
            pass

    add("course_code", sa.Column("course_code", sa.String(length=64), server_default="", nullable=False))
    add("category", sa.Column("category", sa.String(length=120), server_default="", nullable=False))
    add("subcategory", sa.Column("subcategory", sa.String(length=120), server_default="", nullable=False))
    add("course_type", sa.Column("course_type", sa.String(length=64), server_default="", nullable=False))
    add("level", sa.Column("level", sa.String(length=64), server_default="", nullable=False))
    add("visibility", sa.Column("visibility", sa.String(length=16), server_default="public", nullable=False))
    add("details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False))

    try:
        op.create_index("ix_institute_courses_course_code", "institute_courses", ["course_code"])
    except Exception:
        pass


def downgrade() -> None:
    for name in ("details", "visibility", "level", "course_type", "subcategory", "category", "course_code"):
        try:
            op.drop_column("institute_courses", name)
        except Exception:
            pass
