"""Institute student advance checkout orders."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0069"
down_revision: Union[str, None] = "0068"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "institute_student_orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("candidate_name", sa.String(length=190), nullable=False, server_default=""),
        sa.Column("candidate_phone", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("candidate_email", sa.String(length=320), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("draft_password", sa.Text(), nullable=False, server_default=""),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("fee_rupees", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("gst_rupees", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_rupees", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("advance_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default="null"),
        sa.Column("provider_link_id", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("provider_link_url", sa.String(length=1024), nullable=False, server_default=""),
        sa.Column("payment_id", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("assignment_id", sa.Uuid(), nullable=True),
        sa.Column("credentials_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["assignment_id"], ["institute_assignments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_student_orders_institute_id", "institute_student_orders", ["institute_id"])
    op.create_index("ix_institute_student_orders_created_by_user_id", "institute_student_orders", ["created_by_user_id"])
    op.create_index("ix_institute_student_orders_candidate_email", "institute_student_orders", ["candidate_email"])
    op.create_index("ix_institute_student_orders_status", "institute_student_orders", ["status"])
    op.create_index("ix_institute_student_orders_assignment_id", "institute_student_orders", ["assignment_id"])


def downgrade() -> None:
    op.drop_index("ix_institute_student_orders_assignment_id", table_name="institute_student_orders")
    op.drop_index("ix_institute_student_orders_status", table_name="institute_student_orders")
    op.drop_index("ix_institute_student_orders_candidate_email", table_name="institute_student_orders")
    op.drop_index("ix_institute_student_orders_created_by_user_id", table_name="institute_student_orders")
    op.drop_index("ix_institute_student_orders_institute_id", table_name="institute_student_orders")
    op.drop_table("institute_student_orders")
