"""Seed boards.greenhouse.io as an authorized_browser destination (pending approval)."""

import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0068"
down_revision: Union[str, None] = "0067"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    existing = conn.execute(
        sa.text("SELECT id FROM application_destinations WHERE host = 'boards.greenhouse.io' LIMIT 1")
    ).fetchone()
    if existing is not None:
        return
    now = datetime.now(timezone.utc)
    destinations = sa.table(
        "application_destinations",
        sa.column("id", sa.Uuid()),
        sa.column("host", sa.String()),
        sa.column("employer_name", sa.String()),
        sa.column("display_name", sa.String()),
        sa.column("provider_name", sa.String()),
        sa.column("capability", sa.String()),
        sa.column("integration_method", sa.String()),
        sa.column("permission_status", sa.String()),
        sa.column("operations", sa.String()),
        sa.column("data_categories", sa.String()),
        sa.column("mock_only", sa.Boolean()),
        sa.column("automation_allowed", sa.Boolean()),
        sa.column("enabled", sa.Boolean()),
        sa.column("human_intervention", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        destinations,
        [{
            "id": uuid.UUID("44444444-4444-4444-8444-444444444444"),
            "host": "boards.greenhouse.io",
            "employer_name": "Greenhouse",
            "display_name": "Greenhouse",
            "provider_name": "Greenhouse",
            "capability": "authorized_browser",
            "integration_method": "authorized_browser",
            "permission_status": "pending_review",
            "operations": "",
            "data_categories": "job_reference,resume_reference,candidate_contact",
            "mock_only": False,
            "automation_allowed": False,
            "enabled": False,
            "human_intervention": True,
            "created_at": now,
            "updated_at": now,
        }],
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM application_destinations WHERE host = 'boards.greenhouse.io' "
            "AND id = '44444444-4444-4444-8444-444444444444'"
        )
    )
