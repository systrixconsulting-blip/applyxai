"""Seed LinkedIn, Naukri, and Facebook as authorized_browser destinations."""

import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0074"
down_revision: Union[str, None] = "0073"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEEDS = [
    ("55555555-5555-5555-8555-555555555501", "linkedin.com", "LinkedIn", "LinkedIn"),
    ("55555555-5555-5555-8555-555555555502", "naukri.com", "Naukri", "Naukri"),
    ("55555555-5555-5555-8555-555555555503", "facebook.com", "Facebook Jobs", "Facebook"),
]


def upgrade() -> None:
    conn = op.get_bind()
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
    rows = []
    for id_str, host, employer, provider in SEEDS:
        existing = conn.execute(
            sa.text("SELECT id FROM application_destinations WHERE host = :host LIMIT 1"),
            {"host": host},
        ).fetchone()
        if existing is not None:
            continue
        rows.append({
            "id": uuid.UUID(id_str),
            "host": host,
            "employer_name": employer,
            "display_name": employer,
            "provider_name": provider,
            "capability": "authorized_browser",
            "integration_method": "authorized_browser",
            "permission_status": "pending_review",
            "operations": "validate_destination,validate_authorization,discover_capabilities,get_required_fields,validate_candidate_data,prepare_application,submit_application",
            "data_categories": "job_reference,resume_reference,candidate_contact",
            "mock_only": False,
            "automation_allowed": False,
            "enabled": False,
            "human_intervention": True,
            "created_at": now,
            "updated_at": now,
        })
    if rows:
        op.bulk_insert(destinations, rows)


def downgrade() -> None:
    conn = op.get_bind()
    for id_str, host, _e, _p in SEEDS:
        conn.execute(
            sa.text("DELETE FROM application_destinations WHERE host = :host AND id = :id"),
            {"host": host, "id": id_str},
        )
