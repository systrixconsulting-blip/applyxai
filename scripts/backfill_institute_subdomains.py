#!/usr/bin/env python3
"""Provision missing platform subdomains and sync the nginx allowlist.

Usage (on the app host, from the repo root):

  cd /home/ubuntu/applyxai
  .venv/bin/python scripts/backfill_institute_subdomains.py
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.chdir(ROOT)


def main() -> int:
    from backend.app.core.database import SessionLocal
    from backend.app.services import edge_allowlist_service, institute_subdomain_service as subdomains

    with SessionLocal() as db:
        created = subdomains.backfill(db)
        activated = subdomains.activate_platform_when_edge_ready(db)
        db.commit()
        sync = edge_allowlist_service.sync_edge(db, reload=True)
        print(f"created={len(created)} activated={len(activated)}")
        for row in created:
            print(f"  + {row.hostname}")
        for row in activated:
            print(f"  * {row.hostname}")
        print(f"edge_sync={sync}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
