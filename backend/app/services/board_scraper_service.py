"""Headless Playwright + HTML/JSON-LD job board scraper for admin-enabled job sources.

Reuses the Chromium installation resolved by playwright_runtime.configure_browsers_path().
Every extracted listing is normalized and deduplicated through job_discovery.ingest_listing().
"""

from __future__ import annotations

import asyncio
import hashlib
import html as html_lib
import json
import logging
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Callable
from urllib.parse import urljoin, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.sqlite_retry import commit_with_retry
from backend.app.models import JobSource
from backend.app.services import company_names, job_discovery, playwright_runtime

logger = logging.getLogger("applyxai.board_scraper")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

BLOCK_MARKERS = (
    "cf-browser-verification",
    "attention required! | cloudflare",
    "just a moment...",
    "verify you are human",
    "access denied",
    "captcha",
    "authwall",
)

JOB_HREF_RE = re.compile(
    r"(/job[-s_/]|/jobs/|/viewjob|/jd/|/vacancy|/internship|/detail/|jobid=|jk=|/opening|/position|/career|/apply)",
    re.IGNORECASE,
)

SKIP_LINK_TEXT = {
    "login", "sign in", "register", "sign up", "home", "jobs", "search",
    "next", "previous", "more", "view all", "apply", "apply now", "save",
    "about", "contact", "privacy", "terms", "help", "blog", "companies",
}


def _strip_tags(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def _external_id(source_key: str, url: str, title: str, company: str) -> str:
    seed = (url or f"{source_key}:{title}:{company}").strip().lower()
    digest = hashlib.sha1(seed.encode("utf-8", errors="ignore")).hexdigest()[:24]
    return f"{source_key[:16]}-{digest}"


def _extract_location(raw) -> str:
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, list):
        parts = [_extract_location(item) for item in raw]
        return ", ".join(p for p in parts if p)[:180]
    if isinstance(raw, dict):
        addr = raw.get("address")
        if isinstance(addr, dict):
            bits = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
            return ", ".join(str(b).strip() for b in bits if b)[:180]
        if isinstance(addr, str):
            return addr.strip()[:180]
        return str(raw.get("name") or "").strip()[:180]
    return ""


def _walk_jsonld(node, out: list[dict]) -> None:
    if isinstance(node, list):
        for item in node:
            _walk_jsonld(item, out)
        return
    if not isinstance(node, dict):
        return
    kind = node.get("@type")
    types = kind if isinstance(kind, list) else ([kind] if kind else [])
    if any(str(t).lower() == "jobposting" for t in types):
        out.append(node)
        return
    for key in ("@graph", "itemListElement", "item", "mainEntity"):
        if key in node:
            _walk_jsonld(node[key], out)


def _extract_jsonld_listings(html: str, *, base_url: str, source_key: str, default_location: str) -> list[dict]:
    blocks = re.findall(
        r"<script[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
        html or "",
        flags=re.IGNORECASE | re.DOTALL,
    )
    postings: list[dict] = []
    for raw in blocks:
        cleaned = raw.strip()
        if not cleaned:
            continue
        try:
            parsed = json.loads(cleaned)
        except Exception:
            continue
        _walk_jsonld(parsed, postings)

    results: list[dict] = []
    for post in postings:
        title = _strip_tags(str(post.get("title") or post.get("name") or ""))[:180]
        if len(title) < 3:
            continue
        org = post.get("hiringOrganization")
        company = ""
        if isinstance(org, dict):
            company = _strip_tags(str(org.get("name") or ""))[:140]
        elif isinstance(org, str):
            company = _strip_tags(org)[:140]
        job_url = str(post.get("url") or "").strip()
        if job_url:
            job_url = urljoin(base_url, job_url)
        location = _extract_location(post.get("jobLocation")) or default_location
        desc = _strip_tags(str(post.get("description") or ""))[:4000]
        emp_type = post.get("employmentType")
        if isinstance(emp_type, list):
            emp_type = str(emp_type[0] or "") if emp_type else ""
        results.append({
            "external_id": _external_id(source_key, job_url, title, company),
            "title": title,
            "company": company or source_key.replace("-", " ").title(),
            "location": location,
            "job_url": job_url or base_url,
            "application_url": job_url or base_url,
            "description": desc,
            "employment_type": str(emp_type or ""),
            "posted_at": post.get("datePosted"),
        })
    return results


class _JobAnchorParser(HTMLParser):
    """Collect job-like anchor elements with their visible text."""

    def __init__(self) -> None:
        super().__init__()
        self._in_a = False
        self._href = ""
        self._chunks: list[str] = []
        self.anchors: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            attr_map = dict(attrs)
            href = (attr_map.get("href") or "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                self._in_a = True
                self._href = href
                self._chunks = []

    def handle_data(self, data: str) -> None:
        if self._in_a:
            self._chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            text = re.sub(r"\s+", " ", "".join(self._chunks)).strip()
            if text:
                self.anchors.append((self._href, text))
            self._in_a = False
            self._href = ""
            self._chunks = []


def _extract_anchor_listings(
    html: str, *, base_url: str, source_key: str, default_location: str, limit: int | None = None,
) -> list[dict]:
    parser = _JobAnchorParser()
    try:
        parser.feed(html or "")
    except Exception:
        return []
    base_host = (urlparse(base_url).hostname or "").lower()
    seen: set[str] = set()
    results: list[dict] = []
    for href, text in parser.anchors:
        if limit is not None and len(results) >= limit:
            break
        cleaned = re.sub(r"\s+", " ", text).strip()
        low = cleaned.lower()
        if len(cleaned) < 5 or len(cleaned) > 140 or low in SKIP_LINK_TEXT:
            continue
        full_url = urljoin(base_url, href)
        parsed = urlparse(full_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            continue
        if not JOB_HREF_RE.search(full_url):
            continue
        if base_host and parsed.hostname.lower().split(".")[-2:] != base_host.split(".")[-2:]:
            continue
        key = full_url.split("#")[0].rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        # Split "Title - Company" or "Title at Company" when present
        title, company = cleaned, ""
        for sep in (" at ", " - ", " | "):
            if sep in cleaned:
                left, right = cleaned.split(sep, 1)
                if len(left.strip()) >= 4 and len(right.strip()) >= 2:
                    guess = right.strip()[:120]
                    # Link text often ends in a city, skill or id rather than an employer; keep those out of Companies.
                    if company_names.looks_like_company(guess, strict=True):
                        title, company = left.strip(), guess
                    break
        results.append({
            "external_id": _external_id(source_key, full_url, title, company),
            "title": title[:180],
            "company": company or source_key.replace("-", " ").title(),
            "location": default_location,
            "job_url": full_url,
            "application_url": full_url,
            "description": f"{title} ({company or source_key}) — discovered from {source_key}.",
        })
    return results


def _is_blocked_html(html: str) -> bool:
    sample = (html or "")[:8000].lower()
    if not sample:
        return True
    return any(marker in sample for marker in BLOCK_MARKERS)


def extract_listings_from_html(
    html: str,
    *,
    base_url: str,
    source_key: str,
    default_location: str = "",
) -> list[dict]:
    """Extract normalized job listing dicts from raw HTML using JSON-LD first, then job-link heuristics."""
    seen: set[str] = set()
    out: list[dict] = []
    for item in _extract_jsonld_listings(html, base_url=base_url, source_key=source_key, default_location=default_location):
        sig = (item.get("job_url") or item["external_id"]).lower()
        if sig in seen:
            continue
        seen.add(sig)
        out.append(item)
    for item in _extract_anchor_listings(
        html, base_url=base_url, source_key=source_key, default_location=default_location,
    ):
        sig = (item.get("job_url") or item["external_id"]).lower()
        if sig in seen:
            continue
        seen.add(sig)
        out.append(item)
    return out


FACEBOOK_SOURCE_KEY = "facebook-jobs"
_HIRING_RE = re.compile(
    r"\b(hiring|vacanc(?:y|ies)|job opening|openings?|looking for|recruit(?:ing|ment)?|walk-?in|apply|wanted|requirement)\b",
    re.IGNORECASE,
)
_FB_TITLE_NOISE = re.compile(r"\s*[|\-–—]\s*(facebook|meta)\s*$", re.IGNORECASE)
_FB_GENERIC_TITLES = {"facebook", "log in or sign up to view", "log into facebook", "facebook – log in or sign up"}


_FB_COMPANY_RE = re.compile(r"(?:^|[.:!|–—-]\s*)([A-Z][\w&']*(?: [A-Z][\w&']*){0,3}) (?:is |are )?(?i:hiring)\b")
_FB_NOT_COMPANY_WORDS = {"we", "now", "alert", "job", "jobs", "urgent", "immediate", "they", "who", "also", "and"}


def _facebook_company(title: str) -> str:
    """Employer named in a post title such as "Lancesoft Hiring ServiceNow QA Engineer", else ""."""
    plain = re.sub(r"^[^\w]+", "", title)
    match = _FB_COMPANY_RE.search(plain)
    if not match:
        return ""
    name = match.group(1).strip()
    if any(word.lower() in _FB_NOT_COMPANY_WORDS for word in name.split()):
        return ""
    return name if company_names.looks_like_company(name, strict=True) else ""


def facebook_search_queries(query: str, location: str) -> list[str]:
    """Web-search queries for public hiring posts on Facebook pages and groups."""
    terms = " ".join(p for p in (query.strip(), location.strip()) if p)
    hiring = '("hiring" OR "we are hiring" OR "job opening" OR "vacancy" OR "walk-in")'
    return [
        f"site:facebook.com {hiring} {terms}".strip(),
        f"site:facebook.com/groups {hiring} {terms}".strip(),
    ]


def facebook_listings_from_hits(hits: list[dict], *, default_location: str = "") -> list[dict]:
    """Turn web-search hits for facebook.com posts into listing dicts. Posts carry no structured fields."""
    results: list[dict] = []
    seen: set[str] = set()
    for hit in hits:
        url = str(hit.get("url") or hit.get("link") or "").strip()
        host = (urlparse(url).hostname or "").lower()
        if not url or not (host == "facebook.com" or host.endswith(".facebook.com")):
            continue
        key = url.split("#")[0].split("?")[0].rstrip("/").lower()
        if key in seen or any(part in key for part in ("/login", "/help/", "/policies", "/privacy")):
            continue
        description = _strip_tags(str(hit.get("description") or hit.get("snippet") or hit.get("markdown") or ""))[:2000]
        title = _FB_TITLE_NOISE.sub("", _strip_tags(str(hit.get("title") or ""))).strip()
        if title.lower() in _FB_GENERIC_TITLES or len(title) < 5:
            title = description[:120].strip()
        if len(title) < 5 or not _HIRING_RE.search(f"{title} {description}"):
            continue
        seen.add(key)
        results.append({
            "external_id": _external_id(FACEBOOK_SOURCE_KEY, url, title, ""),
            "title": title[:180],
            "company": _facebook_company(title),
            "location": default_location,
            "job_url": url,
            "application_url": url,
            "description": description or f"{title} — hiring post found on Facebook.",
        })
    return results


def search_facebook_jobs(db: Session, *, query: str, location: str = "", limit: int = 10) -> tuple[list[dict], str]:
    """Find Facebook hiring posts through Firecrawl web search. Returns (listings, error_message)."""
    from backend.app.core.errors import AppError
    from backend.app.services import firecrawl_client

    hits: list[dict] = []
    try:
        for text in facebook_search_queries(query, location):
            hits.extend(firecrawl_client.search_web(text, limit=limit, db=db))
    except AppError as exc:
        return [], exc.message[:180]
    except Exception as exc:
        return [], str(exc)[:180]
    return facebook_listings_from_hits(hits, default_location=location), ""


def _http_fetch(url: str, timeout_sec: float = 10.0) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        raw = resp.read(1_500_000)
        return raw.decode("utf-8", errors="ignore")


def _open_playwright_browser():
    """Start a headless Chromium browser if Playwright + Chromium are installed, else return None."""
    try:
        playwright_runtime.configure_browsers_path()
        from playwright.sync_api import sync_playwright

        manager = sync_playwright()
        pw = manager.start()
        browser = pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        return manager, pw, browser
    except Exception as exc:
        logger.info("Playwright browser unavailable (%s); falling back to HTTP fetch.", exc)
        return None


def _fetch_with_browser(browser, url: str, timeout_ms: int = 12000) -> str:
    context = browser.new_context(
        user_agent=USER_AGENT,
        locale="en-IN",
        viewport={"width": 1280, "height": 800},
    )
    try:
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        return page.content() or ""
    finally:
        try:
            context.close()
        except Exception:
            pass


_SCRAPE_CONCURRENCY = 6


async def _gather_board_html(urls: list[str], *, timeout_ms: int) -> dict[str, tuple[str, str]]:
    """Fetch every board search page concurrently in one headless browser; returns {url: (html, error)}."""
    from playwright.async_api import async_playwright

    playwright_runtime.configure_browsers_path()
    semaphore = asyncio.Semaphore(_SCRAPE_CONCURRENCY)
    results: dict[str, tuple[str, str]] = {}

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        try:
            async def _one(url: str) -> None:
                async with semaphore:
                    context = None
                    try:
                        context = await browser.new_context(
                            user_agent=USER_AGENT,
                            locale="en-IN",
                            viewport={"width": 1280, "height": 800},
                        )
                        page = await context.new_page()
                        await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                        results[url] = (await page.content()) or "", ""
                    except Exception as exc:
                        results[url] = "", str(exc)[:180]
                    finally:
                        if context is not None:
                            try:
                                await context.close()
                            except Exception:
                                pass

            if urls:
                await asyncio.gather(*(_one(url) for url in urls))
        finally:
            await browser.close()
    return results


def _fetch_concurrent(urls: list[str], *, timeout_ms: int) -> dict[str, tuple[str, str]] | None:
    """Concurrent fetch, or None when this thread cannot run an event loop (caller falls back to sequential)."""
    if not urls:
        return {}
    try:
        return asyncio.run(_gather_board_html(urls, timeout_ms=timeout_ms))
    except RuntimeError as exc:
        logger.info("Concurrent board fetch unavailable (%s); falling back to sequential fetch.", exc)
        return None


def scrape_board(
    source_key: str,
    search_url: str,
    *,
    location: str = "",
    timeout_ms: int = 12000,
    browser=None,
    fetcher: Callable[[str], str] | None = None,
) -> tuple[list[dict], str]:
    """Fetch one job board search page and return (listings, error_message)."""
    if not search_url:
        return [], "missing search url"
    html = ""
    try:
        if fetcher is not None:
            html = fetcher(search_url)
        elif browser is not None:
            html = _fetch_with_browser(browser, search_url, timeout_ms=timeout_ms)
        else:
            html = _http_fetch(search_url, timeout_sec=max(4.0, timeout_ms / 1000.0))
    except Exception as exc:
        return [], str(exc)[:180]

    listings = extract_listings_from_html(
        html, base_url=search_url, source_key=source_key, default_location=location,
    )
    if not listings and _is_blocked_html(html):
        return [], "blocked by site protection or login wall"
    return listings, ""


def scrape_all_enabled_boards(
    db: Session,
    *,
    query: str,
    location: str = "",
    source_keys: list[str] | None = None,
    timeout_ms: int = 10000,
    fetcher: Callable[[str], str] | None = None,
    on_progress: Callable[[dict], None] | None = None,
) -> dict:
    """Scrape all enabled browser_search job sources and ingest discovered listings into jobs.

    Pages are fetched concurrently; extraction and ingestion then run on this thread because
    the database session is single-writer and not shareable across threads.
    """
    job_discovery.ensure_builtin_sources(db)
    stmt = (
        select(JobSource)
        .where(JobSource.enabled.is_(True), JobSource.access_method == "browser_search")
        .order_by(JobSource.name)
    )
    if source_keys:
        stmt = stmt.where(JobSource.key.in_(source_keys))
    sources = list(db.scalars(stmt).all())

    summary = {
        "boards_total": len(sources),
        "boards_checked": 0,
        "boards_succeeded": 0,
        "boards_blocked": 0,
        "jobs_ingested": 0,
        "jobs_found": 0,
        "companies": [],
        "per_source": [],
    }
    if not sources:
        return summary

    pairs: list[tuple[JobSource, str]] = []
    for source in sources:
        search_url = job_discovery.build_search_url(source.key, query=query, location=location)
        if not search_url:
            search_url = (source.settings or {}).get("search_url") or source.authorized_url or ""
        pairs.append((source, search_url))

    # Fetch every page first, then extract + ingest sequentially on this thread.
    pages: dict[str, tuple[str, str]] = {}
    # Facebook hides posts behind a login, so it is searched through the web-search API instead of a page fetch.
    fetch_pairs = [(s, u) for s, u in pairs if s.key != FACEBOOK_SOURCE_KEY]
    if fetcher is not None:
        for _, search_url in fetch_pairs:
            try:
                pages[search_url] = (fetcher(search_url), "")
            except Exception as exc:
                pages[search_url] = ("", str(exc)[:180])
    else:
        fetched = _fetch_concurrent([url for _, url in fetch_pairs], timeout_ms=timeout_ms)
        if fetched is not None:
            pages = fetched
        else:
            pw_bundle = _open_playwright_browser()
            browser = pw_bundle[2] if pw_bundle is not None else None
            try:
                for _, search_url in fetch_pairs:
                    try:
                        if browser is not None:
                            html = _fetch_with_browser(browser, search_url, timeout_ms=timeout_ms)
                        else:
                            html = _http_fetch(
                                search_url, timeout_sec=max(4.0, timeout_ms / 1000.0),
                            )
                        pages[search_url] = (html, "")
                    except Exception as exc:
                        pages[search_url] = ("", str(exc)[:180])
            finally:
                if pw_bundle is not None:
                    manager, pw, br = pw_bundle
                    playwright_runtime._stop_driver(browser=br, playwright=pw, manager=manager)

    now = datetime.now(timezone.utc)
    seen_companies: set[str] = set()
    boards = company_names.board_names(db)
    for source, search_url in pairs:
        listings: list[dict] = []
        if source.key == FACEBOOK_SOURCE_KEY:
            listings, err = search_facebook_jobs(db, query=query, location=location)
        else:
            html, err = pages.get(search_url, ("", "fetch failed"))
            if not err:
                listings = extract_listings_from_html(
                    html, base_url=search_url, source_key=source.key, default_location=location,
                )
                if not listings and _is_blocked_html(html):
                    err = "blocked by site protection or login wall"
        ingested = 0
        duplicates = 0
        summary["jobs_found"] += len(listings)
        for item in listings:
            employer = str(item.get("company") or "").strip()
            if company_names.is_employer(employer, boards):
                seen_companies.add(employer)
            try:
                with db.begin_nested():
                    outcome = job_discovery.ingest_listing(db, source, item, now, allow_board_hosts=True)
                if outcome in {"discovered", "updated"}:
                    ingested += 1
                elif outcome == "duplicate":
                    duplicates += 1
            except Exception:
                continue

        summary["boards_checked"] += 1
        if err:
            summary["boards_blocked"] += 1
            source.last_failure_at = now
            source.last_error = err[:255]
            source.failure_count = int(source.failure_count or 0) + 1
        else:
            summary["boards_succeeded"] += 1
            source.last_success_at = now
            source.last_error = ""
            source.discovered_count = int(source.discovered_count or 0) + ingested
            source.duplicate_count = int(source.duplicate_count or 0) + duplicates
        summary["jobs_ingested"] += ingested
        entry = {
            "key": source.key,
            "name": source.name or source.key,
            "found": len(listings),
            "ingested": ingested,
            "duplicates": duplicates,
            "status": "blocked" if err else "ok",
            "error": err,
            "url": search_url,
        }
        summary["per_source"].append(entry)
        # Short commits + retry: long multi-board searches used to hit "database is locked" on Windows.
        commit_with_retry(db)
        if on_progress is not None:
            on_progress(summary)

    summary["companies"] = sorted(seen_companies)
    return summary
