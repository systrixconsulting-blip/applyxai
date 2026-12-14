"""Student orders: kind (advance|balance) + balance_cents for final placement fee."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0107"
down_revision: Union[str, None] = "0106"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "institute_student_orders",
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="advance"),
    )
    op.add_column(
        "institute_student_orders",
        sa.Column("balance_cents", sa.Integer(), nullable=False, server_default="0"),
    )
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        op.create_index("ix_institute_student_orders_kind", "institute_student_orders", ["kind"])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        op.drop_index("ix_institute_student_orders_kind", table_name="institute_student_orders")
    op.drop_column("institute_student_orders", "balance_cents")
    op.drop_column("institute_student_orders", "kind")
