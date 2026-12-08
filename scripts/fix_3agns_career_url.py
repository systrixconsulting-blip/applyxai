"""Fix 3AGNS career page URL to the real careers.php path."""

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

CORRECT = "https://3agns.com/careers.php"
WEBSITE = "https://3agns.com"


def main() -> int:
    with SessionLocal() as db:
        rows = list(db.execute(select(JobSource)).scalars().all())
        matches = []
        for row in rows:
            blob = " ".join(
                [
                    row.key or "",
                    row.name or "",
                    job_discovery.real_career_url(row),
                    job_discovery.website_url(row),
                    job_discovery.career_page_url(row),
                    str((row.settings or {}).get("career_page_url") or ""),
                ]
            ).lower()
            if "3agn" in blob:
                matches.append(row)
        if not matches:
            print("No 3AGNS source found")
            return 1
        for row in matches:
            print(f"before {row.key} career={job_discovery.career_page_url(row)!r} auth={row.authorized_url!r}")
            job_discovery.set_site_urls(
                db,
                row.key,
                website_url=WEBSITE,
                career_page_url=CORRECT,
            )
            commit_with_retry(db, attempts=20, base_delay=0.05)
            db.refresh(row)
            print(f"after  {row.key} website={job_discovery.website_url(row)!r}")
            print(f"       career={job_discovery.career_page_url(row)!r}")
            print(f"       authorized={row.authorized_url!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
