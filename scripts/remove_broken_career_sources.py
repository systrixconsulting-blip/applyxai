"""HEAD/GET-check every company career URL; delete sources that are 404 or unreachable.

Usage:
  venv\\Scripts\\python scripts\\remove_broken_career_sources.py
  venv\\Scripts\\python scripts\\remove_broken_career_sources.py --workers 32 --dry-run
"""

from __future__ import annotations

import argparse
import http.client
import ssl
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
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

# Definitive dead responses / transport failures.
DEAD_STATUSES = {404, 410, 0}
# Soft blocks — site exists; keep the source.
KEEP_STATUSES = {200, 201, 202, 204, 301, 302, 303, 307, 308, 401, 403, 405, 429}


def _request(method: str, url: str, *, timeout: float = 6.0) -> int:
    parsed = urlparse(url)
    host = parsed.hostname
    if not host or parsed.scheme not in {"http", "https"}:
        return 0
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    port = parsed.port
    try:
        if parsed.scheme == "https":
            ctx = ssl.create_default_context()
            conn = http.client.HTTPSConnection(host, port or 443, timeout=timeout, context=ctx)
        else:
            conn = http.client.HTTPConnection(host, port or 80, timeout=timeout)
        conn.request(
            method,
            path,
            headers={
                "User-Agent": "ApplyXAI-LinkCheck/1.0",
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                "Connection": "close",
            },
        )
        resp = conn.getresponse()
        status = int(resp.status)
        # Drain lightly so some servers don't RST.
        try:
            resp.read(2048)
        except Exception:
            pass
        conn.close()
        return status
    except Exception:
        return 0


def check_url(url: str) -> tuple[str, int, bool]:
    """Return (url, status, is_dead)."""
    status = _request("HEAD", url)
    # Many hosts reject HEAD — fall back to GET.
    if status in {0, 405, 501} or status >= 500:
        status = _request("GET", url)
    # Redirects / auth / rate-limit mean the host is alive — keep.
    if status in KEEP_STATUSES:
        return url, status, False
    # Only remove clear dead: 404 / 410 / unreachable.
    dead = status in DEAD_STATUSES
    return url, status, dead


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=24)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        rows = list(db.execute(select(JobSource)).scalars().all())
        targets: list[tuple[str, str, str]] = []  # id, key, url
        for row in rows:
            if job_discovery.source_kind(row) != "company_career":
                continue
            url = job_discovery.real_career_url(row)
            if not url:
                targets.append((str(row.id), row.key, ""))
                continue
            targets.append((str(row.id), row.key, url))
        if args.limit:
            targets = targets[: args.limit]
        print(f"checking {len(targets)} company career sources with {args.workers} workers…", flush=True)

        dead_ids: list[str] = []
        status_counts: dict[int, int] = {}
        done = 0
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {}
            for source_id, key, url in targets:
                if not url:
                    dead_ids.append(source_id)
                    status_counts[0] = status_counts.get(0, 0) + 1
                    done += 1
                    continue
                futures[pool.submit(check_url, url)] = source_id
            for fut in as_completed(futures):
                source_id = futures[fut]
                _url, status, is_dead = fut.result()
                status_counts[status] = status_counts.get(status, 0) + 1
                if is_dead:
                    dead_ids.append(source_id)
                done += 1
                if done % 200 == 0 or done == len(targets):
                    print(
                        f"  progress {done}/{len(targets)} dead={len(dead_ids)} "
                        f"(404={status_counts.get(404, 0)} unreachable={status_counts.get(0, 0)})",
                        flush=True,
                    )

        print(
            f"result: dead={len(dead_ids)} · top statuses "
            + ", ".join(f"{k}:{v}" for k, v in sorted(status_counts.items(), key=lambda kv: -kv[1])[:8]),
            flush=True,
        )
        if args.dry_run:
            print("dry-run — nothing deleted")
            return 0

        # UUID strings → objects via JobSource.id filter
        import uuid as _uuid

        id_objs = [_uuid.UUID(x) for x in dead_ids]
        batch = 200
        removed = 0
        for i in range(0, len(id_objs), batch):
            chunk = id_objs[i : i + batch]
            db.execute(delete(JobDiscoveryRun).where(JobDiscoveryRun.source_id.in_(chunk)))
            db.execute(delete(JobSource).where(JobSource.id.in_(chunk)))
            commit_with_retry(db, attempts=20, base_delay=0.05)
            removed += len(chunk)
            print(f"  deleted {removed}/{len(id_objs)}", flush=True)

        left = list(db.execute(select(JobSource)).scalars().all())
        career = [r for r in left if job_discovery.source_kind(r) == "company_career"]
        print(f"done. total={len(left)} company_career={len(career)} portals="
              f"{sum(1 for r in left if job_discovery.source_kind(r) == 'job_portal')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
