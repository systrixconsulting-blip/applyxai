"""Institute domain registry, challenges, history, certificates, and audit institute id.

Revision ID: 0042
Revises: 0041
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0042"
down_revision: Union[str, None] = "0041"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _enum(name: str, values: tuple[str, ...]) -> sa.Enum:
    return sa.Enum(
        *values,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
    )


def upgrade() -> None:
    with op.batch_alter_table("admin_actions") as batch:
        batch.add_column(sa.Column("institute_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_admin_actions_institute_id_institutes",
            "institutes",
            ["institute_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_admin_actions_institute_id", ["institute_id"])

    op.create_table(
        "institute_domains",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("hostname", sa.String(length=253), nullable=False),
        sa.Column("domain_type", _enum("institute_domain_type", ("platform_subdomain", "custom_apex", "custom_subdomain")), nullable=False),
        sa.Column("verification_status", _enum("institute_domain_verification_status", (
            "not_required", "pending", "verification_pending", "verified", "expired", "failed", "revoked",
        )), nullable=False),
        sa.Column("routing_status", _enum("institute_domain_routing_status", (
            "not_configured", "pending", "ready", "failed", "suspended",
        )), nullable=False),
        sa.Column("ssl_status", _enum("institute_domain_ssl_status", (
            "not_required", "pending", "provisioning", "active", "renewal_pending", "failed", "expired", "revoked",
        )), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reuse_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "(NOT is_active) OR (removed_at IS NULL AND suspended_at IS NULL "
            "AND verification_status IN ('verified', 'not_required') "
            "AND routing_status = 'ready' AND ssl_status IN ('active', 'not_required'))",
            name="ck_institute_domains_serving_requires_ready",
        ),
        sa.CheckConstraint(
            "(NOT is_primary) OR is_active",
            name="ck_institute_domains_primary_must_be_serving",
        ),
        sa.CheckConstraint(
            "(domain_type <> 'platform_subdomain') OR (verification_status = 'not_required')",
            name="ck_institute_domains_platform_skips_txt",
        ),
        sa.CheckConstraint(
            "(domain_type = 'platform_subdomain') OR (verification_status <> 'not_required')",
            name="ck_institute_domains_custom_requires_txt",
        ),
        sa.CheckConstraint(
            "hostname = lower(hostname) AND length(hostname) BETWEEN 1 AND 253 "
            "AND hostname NOT LIKE '%/%' AND hostname NOT LIKE '%:%' AND hostname NOT LIKE '% %'",
            name="ck_institute_domains_hostname_normalized",
        ),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_domains_institute_id", "institute_domains", ["institute_id"])
    op.create_index(
        "uq_institute_domains_hostname_unreleased",
        "institute_domains",
        ["hostname"],
        unique=True,
        sqlite_where=sa.text("released_at IS NULL"),
        postgresql_where=sa.text("released_at IS NULL"),
    )
    op.create_index(
        "uq_institute_domains_one_primary",
        "institute_domains",
        ["institute_id"],
        unique=True,
        sqlite_where=sa.text("is_primary AND removed_at IS NULL"),
        postgresql_where=sa.text("is_primary AND removed_at IS NULL"),
    )

    op.create_table(
        "institute_domain_challenges",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("domain_id", sa.Uuid(), nullable=False),
        sa.Column("challenge_type", _enum("institute_domain_challenge_type", ("dns_txt",)), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("status", _enum("institute_domain_challenge_status", ("pending", "consumed", "expired", "revoked")), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["domain_id"], ["institute_domains.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_institute_domain_challenges_domain_id", "institute_domain_challenges", ["domain_id"])
    op.create_index("ix_institute_domain_challenges_status", "institute_domain_challenges", ["status"])
    op.create_index("ix_institute_domain_challenges_expires_at", "institute_domain_challenges", ["expires_at"])

    op.create_table(
        "institute_domain_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("domain_id", sa.Uuid(), nullable=False),
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", _enum("institute_domain_event_type", (
            "created", "verification_requested", "verification_succeeded", "verification_failed",
            "activated", "primary_set", "primary_cleared", "suspended", "reinstated", "removed",
            "cooldown_started", "cooldown_released", "waiver",
        )), nullable=False),
        sa.Column("previous_status", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("new_status", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("metadata", JSON, nullable=False),
        sa.ForeignKeyConstraint(["domain_id"], ["institute_domains.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_domain_events_domain_id", "institute_domain_events", ["domain_id"])
    op.create_index("ix_institute_domain_events_institute_id", "institute_domain_events", ["institute_id"])

    op.create_table(
        "institute_domain_certificates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("domain_id", sa.Uuid(), nullable=False),
        sa.Column("status", _enum("institute_domain_certificate_status", (
            "not_required", "pending", "provisioning", "active", "renewal_pending", "failed", "expired", "revoked",
        )), nullable=False),
        sa.Column("issuer", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_renewal_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_renewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("last_error", sa.String(length=500), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["domain_id"], ["institute_domains.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_domain_certificates_domain_id", "institute_domain_certificates", ["domain_id"])
    op.create_index("ix_institute_domain_certificates_expires_at", "institute_domain_certificates", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_institute_domain_certificates_expires_at", table_name="institute_domain_certificates")
    op.drop_index("ix_institute_domain_certificates_domain_id", table_name="institute_domain_certificates")
    op.drop_table("institute_domain_certificates")
    op.drop_index("ix_institute_domain_events_institute_id", table_name="institute_domain_events")
    op.drop_index("ix_institute_domain_events_domain_id", table_name="institute_domain_events")
    op.drop_table("institute_domain_events")
    op.drop_index("ix_institute_domain_challenges_expires_at", table_name="institute_domain_challenges")
    op.drop_index("ix_institute_domain_challenges_status", table_name="institute_domain_challenges")
    op.drop_index("ix_institute_domain_challenges_domain_id", table_name="institute_domain_challenges")
    op.drop_table("institute_domain_challenges")
    op.drop_index("uq_institute_domains_one_primary", table_name="institute_domains")
    op.drop_index("uq_institute_domains_hostname_unreleased", table_name="institute_domains")
    op.drop_index("ix_institute_domains_institute_id", table_name="institute_domains")
    op.drop_table("institute_domains")
    with op.batch_alter_table("admin_actions") as batch:
        batch.drop_index("ix_admin_actions_institute_id")
        batch.drop_constraint("fk_admin_actions_institute_id_institutes", type_="foreignkey")
        batch.drop_column("institute_id")
