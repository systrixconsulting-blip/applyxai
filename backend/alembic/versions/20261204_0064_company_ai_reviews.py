"""AI company review: one review per employer, and the AI part of each job verdict."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0064"
down_revision: Union[str, None] = "0063"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "company_ai_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("company_key", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("verdict", sa.String(length=16), nullable=False, server_default="doubt"),
        sa.Column("confidence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("legitimacy", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recognised", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("company_type", sa.String(length=32), nullable=False, server_default="unknown"),
        sa.Column("official_domains", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("reasons", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("red_flags", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("model", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_company_ai_reviews_company_key", "company_ai_reviews", ["company_key"], unique=True)
    op.create_index("ix_company_ai_reviews_checked_at", "company_ai_reviews", ["checked_at"])
    with op.batch_alter_table("job_verifications") as batch:
        batch.add_column(sa.Column("ai_review_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("ai_summary", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("ai_confidence", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("ai_company_type", sa.String(length=32), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("job_verifications") as batch:
        batch.drop_column("ai_company_type")
        batch.drop_column("ai_confidence")
        batch.drop_column("ai_summary")
        batch.drop_column("ai_review_at")
    op.drop_index("ix_company_ai_reviews_checked_at", table_name="company_ai_reviews")
    op.drop_index("ix_company_ai_reviews_company_key", table_name="company_ai_reviews")
    op.drop_table("company_ai_reviews")
