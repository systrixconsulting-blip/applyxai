"""Social media sources catalogue (Facebook / Instagram / Telegram / LinkedIn)."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0085"
down_revision: Union[str, None] = "0084"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "social_media_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("source_kind", sa.String(length=32), nullable=False, server_default="group"),
        sa.Column("name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("url", sa.String(length=1024), nullable=False, server_default=""),
        sa.Column("url_key", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("attestation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("rejection_reason", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url_key", name="uq_social_media_sources_url_key"),
    )
    op.create_index("ix_social_media_sources_platform", "social_media_sources", ["platform"])
    op.create_index("ix_social_media_sources_status", "social_media_sources", ["status"])
    op.create_index("ix_social_media_sources_url_key", "social_media_sources", ["url_key"])
    op.create_index("ix_social_media_sources_created_by_user_id", "social_media_sources", ["created_by_user_id"])
    op.create_index("ix_social_media_sources_approved_by_user_id", "social_media_sources", ["approved_by_user_id"])


def downgrade() -> None:
    op.drop_index("ix_social_media_sources_approved_by_user_id", table_name="social_media_sources")
    op.drop_index("ix_social_media_sources_created_by_user_id", table_name="social_media_sources")
    op.drop_index("ix_social_media_sources_url_key", table_name="social_media_sources")
    op.drop_index("ix_social_media_sources_status", table_name="social_media_sources")
    op.drop_index("ix_social_media_sources_platform", table_name="social_media_sources")
    op.drop_table("social_media_sources")
