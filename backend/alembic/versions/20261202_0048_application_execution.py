"""Application execution authorization and mock execution records."""

import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0048"
down_revision: Union[str, None] = "0047"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ACTIVE = (
    "awaiting_authorization", "authorized", "queued", "claimed", "preflight", "running",
    "human_intervention_required", "submission_pending_confirmation",
)


def upgrade() -> None:
    op.create_table(
        "application_destinations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("host", sa.String(255), nullable=False),
        sa.Column("employer_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("capability", sa.String(32), nullable=False, server_default="unsupported"),
        sa.Column("mock_only", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("automation_allowed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "capability IN ('supported_api', 'authorized_browser', 'human_assisted', 'unsupported', 'blocked')",
            name="ck_application_destination_capability",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("host"),
    )
    op.create_table(
        "application_execution_authorizations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("preparation_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("action", sa.String(32), nullable=False, server_default="submit_application"),
        sa.Column("statement", sa.Text(), nullable=False, server_default=""),
        sa.Column("authorized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('awaiting_candidate_authorization', 'authorized', 'revoked', 'expired', 'consumed')",
            name="ck_execution_authorization_status",
        ),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["preparation_id"], ["application_preparations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["destination_id"], ["application_destinations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_authorizations_candidate", "application_execution_authorizations", ["candidate_user_id"])
    op.create_index("ix_execution_authorizations_preparation", "application_execution_authorizations", ["preparation_id"])
    op.create_index("ix_execution_authorizations_status", "application_execution_authorizations", ["status"])
    op.create_index(
        "uq_execution_authorization_open",
        "application_execution_authorizations",
        ["preparation_id", "version"],
        unique=True,
        sqlite_where=sa.text("status IN ('awaiting_candidate_authorization', 'authorized')"),
        postgresql_where=sa.text("status IN ('awaiting_candidate_authorization', 'authorized')"),
    )
    op.create_table(
        "application_execution_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("candidate_user_id", sa.Uuid(), nullable=False),
        sa.Column("preparation_id", sa.Uuid(), nullable=False),
        sa.Column("authorization_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("destination_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False, server_default="mock"),
        sa.Column("cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("outcome_uncertain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("confirmation_ref", sa.String(120), nullable=False, server_default=""),
        sa.Column("browser_execution_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('awaiting_authorization', 'authorized', 'queued', 'claimed', 'preflight', 'running', "
            "'human_intervention_required', 'submission_pending_confirmation', 'submitted', 'submission_failed', "
            "'cancelled', 'expired', 'blocked')",
            name="ck_execution_request_status",
        ),
        sa.ForeignKeyConstraint(["candidate_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["preparation_id"], ["application_preparations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["authorization_id"], ["application_execution_authorizations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["destination_id"], ["application_destinations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["browser_execution_id"], ["browser_executions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_execution_requests_candidate", "application_execution_requests", ["candidate_user_id"])
    op.create_index("ix_execution_requests_status", "application_execution_requests", ["status"])
    op.create_index(
        "uq_execution_active_preparation",
        "application_execution_requests",
        ["preparation_id"],
        unique=True,
        sqlite_where=sa.text("status IN (" + ", ".join(f"'{item}'" for item in ACTIVE) + ")"),
        postgresql_where=sa.text("status IN (" + ", ".join(f"'{item}'" for item in ACTIVE) + ")"),
    )
    op.create_index(
        "uq_execution_confirmed_job",
        "application_execution_requests",
        ["candidate_user_id", "job_id"],
        unique=True,
        sqlite_where=sa.text("status = 'submitted'"),
        postgresql_where=sa.text("status = 'submitted'"),
    )
    op.create_table(
        "application_execution_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("worker_name", sa.String(64), nullable=False, server_default="mock"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["application_execution_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id", "attempt_number", name="uq_execution_attempt_number"),
    )
    op.create_table(
        "application_execution_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("from_status", sa.String(40), nullable=False, server_default=""),
        sa.Column("to_status", sa.String(40), nullable=False, server_default=""),
        sa.Column("reason", sa.String(120), nullable=False, server_default=""),
        sa.Column("correlation_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["application_execution_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attempt_id"], ["application_execution_attempts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_events_request", "application_execution_events", ["request_id"])
    op.create_table(
        "application_execution_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(32), nullable=False, server_default="confirmation_id"),
        sa.Column("reference", sa.String(120), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["application_execution_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attempt_id"], ["application_execution_attempts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "application_execution_interventions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=True),
        sa.Column("intervention_type", sa.String(40), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["application_execution_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attempt_id"], ["application_execution_attempts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_interventions_request", "application_execution_interventions", ["request_id"])
    destinations = sa.table(
        "application_destinations",
        sa.column("id", sa.Uuid()),
        sa.column("host", sa.String()),
        sa.column("employer_name", sa.String()),
        sa.column("capability", sa.String()),
        sa.column("mock_only", sa.Boolean()),
        sa.column("automation_allowed", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    now = datetime.now(timezone.utc)
    op.bulk_insert(
        destinations,
        [
            {
                "id": uuid.UUID("11111111-1111-4111-8111-111111111111"),
                "host": "mock.applyxai.test",
                "employer_name": "Mock Employer",
                "capability": "authorized_browser",
                "mock_only": True,
                "automation_allowed": False,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid.UUID("22222222-2222-4222-8222-222222222222"),
                "host": "linkedin.com",
                "employer_name": "",
                "capability": "blocked",
                "mock_only": True,
                "automation_allowed": False,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid.UUID("33333333-3333-4333-8333-333333333333"),
                "host": "naukri.com",
                "employer_name": "",
                "capability": "blocked",
                "mock_only": True,
                "automation_allowed": False,
                "created_at": now,
                "updated_at": now,
            },
        ],
    )


def downgrade() -> None:
    op.drop_table("application_execution_interventions")
    op.drop_table("application_execution_evidence")
    op.drop_table("application_execution_events")
    op.drop_table("application_execution_attempts")
    op.drop_table("application_execution_requests")
    op.drop_table("application_execution_authorizations")
    op.drop_table("application_destinations")
