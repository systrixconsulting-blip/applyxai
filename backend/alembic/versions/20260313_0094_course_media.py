"""Add course video_url and brochure_pdf_url media columns."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0094"
down_revision: Union[str, None] = "0093"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = set()
    if bind.dialect.name == "sqlite":
        cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(institute_courses)")).fetchall()}
    if "video_url" not in cols:
        try:
            op.add_column("institute_courses", sa.Column("video_url", sa.String(length=500), server_default="", nullable=False))
        except Exception:
            pass
    if "brochure_pdf_url" not in cols:
        try:
            op.add_column(
                "institute_courses",
                sa.Column("brochure_pdf_url", sa.String(length=500), server_default="", nullable=False),
            )
        except Exception:
            pass


def downgrade() -> None:
    try:
        op.drop_column("institute_courses", "brochure_pdf_url")
    except Exception:
        pass
    try:
        op.drop_column("institute_courses", "video_url")
    except Exception:
        pass
