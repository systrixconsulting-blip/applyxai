"""Media library, custom roles, audit events for campus CMS backlog."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0106"
down_revision: Union[str, None] = "0105"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    bool_false = sa.text("false" if is_pg else "0")
    bool_true = sa.text("true" if is_pg else "1")
    json_default = sa.text("'{}'::json" if is_pg else "'{}'")

    def has_table(name: str) -> bool:
        if bind.dialect.name == "sqlite":
            row = bind.execute(sa.text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=:n"
            ), {"n": name}).fetchone()
            return row is not None
        row = bind.execute(
            sa.text(
                "SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = :n"
            ),
            {"n": name},
        ).fetchone()
        return row is not None

    def cols(table: str) -> set[str]:
        if bind.dialect.name == "sqlite":
            return {row[1] for row in bind.execute(sa.text(f"PRAGMA table_info({table})")).fetchall()}
        rows = bind.execute(
            sa.text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = :t"
            ),
            {"t": table},
        ).fetchall()
        return {row[0] for row in rows}

    if not has_table("institute_roles"):
        op.create_table(
            "institute_roles",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("institute_id", sa.Uuid(), sa.ForeignKey("institutes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("name", sa.String(length=80), server_default="", nullable=False),
            sa.Column("is_system", sa.Boolean(), server_default=bool_false, nullable=False),
            sa.Column("permissions", sa.JSON(), server_default=json_default, nullable=False),
            sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        )
        op.create_index("ix_institute_roles_institute_id", "institute_roles", ["institute_id"])
        op.create_index("ix_institute_roles_status", "institute_roles", ["status"])

    if not has_table("institute_media_assets"):
        op.create_table(
            "institute_media_assets",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("institute_id", sa.Uuid(), sa.ForeignKey("institutes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("kind", sa.String(length=16), server_default="image", nullable=False),
            sa.Column("url", sa.String(length=500), server_default="", nullable=False),
            sa.Column("title", sa.String(length=160), server_default="", nullable=False),
            sa.Column("alt", sa.String(length=200), server_default="", nullable=False),
            sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
            sa.Column("is_public", sa.Boolean(), server_default=bool_true, nullable=False),
            sa.Column("uploaded_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        )
        op.create_index("ix_institute_media_assets_institute_id", "institute_media_assets", ["institute_id"])
        op.create_index("ix_institute_media_assets_kind", "institute_media_assets", ["kind"])
        op.create_index("ix_institute_media_assets_is_public", "institute_media_assets", ["is_public"])

    if not has_table("institute_audit_events"):
        op.create_table(
            "institute_audit_events",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("institute_id", sa.Uuid(), sa.ForeignKey("institutes.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("action", sa.String(length=80), server_default="", nullable=False),
            sa.Column("target", sa.String(length=160), server_default="", nullable=False),
            sa.Column("meta", sa.JSON(), server_default=json_default, nullable=False),
        )
        op.create_index("ix_institute_audit_events_institute_id", "institute_audit_events", ["institute_id"])
        op.create_index("ix_institute_audit_events_actor_user_id", "institute_audit_events", ["actor_user_id"])
        op.create_index("ix_institute_audit_events_action", "institute_audit_events", ["action"])

    member_cols = cols("institute_members")
    if "custom_role_id" not in member_cols:
        try:
            op.add_column(
                "institute_members",
                sa.Column("custom_role_id", sa.Uuid(), sa.ForeignKey("institute_roles.id", ondelete="SET NULL"), nullable=True),
            )
            op.create_index("ix_institute_members_custom_role_id", "institute_members", ["custom_role_id"])
        except Exception:
            pass


def downgrade() -> None:
    pass
