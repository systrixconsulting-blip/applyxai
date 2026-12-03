"""Extend the execution status check and the one-active-request index."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0050"
down_revision: Union[str, None] = "0049"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_STATUSES = (
    "awaiting_authorization", "authorized", "queued", "claimed", "browser_starting", "context_created",
    "navigating", "executing", "resuming", "preflight", "running", "human_intervention_required",
    "submission_pending_confirmation", "submitted", "submission_failed", "cancelled", "expired", "blocked",
    "outcome_uncertain", "worker_lost",
)
OLD_STATUSES = (
    "awaiting_authorization", "authorized", "queued", "claimed", "preflight", "running",
    "human_intervention_required", "submission_pending_confirmation", "submitted", "submission_failed",
    "cancelled", "expired", "blocked",
)
NEW_ACTIVE = (
    "awaiting_authorization", "authorized", "queued", "claimed", "browser_starting", "context_created",
    "navigating", "executing", "resuming", "preflight", "running", "human_intervention_required",
    "submission_pending_confirmation",
)
OLD_ACTIVE = (
    "awaiting_authorization", "authorized", "queued", "claimed", "preflight", "running",
    "human_intervention_required", "submission_pending_confirmation",
)


def _check(values: tuple[str, ...]) -> str:
    return "status IN (" + ", ".join(f"'{item}'" for item in values) + ")"


def _replace(check_sql: str, active: tuple[str, ...]) -> None:
    with op.batch_alter_table("application_execution_requests") as batch:
        batch.drop_constraint("ck_execution_request_status", type_="check")
        batch.create_check_constraint("ck_execution_request_status", check_sql)
    op.drop_index("uq_execution_active_preparation", table_name="application_execution_requests")
    op.create_index(
        "uq_execution_active_preparation",
        "application_execution_requests",
        ["preparation_id"],
        unique=True,
        sqlite_where=sa.text(_check(active)),
        postgresql_where=sa.text(_check(active)),
    )


def upgrade() -> None:
    _replace(_check(NEW_STATUSES), NEW_ACTIVE)
    op.execute(
        "UPDATE application_execution_requests "
        "SET status = 'submission_pending_confirmation', simulated_confirmation = true "
        "WHERE status = 'submitted' AND confirmation_ref LIKE 'mock-%'"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE application_execution_requests "
        "SET status = 'submitted', simulated_confirmation = false "
        "WHERE status = 'submission_pending_confirmation' AND confirmation_ref LIKE 'mock-%'"
    )
    _replace(_check(OLD_STATUSES), OLD_ACTIVE)
