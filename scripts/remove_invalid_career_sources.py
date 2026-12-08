"""Delete company career job sources that have no real career/corporate URL.

Also drops known domain-parking / brand-marketplace links that are not employer sites.
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import delete, select

from backend.app.core.database import SessionLocal
from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import JobSource
from backend.app.models.discovery import JobDiscoveryRun
from backend.app.services import job_discovery

JUNK_HOST_PARTS = (
    "brandbucket.com",
    "godaddy.com",
    "sedo.com",
    "afternic.com",
    "dan.com",
    "hugedomains.com",
    "namecheap.com",
    "parkingcrew",
    "sedoparking",
    "daaz.com",
    "squadhelp.com",
    "atom.com",
    "brandpa.com",
    "brandsly.com",
    "surveymrs.com",
)


def is_junk_url(url: str) -> bool:
    if not url or job_discovery.is_search_engine_url(url):
        return True
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    return any(part in host for part in JUNK_HOST_PARTS)


def main() -> int:
    with SessionLocal() as db:
        rows = list(db.execute(select(JobSource)).scalars().all())
        to_delete = []
        for row in rows:
            if job_discovery.source_kind(row) != "company_career":
                continue
            url = job_discovery.real_career_url(row)
            if not url or is_junk_url(url):
                to_delete.append(row)

        print(f"removing {len(to_delete)} invalid company career sources…", flush=True)
        ids = [row.id for row in to_delete]
        batch = 200
        removed = 0
        for i in range(0, len(ids), batch):
            chunk = ids[i : i + batch]
            db.execute(delete(JobDiscoveryRun).where(JobDiscoveryRun.source_id.in_(chunk)))
            db.execute(delete(JobSource).where(JobSource.id.in_(chunk)))
            commit_with_retry(db, attempts=20, base_delay=0.05)
            removed += len(chunk)
            print(f"  removed {removed}/{len(ids)}", flush=True)

        left = list(db.execute(select(JobSource)).scalars().all())
        career = [r for r in left if job_discovery.source_kind(r) == "company_career"]
        missing = [r for r in career if not job_discovery.real_career_url(r) or is_junk_url(job_discovery.real_career_url(r))]
        portals = sum(1 for r in left if job_discovery.source_kind(r) == "job_portal")
        print(
            f"done. total={len(left)} company_career={len(career)} "
            f"invalid_remaining={len(missing)} portals={portals}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
