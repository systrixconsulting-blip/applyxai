#!/usr/bin/env python
"""Approve Greenhouse/Lever/Ashby/LinkedIn/Naukri/Facebook destinations for live apply (local/dev).

Usage (from repo root):
  python scripts/approve_live_ats_destinations.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HOSTS = (
    "boards.greenhouse.io",
    "jobs.lever.co",
    "jobs.ashbyhq.com",
    "linkedin.com",
    "naukri.com",
    "facebook.com",
)


def main() -> int:
    from datetime import datetime, timezone

    from sqlalchemy import select

    from backend.app.core.database import SessionLocal
    from backend.app.models.application_execution import ApplicationDestination

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        updated = 0
        for host in HOSTS:
            row = db.scalar(select(ApplicationDestination).where(ApplicationDestination.host == host))
            if row is None:
                row = ApplicationDestination(
                    host=host,
                    employer_name=host,
                    display_name=host,
                    provider_name=host.split(".")[0].title(),
                    capability="authorized_browser",
                    integration_method="authorized_browser",
                    mock_only=False,
                )
                db.add(row)
            row.capability = "authorized_browser"
            row.integration_method = "authorized_browser"
            row.permission_status = "approved"
            row.mock_only = False
            row.automation_allowed = True
            row.enabled = True
            row.human_intervention = True
            row.operations = (
                "validate_destination,validate_authorization,discover_capabilities,"
                "get_required_fields,validate_candidate_data,prepare_application,submit_application"
            )
            row.approved_at = getattr(row, "approved_at", None) or now
            updated += 1
        db.commit()
        print(f"approved_destinations={updated} hosts={','.join(HOSTS)}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
