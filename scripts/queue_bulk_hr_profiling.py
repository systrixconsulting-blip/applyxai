"""Queue Firecrawl HR profiling for every company in the directory (background-safe).

Usage (from repo root):
  venv\\Scripts\\python -u scripts\\queue_bulk_hr_profiling.py
  venv\\Scripts\\python -u scripts\\queue_bulk_hr_profiling.py --reset-stalled
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select

from backend.app.core.database import SessionLocal
from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import CompanyDirectoryProfile
from backend.app.services import admin_service
from backend.app.services import company_directory_service as cds


def _aware(ts: datetime | None) -> datetime | None:
    if ts is None:
        return None
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts


def reset_stalled(*, older_than_minutes: int = 5) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=max(1, older_than_minutes))
    with SessionLocal() as db:
        rows = db.scalars(
            select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.status == "running")
        ).all()
        n = 0
        for profile in rows:
            ts = _aware(profile.updated_at) or _aware(profile.created_at)
            if ts is None or ts < cutoff:
                profile.status = "idle"
                profile.error_message = "Reset after stalled profiling"
                n += 1
            if n and n % 50 == 0:
                commit_with_retry(db, attempts=20, base_delay=0.15)
        commit_with_retry(db, attempts=20, base_delay=0.15)
    return n


def status_counts() -> dict[str, int]:
    with SessionLocal() as db:
        rows = db.execute(
            select(CompanyDirectoryProfile.status, func.count()).group_by(CompanyDirectoryProfile.status)
        ).all()
    return {str(status): int(count) for status, count in rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Queue HR profiling for all matching companies")
    parser.add_argument("--q", default=None, help="Optional name search filter")
    parser.add_argument(
        "--filter",
        default=None,
        choices=["", "applied", "search", "jobs", "ai_genuine", "ai_doubt", "ai_scam", "ai_unchecked"],
        help="Same filters as Admin → Companies",
    )
    parser.add_argument("--force", action="store_true", help="Re-profile companies already marked ready")
    parser.add_argument(
        "--reset-stalled",
        action="store_true",
        help="Move stalled running profiles back to idle before queueing",
    )
    parser.add_argument("--stalled-minutes", type=int, default=5)
    parser.add_argument("--no-drain", action="store_true", help="Exit right after queueing")
    args = parser.parse_args(argv)

    if args.reset_stalled:
        reset = reset_stalled(older_than_minutes=args.stalled_minutes)
        print(f"reset_stalled={reset}", flush=True)
        print(f"status_after_reset={status_counts()}", flush=True)

    with SessionLocal() as db:
        result = admin_service.enrich_companies_bulk(
            db,
            q=args.q,
            filter=args.filter or None,
            limit=None,
            force=args.force,
        )
        try:
            commit_with_retry(db, attempts=20, base_delay=0.15)
        except Exception:
            pass

    print(result.get("message") or "Queued.", flush=True)
    print(
        f"queued={result.get('queued')} skipped_ready={result.get('skipped_ready')} "
        f"skipped_running={result.get('skipped_running')} candidates={result.get('candidates')} "
        f"scanned={result.get('scanned')}",
        flush=True,
    )
    sample = result.get("companies") or []
    if sample:
        print("sample:", ", ".join(sample[:12]), flush=True)

    if args.no_drain:
        return 0

    queued = int(result.get("queued") or 0)
    if queued <= 0:
        print(f"status={status_counts()}", flush=True)
        return 0

    print(f"Draining local enrich pool ({queued} jobs, 2 workers)…", flush=True)
    cds._LOCAL_ENRICH_POOL.shutdown(wait=False)
    start = time.time()
    while True:
        counts = status_counts()
        running = int(counts.get("running") or 0)
        elapsed = int(time.time() - start)
        print(
            f"  running={running} ready={counts.get('ready', 0)} "
            f"failed={counts.get('failed', 0)} idle={counts.get('idle', 0)} elapsed={elapsed}s",
            flush=True,
        )
        if running <= 0:
            break
        time.sleep(30)
    print("HR profiling queue drained.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
