"""Certificate template advanced fields + certificate issue details."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0101"
down_revision: Union[str, None] = "0100"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    bool_true = sa.text("true" if bind.dialect.name == "postgresql" else "1")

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

    def add(table: str, name: str, col: sa.Column, existing: set[str]) -> None:
        if name in existing:
            return
        try:
            op.add_column(table, col)
        except Exception:
            pass

    t_cols = cols("institute_certificate_templates")
    add("institute_certificate_templates", "title_line", sa.Column("title_line", sa.String(length=200), server_default="Certificate of Completion", nullable=False), t_cols)
    add("institute_certificate_templates", "subtitle", sa.Column("subtitle", sa.String(length=255), server_default="", nullable=False), t_cols)
    add("institute_certificate_templates", "logo_url", sa.Column("logo_url", sa.String(length=500), server_default="", nullable=False), t_cols)
    add("institute_certificate_templates", "seal_url", sa.Column("seal_url", sa.String(length=500), server_default="", nullable=False), t_cols)
    add("institute_certificate_templates", "accent_color", sa.Column("accent_color", sa.String(length=16), server_default="#284878", nullable=False), t_cols)
    add("institute_certificate_templates", "secondary_signatory_name", sa.Column("secondary_signatory_name", sa.String(length=120), server_default="", nullable=False), t_cols)
    add("institute_certificate_templates", "secondary_signatory_title", sa.Column("secondary_signatory_title", sa.String(length=120), server_default="", nullable=False), t_cols)
    add("institute_certificate_templates", "footer_text", sa.Column("footer_text", sa.String(length=255), server_default="", nullable=False), t_cols)
    add("institute_certificate_templates", "show_qr", sa.Column("show_qr", sa.Boolean(), server_default=bool_true, nullable=False), t_cols)
    add("institute_certificate_templates", "show_verify_url", sa.Column("show_verify_url", sa.Boolean(), server_default=bool_true, nullable=False), t_cols)
    add("institute_certificate_templates", "status", sa.Column("status", sa.String(length=16), server_default="active", nullable=False), t_cols)
    add("institute_certificate_templates", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), t_cols)

    c_cols = cols("institute_certificates")
    add("institute_certificates", "certificate_number", sa.Column("certificate_number", sa.String(length=64), server_default="", nullable=False), c_cols)
    add("institute_certificates", "grade", sa.Column("grade", sa.String(length=40), server_default="", nullable=False), c_cols)
    add("institute_certificates", "score_percent", sa.Column("score_percent", sa.Integer(), server_default="0", nullable=False), c_cols)
    add("institute_certificates", "completion_date", sa.Column("completion_date", sa.String(length=20), server_default="", nullable=False), c_cols)
    add("institute_certificates", "validity", sa.Column("validity", sa.String(length=80), server_default="", nullable=False), c_cols)
    add("institute_certificates", "batch_name", sa.Column("batch_name", sa.String(length=120), server_default="", nullable=False), c_cols)
    add("institute_certificates", "trainer_name", sa.Column("trainer_name", sa.String(length=120), server_default="", nullable=False), c_cols)
    add("institute_certificates", "duration_text", sa.Column("duration_text", sa.String(length=80), server_default="", nullable=False), c_cols)
    add("institute_certificates", "skills_text", sa.Column("skills_text", sa.String(length=500), server_default="", nullable=False), c_cols)
    add("institute_certificates", "remarks", sa.Column("remarks", sa.Text(), server_default="", nullable=False), c_cols)
    add("institute_certificates", "details", sa.Column("details", sa.JSON(), server_default="{}", nullable=False), c_cols)


def downgrade() -> None:
    for name in (
        "details", "show_verify_url", "show_qr", "footer_text",
        "secondary_signatory_title", "secondary_signatory_name", "accent_color",
        "seal_url", "logo_url", "subtitle", "title_line", "status",
    ):
        try:
            op.drop_column("institute_certificate_templates", name)
        except Exception:
            pass
    for name in (
        "details", "remarks", "skills_text", "duration_text", "trainer_name",
        "batch_name", "validity", "completion_date", "score_percent", "grade", "certificate_number",
    ):
        try:
            op.drop_column("institute_certificates", name)
        except Exception:
            pass
