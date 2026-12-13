"""Advanced institute trainer catalogue fields + details JSON."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0097"
down_revision: Union[str, None] = "0096"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = set()
    if bind.dialect.name == "sqlite":
        cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(institute_trainers)")).fetchall()}

    def add(name: str, col: sa.Column) -> None:
        if name in cols:
            return
        try:
            op.add_column("institute_trainers", col)
        except Exception:
            pass

    add("trainer_code", sa.Column("trainer_code", sa.String(length=64), server_default="", nullable=False))
    add("first_name", sa.Column("first_name", sa.String(length=80), server_default="", nullable=False))
    add("middle_name", sa.Column("middle_name", sa.String(length=80), server_default="", nullable=False))
    add("last_name", sa.Column("last_name", sa.String(length=80), server_default="", nullable=False))
    add("details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False))
    try:
        op.create_index("ix_institute_trainers_trainer_code", "institute_trainers", ["trainer_code"])
    except Exception:
        pass


def downgrade() -> None:
    for name in ("details", "last_name", "middle_name", "first_name", "trainer_code"):
        try:
            op.drop_column("institute_trainers", name)
        except Exception:
            pass
