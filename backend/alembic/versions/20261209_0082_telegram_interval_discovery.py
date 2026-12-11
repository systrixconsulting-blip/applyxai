"""JobSource crawl tiers + telegram_channel_posts (1.3.0)."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0082"
down_revision: Union[str, None] = "0081"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "job_sources",
        sa.Column("crawl_tier", sa.String(length=16), server_default="normal", nullable=False),
    )
    op.add_column(
        "job_sources",
        sa.Column("next_crawl_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "job_sources",
        sa.Column("last_yield_score", sa.Integer(), server_default="0", nullable=False),
    )
    op.create_index("ix_job_sources_next_crawl_at", "job_sources", ["next_crawl_at"])
    op.create_index("ix_job_sources_crawl_tier", "job_sources", ["crawl_tier"])

    op.create_table(
        "telegram_channel_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("job_source_id", sa.Uuid(), sa.ForeignKey("job_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("telegram_message_id", sa.Integer(), nullable=False),
        sa.Column("chat_id", sa.String(length=64), server_default="", nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("text", sa.Text(), server_default="", nullable=False),
        sa.Column("raw_json", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ingest_status", sa.String(length=32), server_default="pending", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chat_id", "telegram_message_id", name="uq_telegram_channel_posts_chat_msg"),
    )
    op.create_index("ix_telegram_channel_posts_source", "telegram_channel_posts", ["job_source_id"])
    op.create_index("ix_telegram_channel_posts_status", "telegram_channel_posts", ["ingest_status"])


def downgrade() -> None:
    op.drop_index("ix_telegram_channel_posts_status", table_name="telegram_channel_posts")
    op.drop_index("ix_telegram_channel_posts_source", table_name="telegram_channel_posts")
    op.drop_table("telegram_channel_posts")
    op.drop_index("ix_job_sources_crawl_tier", table_name="job_sources")
    op.drop_index("ix_job_sources_next_crawl_at", table_name="job_sources")
    op.drop_column("job_sources", "last_yield_score")
    op.drop_column("job_sources", "next_crawl_at")
    op.drop_column("job_sources", "crawl_tier")
