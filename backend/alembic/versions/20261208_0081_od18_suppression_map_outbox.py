"""OD-18 outreach suppressions + CRM identity map scaffold + domain outbox (OD-17)."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0081"
down_revision: Union[str, None] = "0080"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "institute_outreach_suppressions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("lead_id", sa.Uuid(), sa.ForeignKey("institute_leads.id", ondelete="CASCADE"), nullable=True),
        sa.Column("email_normalized", sa.String(length=255), server_default="", nullable=False),
        sa.Column("phone_normalized", sa.String(length=32), server_default="", nullable=False),
        sa.Column("channels", sa.String(length=32), server_default="all", nullable=False),
        sa.Column("reason", sa.String(length=255), server_default="", nullable=False),
        sa.Column("source", sa.String(length=64), server_default="admin", nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_outreach_suppressions_lead_id", "institute_outreach_suppressions", ["lead_id"])
    op.create_index("ix_outreach_suppressions_email", "institute_outreach_suppressions", ["email_normalized"])
    op.create_index("ix_outreach_suppressions_phone", "institute_outreach_suppressions", ["phone_normalized"])
    op.create_index("ix_outreach_suppressions_active", "institute_outreach_suppressions", ["active"])

    op.create_table(
        "crm_entity_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("left_entity_type", sa.String(length=64), nullable=False),
        sa.Column("left_entity_id", sa.String(length=64), nullable=False),
        sa.Column("right_entity_type", sa.String(length=64), nullable=False),
        sa.Column("right_entity_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="proposed", nullable=False),
        sa.Column("policy_version", sa.String(length=64), server_default="", nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("confirmed_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("meta", sa.JSON(), server_default="{}", nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_crm_entity_links_status", "crm_entity_links", ["status"])
    op.create_index("ix_crm_entity_links_left", "crm_entity_links", ["left_entity_type", "left_entity_id"])
    op.create_index("ix_crm_entity_links_right", "crm_entity_links", ["right_entity_type", "right_entity_id"])

    op.create_table(
        "domain_outbox",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("topic", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), server_default="{}", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=500), server_default="", nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_domain_outbox_idempotency"),
    )
    op.create_index("ix_domain_outbox_status", "domain_outbox", ["status"])
    op.create_index("ix_domain_outbox_topic", "domain_outbox", ["topic"])


def downgrade() -> None:
    op.drop_index("ix_domain_outbox_topic", table_name="domain_outbox")
    op.drop_index("ix_domain_outbox_status", table_name="domain_outbox")
    op.drop_table("domain_outbox")
    op.drop_index("ix_crm_entity_links_right", table_name="crm_entity_links")
    op.drop_index("ix_crm_entity_links_left", table_name="crm_entity_links")
    op.drop_index("ix_crm_entity_links_status", table_name="crm_entity_links")
    op.drop_table("crm_entity_links")
    op.drop_index("ix_outreach_suppressions_active", table_name="institute_outreach_suppressions")
    op.drop_index("ix_outreach_suppressions_phone", table_name="institute_outreach_suppressions")
    op.drop_index("ix_outreach_suppressions_email", table_name="institute_outreach_suppressions")
    op.drop_index("ix_outreach_suppressions_lead_id", table_name="institute_outreach_suppressions")
    op.drop_table("institute_outreach_suppressions")
