"""Public campus contact requests per institute."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0092"
down_revision: Union[str, None] = "0091"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "institute_contact_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=False),
        sa.Column("subject", sa.String(length=160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("hostname", sa.String(length=253), nullable=False),
        sa.Column("source_ip", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_contact_requests_institute_id", "institute_contact_requests", ["institute_id"])
    op.create_index("ix_institute_contact_requests_email", "institute_contact_requests", ["email"])
    op.create_index("ix_institute_contact_requests_status", "institute_contact_requests", ["status"])
    op.create_index(
        "ix_institute_contact_requests_institute_created",
        "institute_contact_requests",
        ["institute_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_institute_contact_requests_institute_created", table_name="institute_contact_requests")
    op.drop_index("ix_institute_contact_requests_status", table_name="institute_contact_requests")
    op.drop_index("ix_institute_contact_requests_email", table_name="institute_contact_requests")
    op.drop_index("ix_institute_contact_requests_institute_id", table_name="institute_contact_requests")
    op.drop_table("institute_contact_requests")
