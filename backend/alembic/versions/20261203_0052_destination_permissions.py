"""Destination permission, review history, and scoped credentials."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0052"
down_revision: Union[str, None] = "0051"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("application_destinations", sa.Column("display_name", sa.String(255), nullable=False, server_default=""))
    op.add_column("application_destinations", sa.Column("integration_method", sa.String(32), nullable=False, server_default="local_mock"))
    op.add_column("application_destinations", sa.Column("provider_name", sa.String(255), nullable=False, server_default=""))
    op.add_column("application_destinations", sa.Column("permission_status", sa.String(32), nullable=False, server_default="unregistered"))
    op.add_column("application_destinations", sa.Column("terms_reference", sa.String(255), nullable=False, server_default=""))
    op.add_column("application_destinations", sa.Column("operations", sa.String(255), nullable=False, server_default=""))
    op.add_column("application_destinations", sa.Column("data_categories", sa.String(255), nullable=False, server_default=""))
    op.add_column("application_destinations", sa.Column("credential_required", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("application_destinations", sa.Column("oauth_required", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("application_destinations", sa.Column("human_intervention", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("application_destinations", sa.Column("retention_days", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("application_destinations", sa.Column("review_due_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("application_destinations", sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("application_destinations", sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("application_destinations", sa.Column("rate_limit_per_minute", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("application_destinations", sa.Column("credential_configured", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute(
        "UPDATE application_destinations SET permission_status = 'rejected', enabled = false, "
        "integration_method = 'authorized_browser', capability = 'blocked' "
        "WHERE host IN ('linkedin.com', 'www.linkedin.com', 'naukri.com', 'www.naukri.com')"
    )
    op.execute(
        "UPDATE application_destinations SET permission_status = 'approved', enabled = true, "
        "integration_method = 'local_mock', display_name = 'Local mock destination', "
        "provider_name = 'ApplyX mock', operations = 'validate_destination,prepare_application', "
        "data_categories = 'job_reference,resume_reference', retention_days = 30 "
        "WHERE host = 'mock.applyxai.test'"
    )
    op.create_table(
        "application_destination_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("permission_status", sa.String(32), nullable=False),
        sa.Column("note", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_id"], ["application_destinations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_destination_reviews_destination", "application_destination_reviews", ["destination_id"])
    op.create_table(
        "application_destination_credentials",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("scope", sa.String(64), nullable=False, server_default="provider"),
        sa.Column("ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["destination_id"], ["application_destinations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("destination_id", "candidate_user_id", "scope", name="uq_destination_credential_scope"),
    )


def downgrade() -> None:
    op.drop_table("application_destination_credentials")
    # create_all names this index differently from the migration. Drop the
    # migration name only when that name is present.
    names = {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("application_destination_reviews")}
    if "ix_destination_reviews_destination" in names:
        op.drop_index("ix_destination_reviews_destination", table_name="application_destination_reviews")
    op.drop_table("application_destination_reviews")
    for name in (
        "credential_configured", "rate_limit_per_minute", "last_validated_at", "enabled", "review_due_at",
        "retention_days", "human_intervention", "oauth_required", "credential_required", "data_categories",
        "operations", "terms_reference", "permission_status", "provider_name", "integration_method", "display_name",
    ):
        op.drop_column("application_destinations", name)
