"""Orders (checkout v2), finance ledger, Connect MVP, Lever/Ashby destinations."""

import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0072"
down_revision: Union[str, None] = "0071"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("order_number", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="draft", nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("subtotal_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tax_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), server_default="", nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=True),
        sa.Column("provider", sa.String(length=32), server_default="", nullable=False),
        sa.Column("provider_ref", sa.String(length=128), server_default="", nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detail", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_number"),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_orders_user_idempotency"),
    )
    op.create_index("ix_orders_user_id", "orders", ["user_id"])
    op.create_index("ix_orders_status", "orders", ["status"])
    op.create_index("ix_orders_order_number", "orders", ["order_number"])
    op.create_index("ix_orders_payment_id", "orders", ["payment_id"])

    op.create_table(
        "order_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=True),
        sa.Column("product_price_id", sa.Uuid(), nullable=True),
        sa.Column("sku", sa.String(length=64), server_default="", nullable=False),
        sa.Column("name", sa.String(length=200), server_default="", nullable=False),
        sa.Column("quantity", sa.Integer(), server_default="1", nullable=False),
        sa.Column("unit_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tax_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("fulfilment_type", sa.String(length=32), server_default="entitlement_activation", nullable=False),
        sa.Column("fulfilment_status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("snapshot", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_price_id"], ["product_prices.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    op.create_index("ix_order_items_product_id", "order_items", ["product_id"])
    op.create_index("ix_order_items_fulfilment_status", "order_items", ["fulfilment_status"])

    op.create_table(
        "order_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.String(length=32), server_default="", nullable=False),
        sa.Column("to_status", sa.String(length=32), server_default="", nullable=False),
        sa.Column("reason", sa.String(length=255), server_default="", nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_events_order_id", "order_events", ["order_id"])

    op.create_table(
        "fulfilment_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=False),
        sa.Column("handler", sa.String(length=64), server_default="entitlement_activation", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="queued", nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), server_default="", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_message", sa.String(length=500), server_default="", nullable=False),
        sa.Column("result", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_item_id"], ["order_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_fulfilment_jobs_idempotency"),
    )
    op.create_index("ix_fulfilment_jobs_order_id", "fulfilment_jobs", ["order_id"])
    op.create_index("ix_fulfilment_jobs_order_item_id", "fulfilment_jobs", ["order_item_id"])
    op.create_index("ix_fulfilment_jobs_status", "fulfilment_jobs", ["status"])

    op.create_table(
        "finance_ledger_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("entry_number", sa.String(length=40), nullable=False),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("debit_account", sa.String(length=64), nullable=False),
        sa.Column("credit_account", sa.String(length=64), nullable=False),
        sa.Column("amount_cents", sa.Integer(), server_default="0", nullable=False),
        sa.Column("memo", sa.String(length=500), server_default="", nullable=False),
        sa.Column("source_type", sa.String(length=32), server_default="", nullable=False),
        sa.Column("source_id", sa.String(length=64), server_default="", nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), server_default="", nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entry_number"),
        sa.UniqueConstraint("idempotency_key", name="uq_finance_ledger_idempotency"),
    )
    op.create_index("ix_finance_ledger_entries_entry_number", "finance_ledger_entries", ["entry_number"])
    op.create_index("ix_finance_ledger_entries_posted_at", "finance_ledger_entries", ["posted_at"])
    op.create_index("ix_finance_ledger_entries_debit_account", "finance_ledger_entries", ["debit_account"])
    op.create_index("ix_finance_ledger_entries_credit_account", "finance_ledger_entries", ["credit_account"])
    op.create_index("ix_finance_ledger_entries_source_type", "finance_ledger_entries", ["source_type"])
    op.create_index("ix_finance_ledger_entries_source_id", "finance_ledger_entries", ["source_id"])

    op.create_table(
        "connect_channels",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("slug", sa.String(length=64), server_default="", nullable=False),
        sa.Column("name", sa.String(length=120), server_default="", nullable=False),
        sa.Column("kind", sa.String(length=32), server_default="internal", nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("is_archived", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_connect_channels_slug"),
    )
    op.create_index("ix_connect_channels_candidate_user_id", "connect_channels", ["candidate_user_id"])

    op.create_table(
        "connect_channel_members",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("channel_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=32), server_default="member", nullable=False),
        sa.Column("is_ai", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["channel_id"], ["connect_channels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("channel_id", "user_id", name="uq_connect_channel_member"),
    )
    op.create_index("ix_connect_channel_members_channel_id", "connect_channel_members", ["channel_id"])
    op.create_index("ix_connect_channel_members_user_id", "connect_channel_members", ["user_id"])

    op.create_table(
        "connect_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("channel_id", sa.Uuid(), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), server_default="", nullable=False),
        sa.Column("is_ai", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_internal_note", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["channel_id"], ["connect_channels.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_connect_messages_channel_id", "connect_messages", ["channel_id"])
    op.create_index("ix_connect_messages_author_user_id", "connect_messages", ["author_user_id"])

    _seed_ats_destinations()


def _seed_ats_destinations() -> None:
    conn = op.get_bind()
    now = datetime.now(timezone.utc)
    destinations = sa.table(
        "application_destinations",
        sa.column("id", sa.Uuid()),
        sa.column("host", sa.String()),
        sa.column("employer_name", sa.String()),
        sa.column("display_name", sa.String()),
        sa.column("provider_name", sa.String()),
        sa.column("capability", sa.String()),
        sa.column("integration_method", sa.String()),
        sa.column("permission_status", sa.String()),
        sa.column("operations", sa.String()),
        sa.column("data_categories", sa.String()),
        sa.column("mock_only", sa.Boolean()),
        sa.column("automation_allowed", sa.Boolean()),
        sa.column("enabled", sa.Boolean()),
        sa.column("human_intervention", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    seeds = [
        ("jobs.lever.co", "Lever", "55555555-5555-5555-8555-555555555555"),
        ("jobs.ashbyhq.com", "Ashby", "66666666-6666-6666-8666-666666666666"),
    ]
    rows = []
    for host, name, uid in seeds:
        existing = conn.execute(
            sa.text("SELECT id FROM application_destinations WHERE host = :h LIMIT 1"),
            {"h": host},
        ).fetchone()
        if existing is not None:
            continue
        rows.append({
            "id": uuid.UUID(uid),
            "host": host,
            "employer_name": name,
            "display_name": name,
            "provider_name": name,
            "capability": "authorized_browser",
            "integration_method": "authorized_browser",
            "permission_status": "pending_review",
            "operations": "",
            "data_categories": "job_reference,resume_reference,candidate_contact",
            "mock_only": False,
            "automation_allowed": False,
            "enabled": False,
            "human_intervention": True,
            "created_at": now,
            "updated_at": now,
        })
    if rows:
        op.bulk_insert(destinations, rows)


def downgrade() -> None:
    op.drop_table("connect_messages")
    op.drop_table("connect_channel_members")
    op.drop_table("connect_channels")
    op.drop_table("finance_ledger_entries")
    op.drop_table("fulfilment_jobs")
    op.drop_table("order_events")
    op.drop_table("order_items")
    op.drop_table("orders")
    op.execute(
        sa.text(
            "DELETE FROM application_destinations WHERE host IN ('jobs.lever.co', 'jobs.ashbyhq.com') "
            "AND id IN ('55555555-5555-5555-8555-555555555555', '66666666-6666-6666-8666-666666666666')"
        )
    )
