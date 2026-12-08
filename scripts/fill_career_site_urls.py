"""Fill missing company career-site URLs on Admin → Job sources (co-*).

Sources, in order of preference:
  1. ApplyX career Excel sheets (real /careers pages when present)
  2. Google Maps Extractor CSVs (business website)
  3. AI official_domains already on file
  4. Company directory website (when it is not Google/search junk)
  5. Optional Firecrawl web search (--discover)

Optionally probes /careers and /jobs on the corporate domain (--probe).

Usage (repo root):
  venv\\Scripts\\python scripts\\fill_career_site_urls.py
  venv\\Scripts\\python scripts\\fill_career_site_urls.py --discover --probe
  venv\\Scripts\\python scripts\\fill_career_site_urls.py --discover --limit 50
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from backend.app.core.database import SessionLocal
from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import CompanyAiReview, JobSource
from backend.app.services import (
    admin_service,
    company_ai_service,
    company_directory_service,
    job_discovery,
)
from scripts.import_company_career_sources import _slug, read_rows, source_url

DEFAULT_FILES = [
    Path(r"c:\Users\Shiva\Downloads\ApplyX_500_Companies_Career_Pages.xlsx"),
    Path(r"c:\Users\Shiva\Downloads\ApplyX_Companies_501_to_1000_Career_Pages.xlsx"),
    Path(r"C:\Users\Shiva\Downloads\Google Maps Extractor\software-company-in-bengaluru-karnataka-india-overview.csv"),
    Path(r"C:\Users\Shiva\Downloads\Google Maps Extractor\software-company-in-bengaluru-karnataka-india.csv"),
]

CAREER_PATHS = (
    "/careers",
    "/careers.php",
    "/career.php",
    "/jobs",
    "/jobs.php",
    "/careers/",
    "/jobs/",
    "/about/careers",
    "/company/careers",
    "/join-us",
)
JUNK_HOSTS = {
    "google.com", "google.co.in", "sites.google.com", "business.google.com",
    "maps.google.com", "instagram.com", "facebook.com", "linkedin.com",
    "youtube.com", "twitter.com", "x.com", "indiamart.com", "justdial.com",
    "sulekha.com", "glassdoor.com", "ambitionbox.com", "zaubacorp.com",
    "thecompanycheck.com", "companydetails.in", "tofler.in", "rocketreach.co",
    "crunchbase.com", "zoominfo.com", "naukri.com", "indeed.com", "shine.com",
    "foundit.in", "internshala.com", "quora.com", "reddit.com", "wikipedia.org",
}


def _norm_name(value: str) -> str:
    return " ".join(str(value or "").lower().split())


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""


def _clean_http(url: str) -> str:
    text = str(url or "").strip()
    if not text:
        return ""
    if not text.lower().startswith(("http://", "https://")):
        text = f"https://{text}"
    if job_discovery.is_search_engine_url(text):
        return ""
    host = _host(text)
    if not host or host in JUNK_HOSTS or any(host.endswith("." + h) for h in JUNK_HOSTS):
        return ""
    site = company_directory_service.own_site_from_url(text)
    if site:
        return site
    if host and text.startswith(("http://", "https://")):
        return text[:1024]
    return ""


def _prefer(a: str, b: str) -> str:
    a_c, b_c = _clean_http(a), _clean_http(b)
    if not a_c:
        return b_c
    if not b_c:
        return a_c
    a_path = (urlparse(a_c).path or "").lower()
    b_path = (urlparse(b_c).path or "").lower()
    a_career = any(p in a_path for p in ("career", "job", "join", "work-with"))
    b_career = any(p in b_path for p in ("career", "job", "join", "work-with"))
    if b_career and not a_career:
        return b_c
    return a_c


def load_catalog(paths: list[Path]) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    catalog: dict[str, dict[str, str]] = {}
    by_slug: dict[str, dict[str, str]] = {}
    for path in paths:
        if not path.is_file():
            print(f"skip missing file: {path}")
            continue
        try:
            rows = read_rows(path)
        except Exception as exc:  # noqa: BLE001
            print(f"skip unreadable {path.name}: {exc}")
            continue
        added = 0
        for row in rows:
            company = (row.get("Company") or "").strip()
            key = _norm_name(company)
            if not key:
                continue
            career = _clean_http(row.get("Career page URL") or "")
            website = _clean_http(row.get("Corporate website (unverified)") or "")
            best = _clean_http(source_url(row)) or career or website
            if not best:
                continue
            prev = catalog.get(key) or {}
            merged = {
                "career": _prefer(prev.get("career", ""), career),
                "website": _prefer(prev.get("website", ""), website),
                "best": _prefer(prev.get("best", ""), best),
                "status": (row.get("Career URL status") or prev.get("status") or "")[:120],
                "source": path.name,
            }
            if not merged["best"]:
                merged["best"] = merged["career"] or merged["website"]
            catalog[key] = merged
            by_slug[_slug(company)] = merged
            added += 1
        print(f"loaded {added} usable URLs from {path.name} (catalog {len(catalog)})")
    return catalog, by_slug


def probe_career_path(website: str) -> str:
    import http.client

    site = _clean_http(website)
    if not site:
        return ""
    parsed = urlparse(site)
    host = parsed.hostname
    if not host:
        return ""
    scheme = parsed.scheme or "https"
    for path in CAREER_PATHS:
        try:
            conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
            conn = conn_cls(host, timeout=4)
            conn.request("HEAD", path, headers={"User-Agent": "ApplyXAI-CareerFill/1.0"})
            resp = conn.getresponse()
            status = resp.status
            loc = resp.getheader("Location") or ""
            conn.close()
            if status == 200:
                return f"{scheme}://{host}{path}".rstrip("/") or f"{scheme}://{host}/careers"
            if status in {301, 302, 303, 307, 308}:
                if loc.startswith(("http://", "https://")) and not job_discovery.is_search_engine_url(loc):
                    return loc[:1024]
                if loc.startswith("/"):
                    return f"{scheme}://{host}{loc}"[:1024]
        except Exception:
            continue
    return ""


def _guess_homepages(company: str) -> list[str]:
    import re

    text = str(company or "")
    text = re.sub(
        r"\b(pvt\.?|private|ltd\.?|limited|llp|inc\.?|llc|opc|technologies|technology|"
        r"tech|solutions|services|infosystems|infotech|software|systems|india|bengaluru|"
        r"bangalore|digital|global)\b",
        " ",
        text,
        flags=re.I,
    )
    slug = re.sub(r"[^a-z0-9]+", "", text.lower())
    if len(slug) < 3:
        slug = re.sub(r"[^a-z0-9]+", "", str(company or "").lower())
    if len(slug) < 3 or len(slug) > 40:
        return []
    return [f"https://{slug}.com", f"https://{slug}.in", f"https://www.{slug}.com", f"https://{slug}.co.in"]


def discover_via_ddg(company: str) -> str:
    """Free DuckDuckGo HTML search — no Firecrawl credits."""
    import re
    import time

    import httpx

    query = f"{company} official website"
    try:
        resp = httpx.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (compatible; ApplyXAI/1.0)"},
            timeout=20,
            follow_redirects=True,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  ddg error {company}: {exc}", flush=True)
        return ""
    if resp.status_code != 200:
        return ""
    hrefs = re.findall(r'class="result__a"[^>]*href="([^"]+)"', resp.text)
    time.sleep(0.15)
    for href in hrefs:
        cleaned = _clean_http(href)
        if cleaned:
            return cleaned
    return ""


def discover_via_firecrawl(db, company: str) -> str:
    from backend.app.services import firecrawl_client

    queries = [
        f'"{company}" official website -site:linkedin.com -site:facebook.com -site:justdial.com',
        f'"{company}" careers OR jobs -site:naukri.com -site:linkedin.com',
    ]
    for query in queries:
        try:
            outcome = firecrawl_client.search_web_with_outcome(query, limit=6, db=db)
        except Exception as exc:  # noqa: BLE001
            print(f"  firecrawl error {company}: {exc}", flush=True)
            continue
        if not outcome.ok:
            print(f"  firecrawl fail {company}: {outcome.error_code}", flush=True)
            if outcome.error_code in {"FIRECRAWL_AUTH", "FIRECRAWL_RATE_LIMIT"}:
                return ""
            continue
        for hit in outcome.hits or []:
            cleaned = _clean_http(str((hit or {}).get("url") or ""))
            if cleaned:
                return cleaned
    return ""


def _domain_alive(url: str) -> bool:
    import http.client

    host = _host(url)
    if not host:
        return False
    scheme = urlparse(url).scheme or "https"
    try:
        conn_cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
        conn = conn_cls(host, timeout=2.5)
        conn.request("HEAD", "/", headers={"User-Agent": "ApplyXAI-CareerFill/1.0"})
        status = conn.getresponse().status
        conn.close()
        return status in {200, 301, 302, 303, 307, 308}
    except Exception:
        return False


def discover_website(
    db,
    company: str,
    *,
    use_firecrawl: bool = False,
    use_ddg: bool = True,
    use_guess: bool = True,
) -> str:
    # 1) Domain guess is fast and parallel-safe.
    if use_guess:
        for guess in _guess_homepages(company)[:2]:
            cleaned = _clean_http(guess)
            if cleaned and _domain_alive(cleaned):
                return cleaned
    # 2) DuckDuckGo (keep concurrency low — DDG drops parallel clients).
    if use_ddg:
        found = discover_via_ddg(company)
        if found:
            return found
    # 3) Firecrawl when explicitly enabled.
    if use_firecrawl:
        return discover_via_firecrawl(db, company)
    return ""


def _apply_url(source: JobSource, url: str, *, hit: dict | None, origin: str) -> None:
    settings = dict(source.settings or {})
    cleaned = job_discovery.clean_http_url(url) or url[:1024]
    career = ""
    website = ""
    if hit and hit.get("career"):
        career = job_discovery.clean_http_url(str(hit.get("career") or "")) or str(hit.get("career") or "")[:1024]
    if hit and hit.get("website"):
        website = job_discovery.clean_http_url(str(hit.get("website") or "")) or str(hit.get("website") or "")[:1024]
    if job_discovery.looks_like_career_page(cleaned):
        career = career or cleaned
        website = website or job_discovery.site_origin(cleaned)
    else:
        website = website or cleaned
    if career:
        settings["career_page_url"] = career[:1024]
    if website:
        settings["corporate_website"] = website[:1024]
        settings["website_url"] = website[:1024]
    settings["search_url"] = (career or website or cleaned)[:1024]
    settings["career_url_status"] = ((hit.get("status") if hit else "") or f"Filled from {origin}")[:120]
    settings["career_url_filled_from"] = origin or (hit or {}).get("source") or ""
    source.settings = settings
    source.authorized_url = (career or website or cleaned)[:1024]


def fill(
    *,
    paths: list[Path],
    probe: bool = False,
    discover: bool = False,
    limit: int | None = None,
    workers: int = 8,
) -> dict[str, int]:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    catalog, by_slug = load_catalog(paths)
    stats = {
        "scanned": 0, "already": 0, "filled": 0, "from_catalog": 0, "from_ai": 0,
        "from_directory": 0, "from_discover": 0, "probed": 0, "missing": 0, "directory_fixed": 0,
        "attempted": 0,
    }
    need_discover: list[tuple[str, str, dict | None]] = []  # key, name, hit

    with SessionLocal() as db:
        sources = list(db.scalars(select(JobSource).where(JobSource.key.like("co-%")).order_by(JobSource.key)).all())
        by_key = {s.key: s for s in sources}
        names = {s.key: admin_service._company_name_from_job_source(s.name) for s in sources}
        ai_keys = {s.key: company_ai_service.company_key(names[s.key]) for s in sources}
        reviews = {
            r.company_key: r
            for r in db.scalars(
                select(CompanyAiReview).where(CompanyAiReview.company_key.in_(list(ai_keys.values())))
            ).all()
            if company_ai_service.is_fresh(r)
        }
        pending = 0
        for source in sources:
            stats["scanned"] += 1
            if job_discovery.real_career_url(source):
                stats["already"] += 1
                continue
            if limit is not None and stats["attempted"] >= limit:
                break
            stats["attempted"] += 1
            name = names[source.key]
            nkey = _norm_name(name)
            slug = source.key[3:] if source.key.startswith("co-") else _slug(name)
            hit = catalog.get(nkey) or catalog.get(_norm_name(source.name)) or by_slug.get(slug)
            url = ""
            origin = ""
            if hit and hit.get("best"):
                url, origin = hit["best"], "catalog"
            if not url:
                review = reviews.get(ai_keys[source.key])
                for domain in list(review.official_domains or []) if review is not None else []:
                    candidate = _clean_http(f"https://{domain}")
                    if candidate:
                        url, origin = candidate, "ai"
                        break
            if not url:
                profile = company_directory_service.get_profile(db, name)
                if profile and profile.website:
                    candidate = _clean_http(profile.website)
                    if candidate:
                        url, origin = candidate, "directory"

            if not url and discover:
                need_discover.append((source.key, name, hit))
                continue

            if not url:
                stats["missing"] += 1
                continue

            if probe:
                probed = probe_career_path(url)
                if probed:
                    url = probed
                    stats["probed"] += 1
            _apply_url(source, url, hit=hit, origin=origin)
            stats["filled"] += 1
            stats[{
                "catalog": "from_catalog", "ai": "from_ai", "directory": "from_directory",
            }.get(origin, "from_directory")] += 1
            profile = company_directory_service.get_profile(db, name)
            if profile is not None and not _clean_http(profile.website or ""):
                home = _clean_http((hit or {}).get("website") if hit else "") or _clean_http(url)
                if home:
                    profile.website = home[:512]
                    stats["directory_fixed"] += 1
            pending += 1
            if pending >= 50:
                commit_with_retry(db, attempts=20, base_delay=0.05)
                pending = 0
        if pending:
            commit_with_retry(db, attempts=20, base_delay=0.05)

        if need_discover:
            print(f"discovering websites for {len(need_discover)} sources with {workers} workers…", flush=True)

            def _guess_one(item: tuple[str, str, dict | None]) -> tuple[str, str, dict | None, str]:
                key, name, hit = item
                found = discover_website(None, name, use_firecrawl=False, use_ddg=False, use_guess=True)
                return key, name, hit, found

            # Pass A — parallel domain guessing (no search engine).
            discovered: list[tuple[str, str, dict | None, str]] = []
            still: list[tuple[str, str, dict | None]] = []
            with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
                futures = [pool.submit(_guess_one, item) for item in need_discover]
                done = 0
                for fut in as_completed(futures):
                    key, name, hit, found = fut.result()
                    done += 1
                    if found:
                        discovered.append((key, name, hit, found))
                    else:
                        still.append((key, name, hit))
                    if done % 100 == 0:
                        print(
                            f"  guess progress {done}/{len(need_discover)} "
                            f"found={len(discovered)} …",
                            flush=True,
                        )
            print(f"  guess found {len(discovered)}; remaining without URL {len(still)}", flush=True)
            stats["missing"] += len(still)

            # Parallel /careers probe, then apply on the main DB session.
            resolved: list[tuple[str, str, dict | None, str, bool]] = []
            if probe and discovered:
                print(f"  probing career paths for {len(discovered)} sites…", flush=True)

                def _probe_one(item: tuple[str, str, dict | None, str]) -> tuple[str, str, dict | None, str, bool]:
                    key, name, hit, found = item
                    probed = probe_career_path(found)
                    if probed:
                        return key, name, hit, probed, True
                    return key, name, hit, found, False

                with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
                    futures = [pool.submit(_probe_one, item) for item in discovered]
                    done = 0
                    for fut in as_completed(futures):
                        resolved.append(fut.result())
                        done += 1
                        if done % 50 == 0:
                            print(f"  probe progress {done}/{len(discovered)} …", flush=True)
            else:
                resolved = [(key, name, hit, found, False) for key, name, hit, found in discovered]

            pending = 0
            for key, name, hit, url, was_probed in resolved:
                source = by_key.get(key)
                if source is None or not url:
                    continue
                if was_probed:
                    stats["probed"] += 1
                _apply_url(source, url, hit=hit, origin="discover")
                stats["filled"] += 1
                stats["from_discover"] += 1
                print(f"  discovered {name} -> {url}", flush=True)
                profile = company_directory_service.get_profile(db, name)
                if profile is not None and not _clean_http(profile.website or ""):
                    home = _clean_http(url)
                    if home:
                        profile.website = home[:512]
                        stats["directory_fixed"] += 1
                pending += 1
                if pending >= 50:
                    commit_with_retry(db, attempts=20, base_delay=0.05)
                    pending = 0
            if pending:
                commit_with_retry(db, attempts=20, base_delay=0.05)
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fill missing co-* career site URLs")
    parser.add_argument("--path", type=Path, action="append", default=None)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--discover", action="store_true", help="Firecrawl search for official sites")
    parser.add_argument("--limit", type=int, default=None, help="Max missing sources to attempt")
    parser.add_argument("--workers", type=int, default=8, help="Parallel discover workers")
    args = parser.parse_args(argv)
    paths = list(DEFAULT_FILES)
    if args.path:
        paths.extend(args.path)
    stats = fill(
        paths=paths, probe=args.probe, discover=args.discover, limit=args.limit, workers=args.workers,
    )
    print(
        f"scanned {stats['scanned']} · already had URL {stats['already']} · attempted {stats['attempted']} · "
        f"filled {stats['filled']} (catalog {stats['from_catalog']}, AI {stats['from_ai']}, "
        f"directory {stats['from_directory']}, discover {stats['from_discover']}, probed {stats['probed']}) · "
        f"still missing {stats['missing']} · directory websites fixed {stats['directory_fixed']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
