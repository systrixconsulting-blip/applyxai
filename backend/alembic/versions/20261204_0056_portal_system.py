"""Global portals, company trust, account tasks, mail log, admin platform accounts."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0056"
down_revision: Union[str, None] = "0055"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "employer_portals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("host", sa.String(length=255), nullable=False),
        sa.Column("company_key", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("company_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("ats_type", sa.String(length=64), nullable=False, server_default="custom"),
        sa.Column("ats_tenant", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("career_url", sa.String(length=1024), nullable=False, server_default=""),
        sa.Column("account_policy", sa.String(length=32), nullable=False, server_default="unknown"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="discovered"),
        sa.Column("permission_status", sa.String(length=32), nullable=False, server_default="pending_review"),
        sa.Column("permission_basis", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("terms_reference", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspension_reason", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("destination_id", sa.Uuid(), nullable=True),
        sa.Column("job_source_id", sa.Uuid(), nullable=True),
        sa.Column("needs_email_verification", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("captcha_seen", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("known_fields", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fail_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("discovered_via", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["destination_id"], ["application_destinations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_source_id"], ["job_sources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("host", "ats_type", "ats_tenant", name="uq_employer_portal_host_ats"),
    )
    op.create_index("ix_employer_portals_host", "employer_portals", ["host"])
    op.create_index("ix_employer_portals_company_key", "employer_portals", ["company_key"])
    op.create_index("ix_employer_portals_ats_type", "employer_portals", ["ats_type"])
    op.create_index("ix_employer_portals_status", "employer_portals", ["status"])
    op.create_index("ix_employer_portals_review_due_at", "employer_portals", ["review_due_at"])

    op.create_table(
        "company_trusts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("company_key", sa.String(length=255), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("company_domain", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("verdict", sa.String(length=16), nullable=False, server_default="review"),
        sa.Column("trust_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("domain_age_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("uses_free_mail", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("registry_match", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("red_flags", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("positive_signals", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("evidence_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("company_key", name="uq_company_trusts_company_key"),
    )
    op.create_index("ix_company_trusts_company_key", "company_trusts", ["company_key"])
    op.create_index("ix_company_trusts_verdict", "company_trusts", ["verdict"])
    op.create_index("ix_company_trusts_checked_at", "company_trusts", ["checked_at"])
    op.create_index("ix_company_trusts_expires_at", "company_trusts", ["expires_at"])

    op.create_table(
        "portal_account_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("portal_id", sa.Uuid(), nullable=False),
        sa.Column("job_ids", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="needed"),
        sa.Column("assigned_agent_id", sa.Uuid(), nullable=True),
        sa.Column("username", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("password_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_via", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("consent_version", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("blocked_reason", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["portal_id"], ["employer_portals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assigned_agent_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("candidate_user_id", "portal_id", name="uq_portal_account_task_candidate_portal"),
    )
    op.create_index("ix_portal_account_tasks_candidate_user_id", "portal_account_tasks", ["candidate_user_id"])
    op.create_index("ix_portal_account_tasks_portal_id", "portal_account_tasks", ["portal_id"])
    op.create_index("ix_portal_account_tasks_status", "portal_account_tasks", ["status"])

    op.create_table(
        "application_email_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=True),
        sa.Column("to_email", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("subject", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("body_hash", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("resume_id", sa.Uuid(), nullable=True),
        sa.Column("message_id", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("error_message", sa.Text(), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_application_email_logs_candidate_user_id", "application_email_logs", ["candidate_user_id"])
    op.create_index("ix_application_email_logs_job_id", "application_email_logs", ["job_id"])
    op.create_index("ix_application_email_logs_status", "application_email_logs", ["status"])

    op.create_table(
        "admin_platform_accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("username_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("password_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("session_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("mfa_ciphertext", sa.Text(), nullable=False, server_default=""),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("platform", name="uq_admin_platform_account"),
    )
    op.create_index("ix_admin_platform_accounts_platform", "admin_platform_accounts", ["platform"])


def downgrade() -> None:
    op.drop_index("ix_admin_platform_accounts_platform", table_name="admin_platform_accounts")
    op.drop_table("admin_platform_accounts")
    op.drop_index("ix_application_email_logs_status", table_name="application_email_logs")
    op.drop_index("ix_application_email_logs_job_id", table_name="application_email_logs")
    op.drop_index("ix_application_email_logs_candidate_user_id", table_name="application_email_logs")
    op.drop_table("application_email_logs")
    op.drop_index("ix_portal_account_tasks_status", table_name="portal_account_tasks")
    op.drop_index("ix_portal_account_tasks_portal_id", table_name="portal_account_tasks")
    op.drop_index("ix_portal_account_tasks_candidate_user_id", table_name="portal_account_tasks")
    op.drop_table("portal_account_tasks")
    op.drop_index("ix_company_trusts_expires_at", table_name="company_trusts")
    op.drop_index("ix_company_trusts_checked_at", table_name="company_trusts")
    op.drop_index("ix_company_trusts_verdict", table_name="company_trusts")
    op.drop_index("ix_company_trusts_company_key", table_name="company_trusts")
    op.drop_table("company_trusts")
    op.drop_index("ix_employer_portals_review_due_at", table_name="employer_portals")
    op.drop_index("ix_employer_portals_status", table_name="employer_portals")
    op.drop_index("ix_employer_portals_ats_type", table_name="employer_portals")
    op.drop_index("ix_employer_portals_company_key", table_name="employer_portals")
    op.drop_index("ix_employer_portals_host", table_name="employer_portals")
    op.drop_table("employer_portals")
