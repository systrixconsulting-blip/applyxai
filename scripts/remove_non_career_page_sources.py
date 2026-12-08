"""Keep company sources only when a real careers/jobs page exists.

1. Sources whose stored URL already looks like careers/jobs → keep.
2. Homepage-only URLs → probe /careers, /jobs, etc. If found, upgrade URL and keep.
3. Still no careers page (or junk host) → delete the job source.

Usage:
  venv\\Scripts\\python scripts\\remove_non_career_page_sources.py
  venv\\Scripts\\python scripts\\remove_non_career_page_sources.py --dry-run --workers 32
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

CAREER_MARKERS = (
    "career",
    "careers",
    "jobs",
    "/job/",
    "/job?",
    "join-us",
    "joinus",
    "join_us",
    "work-with",
    "workwith",
    "work-at",
    "opportunit",
    "vacanc",
    "hiring",
    "opening",
    "recruit",
    "talent",
)

PROBE_PATHS = (
    "/careers",
    "/careers.php",
    "/career.php",
    "/jobs",
    "/jobs.php",
    "/career",
    "/join-us",
    "/about/careers",
    "/company/careers",
)

JUNK_HOST_PARTS = (
    "vercel.app",
    "netlify.app",
    "github.io",
    "webflow.io",
    "wixsite.com",
    "blogspot.",
    "brandbucket.com",
    "daaz.com",
    "brandsly.com",
    "squadhelp.com",
    "godaddy.com",
    "sedo.com",
)


def looks_like_career_page(url: str) -> bool:
    text = (url or "").strip().lower()
    if not text.startswith(("http://", "https://")):
        return False
    parsed = urlparse(text)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    path = (parsed.path or "/").lower()
    query = (parsed.query or "").lower()
    if host.startswith(("careers.", "jobs.", "job.", "talent.", "hiring.")):
        return True
    if host.endswith(".jobs") or ".careers." in host or host.endswith(".careers"):
        return True
    blob = f"{host}{path}?{query}"
    return any(marker in blob for marker in CAREER_MARKERS)


def is_junk_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(part in host for part in JUNK_HOST_PARTS)


def _head_or_get(url: str, *, timeout: float = 5.0) -> tuple[int, str]:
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
            "HEAD",
            path,
            headers={"User-Agent": "ApplyXAI-CareerProbe/1.0", "Connection": "close"},
        )
        resp = conn.getresponse()
        status = int(resp.status)
        loc = resp.getheader("Location") or ""
        try:
            resp.read(1024)
        except Exception:
            pass
        conn.close()
        # Only retry GET when HEAD is explicitly unsupported (avoid doubling every timeout).
        if status in {405, 501}:
            if parsed.scheme == "https":
                conn = http.client.HTTPSConnection(host, port or 443, timeout=timeout, context=ctx)
            else:
                conn = http.client.HTTPConnection(host, port or 80, timeout=timeout)
            conn.request(
                "GET",
                path,
                headers={"User-Agent": "ApplyXAI-CareerProbe/1.0", "Connection": "close"},
            )
            resp = conn.getresponse()
            status = int(resp.status)
            loc = resp.getheader("Location") or loc
            try:
                resp.read(1024)
            except Exception:
                pass
            conn.close()
        return status, loc
    except Exception:
        return 0, ""


def probe_career_path(homepage: str) -> str:
    """Return a careers URL if /careers (etc.) responds, else empty."""
    parsed = urlparse(homepage)
    if not parsed.scheme or not parsed.hostname:
        return ""
    origin = f"{parsed.scheme}://{parsed.hostname}" + (f":{parsed.port}" if parsed.port else "")
    # Fail fast: if the host itself is unreachable, do not try every path.
    home_status, _ = _head_or_get(homepage if homepage.startswith("http") else origin + "/", timeout=4.0)
    if home_status == 0:
        # Try origin root once more with short timeout.
        home_status, _ = _head_or_get(origin + "/", timeout=3.0)
        if home_status == 0:
            return ""
    for path in PROBE_PATHS:
        status, loc = _head_or_get(origin + path, timeout=4.0)
        if status == 200:
            return (origin + path).rstrip("/") or (origin + "/careers")
        if status in {301, 302, 303, 307, 308}:
            if loc.startswith(("http://", "https://")) and looks_like_career_page(loc):
                return loc[:1024]
            if loc.startswith("/") and any(m in loc.lower() for m in CAREER_MARKERS):
                return (origin + loc)[:1024]
            target = loc if loc.startswith("http") else (origin + loc if loc.startswith("/") else "")
            if target and looks_like_career_page(target):
                return target[:1024]
    return ""


def evaluate(url: str) -> tuple[str, str]:
    """Return (action, career_url) where action is keep|upgrade|drop."""
    if not url or not url.startswith(("http://", "https://")):
        return "drop", ""
    if is_junk_host(url) and not looks_like_career_page(url):
        return "drop", ""
    if looks_like_career_page(url):
        return "keep", url
    found = probe_career_path(url)
    if found:
        return "upgrade", found
    return "drop", ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--workers", type=int, default=32)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        rows = [
            r
            for r in db.execute(select(JobSource)).scalars().all()
            if job_discovery.source_kind(r) == "company_career"
        ]
        if args.limit:
            rows = rows[: args.limit]

        already_ok: list[JobSource] = []
        to_probe: list[JobSource] = []
        for row in rows:
            url = job_discovery.real_career_url(row)
            settings = row.settings or {}
            career_page = str(settings.get("career_page_url") or "")
            if looks_like_career_page(url) or looks_like_career_page(career_page):
                already_ok.append(row)
            else:
                to_probe.append(row)

        print(
            f"already career URLs={len(already_ok)} · probing homepage-only={len(to_probe)} "
            f"with {args.workers} workers…",
            flush=True,
        )

        upgrades: dict[str, str] = {}  # source id -> new url
        drops: list[str] = []
        done = 0
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {
                pool.submit(evaluate, job_discovery.real_career_url(row) or ""): row
                for row in to_probe
            }
            for fut in as_completed(futures):
                row = futures[fut]
                action, career_url = fut.result()
                done += 1
                if action == "upgrade":
                    upgrades[str(row.id)] = career_url
                elif action == "drop":
                    drops.append(str(row.id))
                if done % 200 == 0 or done == len(to_probe):
                    print(
                        f"  probe {done}/{len(to_probe)} upgrade={len(upgrades)} drop={len(drops)}",
                        flush=True,
                    )

        print(
            f"summary: keep_as_is={len(already_ok)} upgrade={len(upgrades)} drop={len(drops)}",
            flush=True,
        )
        if args.dry_run:
            # show samples
            for row in to_probe:
                if str(row.id) in upgrades:
                    print(f"  upgrade {row.name} -> {upgrades[str(row.id)][:100]}")
                    break
            for row in to_probe:
                if str(row.id) in drops:
                    print(f"  drop {row.name} -> {job_discovery.real_career_url(row)[:100]}")
                    if row.key == "co-360devrise" or "360devrise" in (row.key or ""):
                        print("  (includes 360DevRise)")
                    break
            print("dry-run — nothing written")
            return 0

        # Apply upgrades
        by_id = {str(r.id): r for r in to_probe}
        pending = 0
        for sid, new_url in upgrades.items():
            row = by_id.get(sid)
            if row is None:
                continue
            settings = dict(row.settings or {})
            settings["career_page_url"] = new_url[:1024]
            settings["career_url_status"] = "Probed careers path"
            settings["career_url_filled_from"] = "career_path_probe"
            row.settings = settings
            row.authorized_url = new_url[:1024]
            pending += 1
            if pending >= 50:
                commit_with_retry(db, attempts=20, base_delay=0.05)
                pending = 0
        if pending:
            commit_with_retry(db, attempts=20, base_delay=0.05)
        print(f"upgraded {len(upgrades)} sources to careers URLs", flush=True)

        import uuid as _uuid

        id_objs = [_uuid.UUID(x) for x in drops]
        deleted = 0
        batch = 200
        for i in range(0, len(id_objs), batch):
            chunk = id_objs[i : i + batch]
            db.execute(delete(JobDiscoveryRun).where(JobDiscoveryRun.source_id.in_(chunk)))
            db.execute(delete(JobSource).where(JobSource.id.in_(chunk)))
            commit_with_retry(db, attempts=20, base_delay=0.05)
            deleted += len(chunk)
            print(f"  deleted {deleted}/{len(id_objs)}", flush=True)

        left = list(db.execute(select(JobSource)).scalars().all())
        career = [r for r in left if job_discovery.source_kind(r) == "company_career"]
        print(
            f"done. total={len(left)} company_career={len(career)} "
            f"portals={sum(1 for r in left if job_discovery.source_kind(r) == 'job_portal')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
