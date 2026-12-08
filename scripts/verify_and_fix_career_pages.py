"""Test every company career_page_url; fix via alternate paths or drop broken ones.

For each company career source:
  1. If career_page_url opens (2xx/3xx/auth soft codes) → keep.
  2. If broken → try /careers.php, /jobs.php, /careers, /jobs, etc. on the website origin.
  3. If a working careers URL is found → update career_page_url.
  4. If none work → clear career page (keep website) OR delete source if no website either.

Usage:
  venv\\Scripts\\python scripts\\verify_and_fix_career_pages.py --workers 40
  venv\\Scripts\\python scripts\\verify_and_fix_career_pages.py --dry-run --limit 100
"""

from __future__ import annotations

import argparse
import http.client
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

ALIVE = {200, 201, 202, 204, 301, 302, 303, 307, 308, 401, 403, 405, 429}
DEAD = {0, 404, 410}

PROBE_PATHS = (
    "/careers.php",
    "/career.php",
    "/jobs.php",
    "/careers",
    "/career",
    "/jobs",
    "/careers/",
    "/jobs/",
    "/join-us",
    "/joinus",
    "/about/careers",
    "/company/careers",
    "/en/careers",
    "/in/careers",
    "/career-opportunities",
    "/current-openings",
)


def _request(method: str, url: str, *, timeout: float = 5.0) -> tuple[int, str]:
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
                "User-Agent": "ApplyXAI-CareerVerify/1.0",
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
                "Connection": "close",
            },
        )
        resp = conn.getresponse()
        status = int(resp.status)
        loc = resp.getheader("Location") or ""
        try:
            resp.read(2048)
        except Exception:
            pass
        conn.close()
        return status, loc
    except Exception:
        return 0, ""


def check_alive(url: str) -> tuple[bool, int]:
    if not url:
        return False, 0
    status, _ = _request("HEAD", url)
    if status in {405, 501} or status >= 500 or status == 0:
        status, _ = _request("GET", url)
    if status in ALIVE:
        return True, status
    if status in DEAD:
        return False, status
    # Other 4xx (except 404/410) — treat as alive host with restriction.
    if 400 <= status < 500:
        return True, status
    return False, status


def discover_career(origin: str, *, skip: str = "") -> str:
    if not origin:
        return ""
    origin = origin.rstrip("/")
    for path in PROBE_PATHS:
        candidate = origin + path
        if skip and candidate.rstrip("/") == skip.rstrip("/"):
            continue
        ok, status = check_alive(candidate)
        if not ok:
            continue
        # Prefer paths that look like careers; skip bare redirects to homepage.
        if job_discovery.looks_like_career_page(candidate):
            return candidate
        # 200 on careers.php etc. already marker-matched; if status is redirect, verify.
        if status in {301, 302, 303, 307, 308}:
            _, loc = _request("HEAD", candidate)
            if loc.startswith(("http://", "https://")) and job_discovery.looks_like_career_page(loc):
                return loc[:1024]
            if loc.startswith("/") and job_discovery.looks_like_career_page(origin + loc):
                return (origin + loc)[:1024]
        elif status == 200 and any(p in path for p in ("career", "job", "join", "hiring", "opening")):
            return candidate
    return ""


def evaluate(row_id: str, website: str, career: str) -> dict:
    """Return action for one source."""
    result = {"id": row_id, "action": "keep", "career": career, "status": 0, "found": ""}
    if career:
        ok, status = check_alive(career)
        result["status"] = status
        if ok:
            result["action"] = "keep"
            return result
        # Broken career URL — try alternates on website/origin.
        origin = job_discovery.site_origin(website or career)
        found = discover_career(origin, skip=career)
        if found:
            result["action"] = "fix"
            result["found"] = found
            return result
        result["action"] = "clear_or_drop"
        return result

    # No career page stored — try to find one from website.
    if website:
        found = discover_career(job_discovery.site_origin(website) or website.rstrip("/"))
        if found:
            result["action"] = "fix"
            result["found"] = found
            return result
        # Website-only with no careers page found — keep website, leave career empty.
        result["action"] = "keep_website_only"
        return result

    result["action"] = "drop"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=40)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--drop-without-career",
        action="store_true",
        help="Delete sources that end with no working career page (default: clear career URL, keep website).",
    )
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        rows = [
            r
            for r in db.execute(select(JobSource)).scalars().all()
            if job_discovery.source_kind(r) == "company_career"
        ]
        if args.limit:
            rows = rows[: args.limit]
        print(f"verifying {len(rows)} company career sources with {args.workers} workers…", flush=True)

        by_id = {str(r.id): r for r in rows}
        jobs = [
            (str(r.id), job_discovery.website_url(r), job_discovery.career_page_url(r))
            for r in rows
        ]

        keep = fix = clear = drop = 0
        fixes: dict[str, str] = {}
        clears: list[str] = []
        drops: list[str] = []
        done = 0

        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {pool.submit(evaluate, rid, site, career): rid for rid, site, career in jobs}
            for fut in as_completed(futures):
                info = fut.result()
                done += 1
                action = info["action"]
                if action == "keep":
                    keep += 1
                elif action == "keep_website_only":
                    if args.drop_without_career:
                        drop += 1
                        drops.append(info["id"])
                    else:
                        keep += 1
                elif action == "fix":
                    fix += 1
                    fixes[info["id"]] = info["found"]
                elif action == "clear_or_drop":
                    if args.drop_without_career:
                        drop += 1
                        drops.append(info["id"])
                    else:
                        clear += 1
                        clears.append(info["id"])
                elif action == "drop":
                    drop += 1
                    drops.append(info["id"])
                if done % 200 == 0 or done == len(jobs):
                    print(
                        f"  progress {done}/{len(jobs)} ok={keep} fix={fix} clear={clear} drop={drop}",
                        flush=True,
                    )

        print(f"summary: ok={keep} fix={fix} clear={clear} drop={drop}", flush=True)
        if args.dry_run:
            for sid, url in list(fixes.items())[:8]:
                row = by_id[sid]
                print(f"  fix {row.name}: {job_discovery.career_page_url(row)} -> {url}")
            for sid in clears[:5]:
                print(f"  clear career {by_id[sid].name}")
            for sid in drops[:5]:
                print(f"  drop {by_id[sid].name}")
            print("dry-run — nothing written")
            return 0

        pending = 0
        for sid, new_url in fixes.items():
            row = by_id[sid]
            site = job_discovery.website_url(row) or job_discovery.site_origin(new_url)
            job_discovery.set_site_urls(
                db,
                row.key,
                website_url=site or "",
                career_page_url=new_url,
            )
            pending += 1
            if pending >= 50:
                commit_with_retry(db, attempts=20, base_delay=0.05)
                pending = 0
        for sid in clears:
            row = by_id[sid]
            settings = dict(row.settings or {})
            settings.pop("career_page_url", None)
            site = job_discovery.website_url(row)
            if site:
                settings["website_url"] = site[:1024]
                settings["corporate_website"] = site[:1024]
                row.authorized_url = site[:1024]
            row.settings = settings
            pending += 1
            if pending >= 50:
                commit_with_retry(db, attempts=20, base_delay=0.05)
                pending = 0
        if pending:
            commit_with_retry(db, attempts=20, base_delay=0.05)
        print(f"applied {len(fixes)} career URL fixes · cleared {len(clears)} broken career links", flush=True)

        if drops:
            ids = [uuid.UUID(x) for x in drops]
            removed = 0
            for i in range(0, len(ids), 200):
                chunk = ids[i : i + 200]
                db.execute(delete(JobDiscoveryRun).where(JobDiscoveryRun.source_id.in_(chunk)))
                db.execute(delete(JobSource).where(JobSource.id.in_(chunk)))
                commit_with_retry(db, attempts=20, base_delay=0.05)
                removed += len(chunk)
                print(f"  deleted {removed}/{len(ids)}", flush=True)

        left = list(db.execute(select(JobSource)).scalars().all())
        career_rows = [r for r in left if job_discovery.source_kind(r) == "company_career"]
        with_career = sum(1 for r in career_rows if job_discovery.career_page_url(r))
        print(
            f"done. total={len(left)} company_career={len(career_rows)} "
            f"with_career_page={with_career} portals="
            f"{sum(1 for r in left if job_discovery.source_kind(r) == 'job_portal')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
