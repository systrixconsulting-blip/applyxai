"""Campus OS SaaS: pending_plan_code + Learning/Growth/Commerce tables."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0093"
down_revision: Union[str, None] = "0092"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    def _bool(value: bool):
        if is_pg:
            return sa.text("true" if value else "false")
        return sa.text("1" if value else "0")

    cols = {row[1] for row in bind.execute(sa.text("PRAGMA table_info(subscriptions)")).fetchall()} if bind.dialect.name == "sqlite" else set()
    if bind.dialect.name != "sqlite" or "pending_plan_code" not in cols:
        try:
            op.add_column("subscriptions", sa.Column("pending_plan_code", sa.String(length=32), server_default="", nullable=False))
        except Exception:
            pass

    # Roles use VARCHAR + CHECK (native_enum=False). Naming convention prefixes ck_<table>_.
    try:
        with op.batch_alter_table("institute_members") as batch:
            batch.drop_constraint("institute_member_role", type_="check")
            batch.create_check_constraint(
                "institute_member_role",
                "role IN ('admin','staff','trainer','counselor','editor','accountant')",
            )
    except Exception:
        # Constraint name can differ across dialects / prior migrations.
        pass

    def _ts():
        return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False), sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False
        )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_locations",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False, server_default=""),
        sa.Column("address_line", sa.String(255), nullable=False, server_default=""),
        sa.Column("city", sa.String(100), nullable=False, server_default=""),
        sa.Column("state", sa.String(100), nullable=False, server_default=""),
        sa.Column("postal_code", sa.String(16), nullable=False, server_default=""),
        sa.Column("phone", sa.String(40), nullable=False, server_default=""),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.Column("hostname", sa.String(253), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_locations_institute_id", "institute_locations", ["institute_id"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_trainers",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(120), nullable=False, server_default=""),
        sa.Column("title", sa.String(120), nullable=False, server_default=""),
        sa.Column("bio", sa.Text(), nullable=False, server_default=""),
        sa.Column("photo_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("email", sa.String(320), nullable=False, server_default=""),
        sa.Column("phone", sa.String(40), nullable=False, server_default=""),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=_bool(True)),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["institute_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_trainers_institute_id", "institute_trainers", ["institute_id"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_courses",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("slug", sa.String(120), nullable=False, server_default=""),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("duration_label", sa.String(80), nullable=False, server_default=""),
        sa.Column("fee_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("cover_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.Column("trainer_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["institute_locations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["trainer_id"], ["institute_trainers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_courses_institute_id", "institute_courses", ["institute_id"])
    op.create_index("ix_institute_courses_slug", "institute_courses", ["slug"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(120), nullable=False, server_default=""),
        sa.Column("starts_on", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_on", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="upcoming"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["institute_locations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_batches_institute_id", "institute_batches", ["institute_id"])
    op.create_index("ix_institute_batches_course_id", "institute_batches", ["course_id"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_batch_enrollments",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["batch_id"], ["institute_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "user_id", name="uq_batch_enrollment_user"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_attendance",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("batch_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("session_date", sa.String(10), nullable=False, server_default=""),
        sa.Column("present", sa.Boolean(), nullable=False, server_default=_bool(True)),
        sa.Column("note", sa.String(255), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["batch_id"], ["institute_batches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "user_id", "session_date", name="uq_attendance_day"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_live_classes",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=True),
        sa.Column("batch_id", sa.Uuid(), nullable=True),
        sa.Column("trainer_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("join_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("zoom_meeting_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="scheduled"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["batch_id"], ["institute_batches.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["trainer_id"], ["institute_trainers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_live_classes_institute_id", "institute_live_classes", ["institute_id"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=True),
        sa.Column("batch_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("instructions", sa.Text(), nullable=False, server_default=""),
        sa.Column("pass_percent", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("shuffle_questions", sa.Boolean(), nullable=False, server_default=_bool(True)),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["batch_id"], ["institute_batches.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_assessment_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("choices", sa.JSON(), nullable=False),
        sa.Column("correct_choice_ids", sa.JSON(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assessment_id"], ["institute_assessments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_assessment_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column("score_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="in_progress"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assessment_id"], ["institute_assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_certificate_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False, server_default="Default"),
        sa.Column("signatory_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("signatory_title", sa.String(120), nullable=False, server_default=""),
        sa.Column("body_html", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=_bool(True)),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_certificates",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("template_id", sa.Uuid(), nullable=True),
        sa.Column("course_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("public_code", sa.String(32), nullable=False),
        sa.Column("student_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("course_title", sa.String(200), nullable=False, server_default=""),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(255), nullable=False, server_default=""),
        sa.Column("content_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="issued"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["template_id"], ["institute_certificate_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_code"),
    )
    op.create_index("ix_institute_certificates_public_code", "institute_certificates", ["public_code"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_blog_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(160), nullable=False, server_default=""),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("excerpt", sa.Text(), nullable=False, server_default=""),
        sa.Column("body_html", sa.Text(), nullable=False, server_default=""),
        sa.Column("cover_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_institute_blog_posts_institute_id", "institute_blog_posts", ["institute_id"])

    created_at, updated_at = _ts()
    op.create_table(
        "institute_legal_pages",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("page_key", sa.String(32), nullable=False, server_default=""),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("body_html", sa.Text(), nullable=False, server_default=""),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("institute_id", "page_key", name="uq_institute_legal_page"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_social_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("network", sa.String(32), nullable=False, server_default=""),
        sa.Column("account_name", sa.String(200), nullable=False, server_default=""),
        sa.Column("external_id", sa.String(128), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="connected"),
        sa.Column("token_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("refresh_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(500), nullable=False, server_default=""),
        sa.Column("connected_by_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["connected_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_social_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("variants", sa.JSON(), nullable=False),
        sa.Column("media_urls", sa.JSON(), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_social_deliveries",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("network", sa.String(32), nullable=False, server_default=""),
        sa.Column("variant_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("external_post_id", sa.String(128), nullable=False, server_default=""),
        sa.Column("error", sa.String(500), nullable=False, server_default=""),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["post_id"], ["institute_social_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["account_id"], ["institute_social_accounts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("slug", sa.String(160), nullable=False, server_default=""),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("body_html", sa.Text(), nullable=False, server_default=""),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=_bool(False)),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["institute_locations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_referral_codes",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(40), nullable=False, server_default=""),
        sa.Column("label", sa.String(120), nullable=False, server_default=""),
        sa.Column("partner_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("uses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=_bool(True)),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("institute_id", "code", name="uq_institute_referral_code"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_fee_plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(120), nullable=False, server_default=""),
        sa.Column("total_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("installment_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_student_fees",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("fee_plan_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=True),
        sa.Column("label", sa.String(160), nullable=False, server_default=""),
        sa.Column("amount_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refunded_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("refund_note", sa.String(255), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="due"),
        sa.Column("provider_payment_id", sa.String(128), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["fee_plan_id"], ["institute_fee_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["institute_courses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(160), nullable=False, server_default=""),
        sa.Column("doc_type", sa.String(40), nullable=False, server_default=""),
        sa.Column("file_url", sa.String(500), nullable=False, server_default=""),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    created_at, updated_at = _ts()
    op.create_table(
        "institute_parent_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        created_at, updated_at,
        sa.Column("institute_id", sa.Uuid(), nullable=False),
        sa.Column("student_user_id", sa.Uuid(), nullable=False),
        sa.Column("guardian_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("guardian_email", sa.String(320), nullable=False, server_default=""),
        sa.Column("guardian_phone", sa.String(40), nullable=False, server_default=""),
        sa.Column("access_token", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.ForeignKeyConstraint(["institute_id"], ["institutes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("access_token"),
    )


def downgrade() -> None:
    for table in (
        "institute_parent_links", "institute_documents", "institute_student_fees", "institute_fee_plans",
        "institute_referral_codes", "institute_events", "institute_social_deliveries", "institute_social_posts",
        "institute_social_accounts", "institute_legal_pages", "institute_blog_posts", "institute_certificates",
        "institute_certificate_templates", "institute_assessment_attempts", "institute_assessment_questions",
        "institute_assessments", "institute_live_classes", "institute_attendance", "institute_batch_enrollments",
        "institute_batches", "institute_courses", "institute_trainers", "institute_locations",
    ):
        op.drop_table(table)
    op.drop_column("subscriptions", "pending_plan_code")
