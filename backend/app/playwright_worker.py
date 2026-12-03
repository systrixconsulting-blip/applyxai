"""Separate OS process for one Playwright claim cycle.

The API process does not launch the browser. This module exits immediately
when PLAYWRIGHT_RUNTIME_ENABLED is false.
"""

from __future__ import annotations

import os


def main() -> int:
    from backend.app.core.config import settings
    from backend.app.core.database import SessionLocal
    from backend.app.services import playwright_runtime as runtime
    from backend.app.services import playwright_worker_service as workers

    if not settings.PLAYWRIGHT_RUNTIME_ENABLED:
        return 0
    base = os.environ.get("PLAYWRIGHT_MOCK_BASE", "")
    scenario = os.environ.get("PLAYWRIGHT_SCENARIO", "success")
    name = os.environ.get("PLAYWRIGHT_WORKER_NAME", f"pw-{os.getpid()}")
    try:
        with SessionLocal() as db:
            runtime.launch()
            workers.register_worker(db, name)
            row = workers.claim_next(db, name)
            if row is not None and base:
                workers.execute(db, name, row.id, base, scenario)
            db.commit()
    finally:
        runtime.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
