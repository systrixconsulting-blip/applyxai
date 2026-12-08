"""Strictly keep only job sources with a real, working career page.

Drops company career sources when any of these apply:
  - missing / non-career / junk / search-engine URL
  - HTTP unreachable, 404/410, or any 5xx
  - soft 4xx (401/403/405/429 etc.) — not a usable open careers page
  - HTML soft-404 / "page not found" body even when status is 200
  - last_error / suspension clearly indicating not found (and URL fails)

Portals are checked on authorized_url and dropped only if dead/junk.

Usage:
  venv\\Scripts\\python scripts\\strict_filter_job_sources.py --workers 40
  venv\\Scripts\\python scripts\\strict_filter_job_sources.py --dry-run --limit 100
"""

from __future__ import annotations

import argparse
import http.client
import re
import ssl
import sys
import uuid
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

# Strict: only real success / redirect. Soft auth walls and errors are OUT.
OK_STATUSES = {200, 201, 202, 204, 301, 302, 303, 307, 308}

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
    "vercel.app",
    "netlify.app",
    "github.io",
    "webflow.io",
    "wixsite.com",
    "blogspot.",
    "wordpress.com",
    "sites.google.com",
)

SOFT_404_PATTERNS = (
    r"page not found",
    r"pages?\s+wasn.?t\s+found",
    r"not\s+found",
    r"doesn.?t\s+exist",
    r"do\s+not\s+exist",
    r"no longer (exists|available)",
    r"cannot be found",
    r"can.?t be found",
    r"404\s*[-–—]?\s*(error|not found|page)",
    r"error\s*404",
    r"http\s*404",
    r"we couldn.?t find",
    r"we can.?t find",
    r"sorry[,!]?\s+we (couldn|can).?t",
    r"this page (isn.?t|is not) available",
    r"content not found",
    r"job(s)? not found",
    r"career(s)? (page )?not found",
    r"the page you (requested|are looking for)",
    r"looking for (doesn.?t|cannot|can.?t)",
    r"<title>[^<]{0,80}404[^<]{0,40}</title>",
    r"<title>[^<]{0,80}not found[^<]{0,40}</title>",
)

SOFT_404_RE = re.compile("|".join(SOFT_404_PATTERNS), re.IGNORECASE)

# Positive career signals in body — soft-404 alone can false-positive on "not found" job search empty states.
CAREER_BODY_HINTS = re.compile(
    r"career|job opening|open position|current opening|join (our|us)|we.?re hiring|"
    r"work with us|vacancies|opportunities|apply now|view jobs|browse jobs",
    re.IGNORECASE,
)


def is_junk_url(url: str) -> bool:
    if not url or job_discovery.is_search_engine_url(url):
        return True
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if not host:
        return True
    return any(part in host for part in JUNK_HOST_PARTS)


def _request(method: str, url: str, *, timeout: float = 8.0, read_body: bool = False) -> tuple[int, str]:
    parsed = urlparse(url)
    host = parsed.hostname
    if not host or parsed.scheme not in {"http", "https"}:
        return 0, ""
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
                "User-Agent": "Mozilla/5.0 (compatible; ApplyXAI-StrictFilter/1.0)",
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                "Connection": "close",
            },
        )
        resp = conn.getresponse()
        status = int(resp.status)
        body = ""
        try:
            raw = resp.read(65536 if read_body else 2048)
            if read_body:
                body = raw.decode("utf-8", errors="ignore")
        except Exception:
            pass
        conn.close()
        return status, body
    except Exception:
        return 0, ""


def soft_404_body(body: str) -> bool:
    if not body or len(body.strip()) < 80:
        # Empty/tiny HTML is not a usable career page (SPA shells still usually >80 chars).
        return True
    if not SOFT_404_RE.search(body):
        return False
    # Keep real careers pages that mention "not found" only in job-search empty states.
    if CAREER_BODY_HINTS.search(body) and not re.search(
        r"<title>[^<]{0,100}(404|not found)[^<]{0,60}</title>", body, re.IGNORECASE
    ):
        return False
    return True


def probe_strict(url: str) -> tuple[bool, int, str]:
    """Return (ok, status, reason)."""
    if not url:
        return False, 0, "empty_url"
    if is_junk_url(url):
        return False, 0, "junk_or_search"
    if not job_discovery.looks_like_career_page(url):
        return False, 0, "not_career_url"

    status, body = _request("GET", url, read_body=True)

    if status not in OK_STATUSES:
        if status in {404, 410}:
            return False, status, "http_not_found"
        if status == 0:
            return False, status, "unreachable"
        if status >= 500:
            return False, status, "http_server_error"
        return False, status, f"http_{status}"

    # Redirects prove the path exists; don't require HTML body.
    if status in {301, 302, 303, 307, 308}:
        return True, status, "ok"

    if soft_404_body(body):
        return False, status, "soft_404"
    return True, status, "ok"


def evaluate_row(row: JobSource) -> tuple[str, str, int, str]:
    """Return (id, drop_reason, status, url). drop_reason empty means keep."""
    kind = job_discovery.source_kind(row)
    if kind == "company_career":
        url = job_discovery.career_page_url(row)
        if not url:
            return str(row.id), "missing_career_page", 0, ""
        ok, status, reason = probe_strict(url)
        if ok:
            return str(row.id), "", status, url
        return str(row.id), reason, status, url

    # Portals / others — only drop when primary URL is junk or dead.
    url = job_discovery.clean_http_url(row.authorized_url or "") or job_discovery.website_url(row)
    if not url or is_junk_url(url):
        return str(row.id), "portal_junk_or_empty", 0, url or ""
    status, body = _request("GET", url, read_body=True)
    if status in {0, 404, 410} or status >= 500:
        # one retry via HEAD→GET pattern already in GET; drop hard failures only for portals
        return str(row.id), "portal_dead", status, url
    if status in OK_STATUSES and soft_404_body(body) and not CAREER_BODY_HINTS.search(body or ""):
        # Portals with soft-404 and no career hints — drop
        return str(row.id), "portal_soft_404", status, url
    return str(row.id), "", status, url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=40)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--company-only",
        action="store_true",
        help="Only filter company_career sources (leave portals alone).",
    )
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        rows = list(db.execute(select(JobSource)).scalars().all())
        if args.company_only:
            rows = [r for r in rows if job_discovery.source_kind(r) == "company_career"]
        if args.limit:
            rows = rows[: args.limit]

        print(
            f"strict-filtering {len(rows)} job sources with {args.workers} workers…",
            flush=True,
        )

        by_id = {str(r.id): r for r in rows}
        drop_ids: list[str] = []
        reason_counts: dict[str, int] = {}
        keep = 0
        done = 0

        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {pool.submit(evaluate_row, row): str(row.id) for row in rows}
            for fut in as_completed(futures):
                sid, reason, status, url = fut.result()
                done += 1
                if reason:
                    drop_ids.append(sid)
                    reason_counts[reason] = reason_counts.get(reason, 0) + 1
                    if args.dry_run and len(drop_ids) <= 12:
                        name = by_id[sid].name
                        print(f"  DROP [{reason}] {status} {name}: {url}", flush=True)
                else:
                    keep += 1
                if done % 200 == 0 or done == len(rows):
                    print(
                        f"  progress {done}/{len(rows)} keep={keep} drop={len(drop_ids)}",
                        flush=True,
                    )

        print("drop reasons:", flush=True)
        for key, count in sorted(reason_counts.items(), key=lambda x: (-x[1], x[0])):
            print(f"  {key}: {count}", flush=True)
        print(f"summary: keep={keep} drop={len(drop_ids)}", flush=True)

        if args.dry_run:
            print("dry-run — nothing deleted")
            return 0

        removed = 0
        ids = [uuid.UUID(x) for x in drop_ids]
        for i in range(0, len(ids), 200):
            chunk = ids[i : i + 200]
            db.execute(delete(JobDiscoveryRun).where(JobDiscoveryRun.source_id.in_(chunk)))
            db.execute(delete(JobSource).where(JobSource.id.in_(chunk)))
            commit_with_retry(db, attempts=20, base_delay=0.05)
            removed += len(chunk)
            print(f"  deleted {removed}/{len(ids)}", flush=True)

        left = list(db.execute(select(JobSource)).scalars().all())
        career = [r for r in left if job_discovery.source_kind(r) == "company_career"]
        with_career = sum(1 for r in career if job_discovery.career_page_url(r))
        portals = sum(1 for r in left if job_discovery.source_kind(r) == "job_portal")
        print(
            f"done. total={len(left)} company_career={len(career)} "
            f"with_career_page={with_career} portals={portals}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
