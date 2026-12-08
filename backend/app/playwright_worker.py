"""Separate OS process for Playwright claim cycles.

The API process does not launch the browser. This module exits immediately when PLAYWRIGHT_RUNTIME_ENABLED
is false. With PLAYWRIGHT_WORKER_LOOP=1 it keeps polling for queued runs.
"""

from __future__ import annotations

import os
import time


def main() -> int:
    from backend.app.core.config import settings
    from backend.app.core.database import SessionLocal
    from backend.app.services import playwright_runtime as runtime
    from backend.app.services import playwright_worker_service as workers
    from backend.app.models.application_execution import ApplicationDestination

    if not settings.PLAYWRIGHT_RUNTIME_ENABLED:
        return 0
    base = os.environ.get("PLAYWRIGHT_MOCK_BASE", "")
    scenario = os.environ.get("PLAYWRIGHT_SCENARIO", "success")
    name = os.environ.get("PLAYWRIGHT_WORKER_NAME", f"pw-{os.getpid()}")
    loop = os.environ.get("PLAYWRIGHT_WORKER_LOOP", "").strip() in {"1", "true", "yes"}
    idle_sleep = float(os.environ.get("PLAYWRIGHT_WORKER_IDLE_SECONDS", "3"))
    try:
        runtime.launch()
        while True:
            with SessionLocal() as db:
                workers.register_worker(db, name)
                row = workers.claim_next(db, name)
                if row is not None:
                    destination = db.get(ApplicationDestination, row.destination_id)
                    if destination is not None and not destination.mock_only:
                        workers.execute(db, name, row.id, "", scenario)
                    elif base:
                        workers.execute(db, name, row.id, base, scenario)
                    else:
                        # Live destination with no URL handled inside execute; mock needs PLAYWRIGHT_MOCK_BASE.
                        workers.execute(db, name, row.id, base, scenario)
                db.commit()
            if not loop:
                break
            if row is None:
                time.sleep(idle_sleep)
    finally:
        runtime.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
