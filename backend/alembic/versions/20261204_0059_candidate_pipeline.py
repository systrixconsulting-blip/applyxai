"""Candidate interviews and offers tracked by internal agents."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0059"
down_revision: Union[str, None] = "0058"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=True),
        sa.Column("staff_user_id", sa.Uuid(), nullable=True),
        sa.Column("job_title", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("company", sa.String(length=255), nullable=False, server_default=""),
    ]


def _keys(table: str) -> list[sa.schema.SchemaItem]:
    return [
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    ]


def upgrade() -> None:
    op.create_table(
        "candidate_interviews",
        *_base(),
        sa.Column("round_name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("mode", sa.String(length=24), nullable=False, server_default="video"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="scheduled"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("interviewer", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("location_or_link", sa.String(length=1024), nullable=False, server_default=""),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        *_keys("candidate_interviews"),
    )
    op.create_index("ix_candidate_interviews_user_id", "candidate_interviews", ["user_id"])
    op.create_index("ix_candidate_interviews_application_id", "candidate_interviews", ["application_id"])
    op.create_index("ix_candidate_interviews_status", "candidate_interviews", ["status"])

    op.create_table(
        "candidate_offers",
        *_base(),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="offered"),
        sa.Column("compensation", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("offered_on", sa.Date(), nullable=True),
        sa.Column("joining_on", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        *_keys("candidate_offers"),
    )
    op.create_index("ix_candidate_offers_user_id", "candidate_offers", ["user_id"])
    op.create_index("ix_candidate_offers_application_id", "candidate_offers", ["application_id"])
    op.create_index("ix_candidate_offers_status", "candidate_offers", ["status"])


def downgrade() -> None:
    for table in ("candidate_offers", "candidate_interviews"):
        op.drop_index(f"ix_{table}_status", table_name=table)
        op.drop_index(f"ix_{table}_application_id", table_name=table)
        op.drop_index(f"ix_{table}_user_id", table_name=table)
        op.drop_table(table)
