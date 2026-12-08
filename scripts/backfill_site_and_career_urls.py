"""Normalize every company career source to store website_url + career_page_url separately.

Usage:
  venv\\Scripts\\python scripts\\backfill_site_and_career_urls.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import JobSource
from backend.app.services import job_discovery


def main() -> int:
    with SessionLocal() as db:
        rows = list(db.execute(select(JobSource)).scalars().all())
        changed = 0
        both = 0
        website_only = 0
        career_only = 0
        pending = 0
        for row in rows:
            if job_discovery.source_kind(row) != "company_career":
                continue
            if job_discovery.sync_site_url_fields(row):
                changed += 1
                pending += 1
                if pending >= 100:
                    commit_with_retry(db, attempts=20, base_delay=0.05)
                    pending = 0
            site = job_discovery.website_url(row)
            career = job_discovery.career_page_url(row)
            if site and career:
                both += 1
            elif site:
                website_only += 1
            elif career:
                career_only += 1
        if pending:
            commit_with_retry(db, attempts=20, base_delay=0.05)
        print(
            f"updated {changed} rows · both={both} website_only={website_only} "
            f"career_only={career_only}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
