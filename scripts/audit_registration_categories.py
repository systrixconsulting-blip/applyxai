"""One-time style audit: print job-source registration category counts.

Usage:
  venv\\Scripts\\python scripts\\audit_registration_categories.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.models import JobSource
from backend.app.services import job_discovery, job_source_instructions


def main() -> int:
    with SessionLocal() as db:
        job_discovery.ensure_builtin_sources(db)
        rows = db.scalars(select(JobSource)).all()
        required = not_required = 0
        by_kind = {
            "job_portal": {"required": 0, "not_required": 0},
            "company_career": {"required": 0, "not_required": 0},
            "public_feed": {"required": 0, "not_required": 0},
        }
        for row in rows:
            tip = job_source_instructions.public_instructions(row)
            kind = job_discovery.source_kind(row)
            cat = "required" if tip.get("registration_required") else "not_required"
            if cat == "required":
                required += 1
            else:
                not_required += 1
            by_kind.setdefault(kind, {"required": 0, "not_required": 0})
            by_kind[kind][cat] += 1
        print(f"total={len(rows)} needs_account={required} no_account={not_required}")
        for kind, counts in by_kind.items():
            print(f"  {kind}: needs_account={counts['required']} no_account={counts['not_required']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
