"""Advanced institute assessment catalogue fields + details JSON."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0099"
down_revision: Union[str, None] = "0098"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    def table_cols(table: str) -> set[str]:
        if bind.dialect.name == "sqlite":
            return {row[1] for row in bind.execute(sa.text(f"PRAGMA table_info({table})")).fetchall()}
        return set()

    def add(table: str, name: str, col: sa.Column, cols: set[str]) -> None:
        if name in cols:
            return
        try:
            op.add_column(table, col)
        except Exception:
            pass

    a_cols = table_cols("institute_assessments")
    add("institute_assessments", "assessment_code", sa.Column("assessment_code", sa.String(length=64), server_default="", nullable=False), a_cols)
    add("institute_assessments", "assessment_type", sa.Column("assessment_type", sa.String(length=64), server_default="", nullable=False), a_cols)
    add("institute_assessments", "category", sa.Column("category", sa.String(length=120), server_default="", nullable=False), a_cols)
    add("institute_assessments", "difficulty", sa.Column("difficulty", sa.String(length=32), server_default="", nullable=False), a_cols)
    add("institute_assessments", "language", sa.Column("language", sa.String(length=40), server_default="English", nullable=False), a_cols)
    add("institute_assessments", "trainer_id", sa.Column("trainer_id", sa.Uuid(), nullable=True), a_cols)
    add("institute_assessments", "location_id", sa.Column("location_id", sa.Uuid(), nullable=True), a_cols)
    add("institute_assessments", "starts_at", sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True), a_cols)
    add("institute_assessments", "ends_at", sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True), a_cols)
    add("institute_assessments", "total_marks", sa.Column("total_marks", sa.Integer(), server_default="0", nullable=False), a_cols)
    add("institute_assessments", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), a_cols)
    try:
        op.create_index("ix_institute_assessments_assessment_code", "institute_assessments", ["assessment_code"])
    except Exception:
        pass

    q_cols = table_cols("institute_assessment_questions")
    add("institute_assessment_questions", "question_type", sa.Column("question_type", sa.String(length=40), server_default="mcq", nullable=False), q_cols)
    add("institute_assessment_questions", "title", sa.Column("title", sa.String(length=200), server_default="", nullable=False), q_cols)
    add("institute_assessment_questions", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), q_cols)


def downgrade() -> None:
    for name in (
        "details", "total_marks", "ends_at", "starts_at", "location_id", "trainer_id",
        "language", "difficulty", "category", "assessment_type", "assessment_code",
    ):
        try:
            op.drop_column("institute_assessments", name)
        except Exception:
            pass
    for name in ("details", "title", "question_type"):
        try:
            op.drop_column("institute_assessment_questions", name)
        except Exception:
            pass
