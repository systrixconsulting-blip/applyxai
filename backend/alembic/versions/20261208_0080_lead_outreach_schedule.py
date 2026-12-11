"""Per-lead outreach hold_until and next_send_at schedule fields."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0080"
down_revision: Union[str, None] = "0079"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("institute_leads", sa.Column("hold_until", sa.DateTime(timezone=True), nullable=True))
    op.add_column("institute_leads", sa.Column("next_send_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_institute_leads_hold_until", "institute_leads", ["hold_until"])
    op.create_index("ix_institute_leads_next_send_at", "institute_leads", ["next_send_at"])


def downgrade() -> None:
    op.drop_index("ix_institute_leads_next_send_at", table_name="institute_leads")
    op.drop_index("ix_institute_leads_hold_until", table_name="institute_leads")
    op.drop_column("institute_leads", "next_send_at")
    op.drop_column("institute_leads", "hold_until")
