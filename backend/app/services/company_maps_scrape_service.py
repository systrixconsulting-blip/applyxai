"""Google Maps–oriented company discovery via own crawl (same stack as company profiling).

Uses Playwright + httpx — no Firecrawl. Google Maps / SERP stages are best-effort;
parsed public listing text is the source of truth for upserts.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response, paginate
from backend.app.models.company_directory import CompanyDirectoryProfile, CompanyMapsScrapeJob
from backend.app.services import company_classification, company_directory_service, company_intelligence
from backend.app.services.outreach.url_safety import is_url_safe_for_fetch

logger = logging.getLogger("applyxai.company_maps_scrape")

ALLOWED_LIMITS = frozenset({100, 500, 1000, 5000})

_RATING_RE = re.compile(r"(?:rating|★|stars?)[^\d]{0,12}(\d(?:\.\d)?)\s*(?:/\s*5)?", re.I)
_REVIEWS_RE = re.compile(r"([\d,]+)\s*(?:google\s+)?reviews?", re.I)
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
_WEBSITE_RE = re.compile(r"https?://[^\s)\"'<>]+", re.I)
_PLACE_ID_RE = re.compile(r"(?:place_id[=:]|!1s)([A-Za-z0-9_-]{10,})", re.I)
_GLASSDOOR_RATING_RE = re.compile(r"(?:overall\s+)?(?:rating|score)[^\d]{0,16}(\d(?:\.\d)?)", re.I)
_GLASSDOOR_REVIEWS_RE = re.compile(r"([\d,]+)\s*(?:employee\s+)?reviews?", re.I)
_CAPTCHA_HINT = re.compile(r"\b(captcha|unusual traffic|detected unusual|not a robot)\b", re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_H3_RE = re.compile(r"<h3[^>]*>(.*?)</h3>", re.I | re.S)
_ANCHOR_RE = re.compile(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.I | re.S)
_POLITE_DELAY_SEC = 0.4
_BROWSER_TIMEOUT_MS = 18_000
_MAX_HITS_PER_QUERY = 25


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _empty_stats() -> dict:
    return {
        "searched": 0,
        "parsed": 0,
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "enriched": 0,
        "errors": [],
        "warnings": [],
    }


def check_prerequisites(db: Session) -> None:
    """Maps scrape uses local Playwright/httpx crawl — no external scrape API key required."""
    _ = db


def job_out(job: CompanyMapsScrapeJob) -> dict:
    stats = job.stats if isinstance(job.stats, dict) else {}
    return {
        "id": str(job.id),
        "industry": job.industry,
        "city": job.city,
        "state": job.state,
        "country": job.country,
        "limit": job.limit,
        "attestation": bool(job.attestation),
        "status": job.status,
        "stats": stats,
        "error_message": job.error_message or "",
        "started_at": _iso(job.started_at),
        "finished_at": _iso(job.finished_at),
        "created_at": _iso(job.created_at),
    }


def list_jobs(db: Session, params: PageParams) -> dict:
    stmt = select(CompanyMapsScrapeJob).order_by(CompanyMapsScrapeJob.created_at.desc())
    items, total = paginate(db, stmt, params)
    return page_response([job_out(j) for j in items], total, params)


def get_job(db: Session, job_id: uuid.UUID) -> CompanyMapsScrapeJob:
    job = db.get(CompanyMapsScrapeJob, job_id)
    if job is None:
        raise AppError("NOT_FOUND", "Maps scrape job not found.", 404)
    return job


def create_job(
    db: Session,
    *,
    admin_user_id: uuid.UUID | None,
    industry: str,
    city: str,
    state: str,
    country: str,
    limit: int,
    attestation: bool,
) -> CompanyMapsScrapeJob:
    industry_s = " ".join((industry or "").split()).strip()
    city_s = " ".join((city or "").split()).strip()
    state_s = " ".join((state or "").split()).strip()
    country_s = " ".join((country or "").split()).strip()
    if len(industry_s) < 2:
        raise AppError("VALIDATION_ERROR", "Industry type is required.", 422)
    if len(city_s) < 2:
        raise AppError("VALIDATION_ERROR", "City is required.", 422)
    if len(country_s) < 2:
        raise AppError("VALIDATION_ERROR", "Country is required.", 422)
    if not attestation:
        raise AppError("ATTESTATION_REQUIRED", "Confirm listings are from public business directories.", 422)
    if int(limit) not in ALLOWED_LIMITS:
        raise AppError("VALIDATION_ERROR", "Limit must be 100, 500, 1000, or 5000.", 422)
    job = CompanyMapsScrapeJob(
        created_by_user_id=admin_user_id,
        industry=industry_s[:190],
        city=city_s[:120],
        state=state_s[:120],
        country=country_s[:120],
        limit=int(limit),
        attestation=True,
        status="queued",
        stats=_empty_stats(),
    )
    db.add(job)
    db.flush()
    return job


def cancel_job(db: Session, job_id: uuid.UUID) -> CompanyMapsScrapeJob:
    job = get_job(db, job_id)
    if job.status not in {"queued", "running"}:
        raise AppError("CONFLICT", f"Cannot cancel a job in status {job.status}.", 409)
    job.status = "cancelled"
    job.finished_at = _now()
    db.flush()
    return job


def _job_was_cancelled(db: Session, job_id: uuid.UUID) -> bool:
    row = db.get(CompanyMapsScrapeJob, job_id)
    return bool(row and row.status == "cancelled")


def _celery_broker_ready() -> bool:
    """True only when Redis/Celery broker answers a quick ping (avoid queued-forever jobs)."""
    try:
        from backend.app.worker import configured_broker_url

        if not configured_broker_url():
            return False
        import redis
        from backend.app.core.config import get_settings

        url = (get_settings().REDIS_URL or configured_broker_url()).strip()
        if not url:
            return False
        redis.Redis.from_url(url, socket_connect_timeout=0.5, socket_timeout=0.5).ping()
        return True
    except Exception:
        return False


def _run_job_in_background_thread(job_id: uuid.UUID) -> None:
    import threading

    def _run() -> None:
        from backend.app.core.database import SessionLocal

        with SessionLocal() as thread_db:
            try:
                run_scrape_job(thread_db, job_id)
                thread_db.commit()
            except Exception:
                thread_db.rollback()
                logger.exception("Background company maps scrape %s failed", job_id)

    threading.Thread(target=_run, name=f"company-maps-scrape-{job_id}", daemon=True).start()


def dispatch_job(db: Session, job: CompanyMapsScrapeJob) -> CompanyMapsScrapeJob:
    """Queue via Celery when broker is up; otherwise run in a daemon thread immediately."""
    job_id = job.id
    if _celery_broker_ready():
        try:
            from backend.app.worker import run_company_maps_scrape_job

            run_company_maps_scrape_job.delay(str(job_id))
            return job
        except Exception:
            logger.info("Celery publish failed; running company maps scrape %s in background thread", job_id)
    else:
        logger.info("Celery broker down; running company maps scrape %s in background thread", job_id)
    _run_job_in_background_thread(job_id)
    return job


def build_search_queries(*, industry: str, city: str, state: str, country: str) -> list[str]:
    place = ", ".join(p for p in (city, state, country) if p)
    base = f"{industry} in {place}".strip()
    state_bit = f" {state}" if state else ""
    return [
        base,
        f"{industry} companies in {city}{state_bit} {country}",
        f"{industry} near {city} {country}",
        f'"{industry}" "{city}" "{country}" site:maps.google.com OR site:google.com/maps',
        f"{industry} {city}{state_bit} {country} -wikipedia -quora -youtube",
        f"{industry} companies {city} site:goodfirms.co OR site:clutch.co OR site:justdial.com",
        f"{industry} {city}{state_bit} {country} business directory",
    ]


def _is_maps_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    path = (urlparse(url).path or "").lower()
    if "google." in host and ("/maps" in path or "maps" in host):
        return True
    if host.endswith("maps.app.goo.gl") or host.endswith("goo.gl"):
        return True
    return False


def _clean_url(url: str) -> str:
    return (url or "").strip().rstrip(".,);]'\"")


def _html_to_text(html: str) -> str:
    text = _TAG_RE.sub(" ", html or "")
    return _WS_RE.sub(" ", text).strip()


def _unwrap_redirect_href(href: str) -> str:
    raw = (href or "").strip()
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = "https:" + raw
    host = (urlparse(raw).hostname or "").lower()
    if raw.startswith("/url?"):
        qs = parse_qs(urlparse(raw).query)
        raw = (qs.get("q") or qs.get("url") or [""])[0]
    elif "google." in host and "/url?" in raw:
        qs = parse_qs(urlparse(raw).query)
        raw = (qs.get("q") or qs.get("url") or [""])[0]
    elif "duckduckgo.com" in host and "uddg=" in raw:
        qs = parse_qs(urlparse(raw).query)
        raw = (qs.get("uddg") or [""])[0]
    return _clean_url(unquote(raw.replace("&amp;", "&")))


def _normalize_hit_url(url: str) -> str:
    href = _unwrap_redirect_href(url)
    if href.startswith("//"):
        href = "https:" + href
    if not href.lower().startswith(("http://", "https://")):
        return ""
    host = (urlparse(href).hostname or "").lower()
    if host.endswith("duckduckgo.com") or host.endswith("duck.com"):
        return ""
    if not is_url_safe_for_fetch(href, resolve_dns=False):
        return ""
    return href[:1024]


def _open_browser():
    from backend.app.services import company_web_profiler

    return company_web_profiler._open_browser()


def _browser_get(browser, url: str) -> str:
    from backend.app.services import company_web_profiler

    return company_web_profiler._browser_get(browser, url)


def _fetch_page(url: str, browser=None) -> str:
    from backend.app.services import company_web_profiler

    return company_web_profiler._fetch_page(url, browser=browser)


def _google_search_url(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}&hl=en&num=20&gl=in"


def _maps_search_url(query: str) -> str:
    return f"https://www.google.com/maps/search/{quote_plus(query)}"


def _duckduckgo_search_url(query: str) -> str:
    return f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"


def _extract_serp_hits(html: str) -> list[dict[str, str]]:
    """Best-effort parse of public Google / DuckDuckGo SERP anchors into hit dicts."""
    hits: list[dict[str, str]] = []
    seen: set[str] = set()

    for match in _ANCHOR_RE.finditer(html or ""):
        href = _normalize_hit_url(match.group(1))
        if not href or href in seen:
            continue
        host = (urlparse(href).hostname or "").lower()
        if any(x in host for x in ("google.", "gstatic.", "youtube.com", "duckduckgo.com", "bing.com")):
            # Keep Google Maps place URLs; drop other Google chrome.
            if not _is_maps_url(href):
                continue
        title = _html_to_text(match.group(2))[:300]
        if not title:
            # Look for a nearby h3 after this anchor start
            start = match.end()
            h3 = _H3_RE.search((html or "")[start : start + 400])
            if h3:
                title = _html_to_text(h3.group(1))[:300]
        snippet = ""
        # Small window of following text for rating/phone hints
        window = _html_to_text((html or "")[match.end() : match.end() + 500])[:400]
        if window and window.lower() != title.lower():
            snippet = window
        seen.add(href)
        hits.append({"url": href, "title": title, "description": snippet})
        if len(hits) >= _MAX_HITS_PER_QUERY:
            break

    # Secondary: raw /url?q= and maps place links embedded in scripts
    if len(hits) < 5:
        for match in re.finditer(
            r"https?://(?:www\.)?google\.[^/\"'\s]+/maps/place/[^\"'\s<>]+",
            html or "",
            re.I,
        ):
            href = _normalize_hit_url(match.group(0).replace("\\u003d", "=").replace("\\/", "/"))
            if not href or href in seen:
                continue
            seen.add(href)
            # Decode place name from path when possible
            path = urlparse(href).path or ""
            place = ""
            if "/maps/place/" in path:
                place = unquote(path.split("/maps/place/", 1)[-1].split("/", 1)[0].replace("+", " "))
            hits.append({"url": href, "title": place, "description": ""})
            if len(hits) >= _MAX_HITS_PER_QUERY:
                break
    return hits


def _extract_maps_place_hits(html: str) -> list[dict[str, str]]:
    """Extract /maps/place/ links and titles from a Maps search results page."""
    hits: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in re.finditer(
        r'href="(/maps/place/[^"]+|https?://[^"]+/maps/place/[^"]+)"[^>]*>(.*?)</a>',
        html or "",
        re.I | re.S,
    ):
        raw = match.group(1)
        if raw.startswith("/"):
            raw = "https://www.google.com" + raw
        href = _normalize_hit_url(raw)
        if not href or href in seen or not _is_maps_url(href):
            continue
        title = _html_to_text(match.group(2))[:300]
        if not title:
            title = _name_from_maps_url(href)
        seen.add(href)
        hits.append({"url": href, "title": title, "description": ""})
        if len(hits) >= _MAX_HITS_PER_QUERY:
            break
    if len(hits) < 3:
        hits.extend(
            h
            for h in _extract_serp_hits(html)
            if h["url"] not in seen and _is_maps_url(h["url"])
        )
    return hits[:_MAX_HITS_PER_QUERY]


def _extract_ddg_hits(html: str) -> list[dict[str, str]]:
    """Parse DuckDuckGo HTML results, including //duckduckgo.com/l/?uddg= redirects."""
    hits: list[dict[str, str]] = []
    seen: set[str] = set()
    # Primary anchors
    for match in re.finditer(
        r'<a[^>]+class="[^"]*(?:result__a|result-link)[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        html or "",
        re.I | re.S,
    ):
        href = _normalize_hit_url(match.group(1))
        if not href or href in seen:
            continue
        title = _html_to_text(match.group(2))[:300]
        seen.add(href)
        hits.append({"url": href, "title": title, "description": ""})
        if len(hits) >= _MAX_HITS_PER_QUERY:
            return hits
    # Fallback: any uddg= destinations
    for match in re.finditer(r"[?&]uddg=([^&\"']+)", html or "", re.I):
        href = _normalize_hit_url("https://duckduckgo.com/l/?uddg=" + match.group(1))
        if not href or href in seen:
            continue
        seen.add(href)
        hits.append({"url": href, "title": "", "description": ""})
        if len(hits) >= _MAX_HITS_PER_QUERY:
            break
    return hits


def search_web_hits(
    query: str,
    *,
    browser=None,
    limit: int = 20,
    prefer_maps: bool = True,
) -> dict[str, Any]:
    """Discover listing URLs via Maps search + Google SERP + DuckDuckGo HTML (no Firecrawl)."""
    hits: list[dict[str, str]] = []
    seen: set[str] = set()
    errors: list[str] = []
    web_query = query if not prefer_maps else f"{query} google maps"

    def _take(batch: list[dict[str, str]]) -> None:
        for hit in batch:
            url = _clean_url(hit.get("url") or "")
            title = (hit.get("title") or "")[:300]
            if not url or url in seen or not _is_useful_hit(url, title):
                continue
            seen.add(url)
            hits.append(
                {
                    "url": url,
                    "title": title,
                    "description": (hit.get("description") or "")[:500],
                }
            )
            if len(hits) >= limit:
                return

    # 1) Google Maps search results (best source for place cards)
    if prefer_maps and browser is not None:
        try:
            html = _browser_get(browser, _maps_search_url(query))
            time.sleep(_POLITE_DELAY_SEC)
            if _CAPTCHA_HINT.search(html or ""):
                errors.append("Google Maps challenged the request; falling back to web search.")
            else:
                _take(_extract_maps_place_hits(html))
        except Exception as exc:
            errors.append(f"Maps search failed: {exc}"[:180])

    # 2) Google web SERP (maps + business cards)
    if len(hits) < limit and browser is not None:
        try:
            html = _browser_get(browser, _google_search_url(web_query))
            time.sleep(_POLITE_DELAY_SEC)
            text = _html_to_text(html)
            if _CAPTCHA_HINT.search(html or "") or "unusual traffic" in text.lower():
                errors.append("Google search blocked or challenged; using DuckDuckGo fallback.")
            else:
                _take(_extract_serp_hits(html))
        except Exception as exc:
            errors.append(f"Google search failed: {exc}"[:180])

    # 3) DuckDuckGo HTML (httpx) — works without Playwright and without Firecrawl
    if len(hits) < max(3, limit // 3):
        try:
            from backend.app.services import company_web_profiler

            for ddg_q in (query, web_query if web_query != query else ""):
                if not ddg_q or len(hits) >= limit:
                    continue
                html = company_web_profiler._http_get(_duckduckgo_search_url(ddg_q))
                time.sleep(_POLITE_DELAY_SEC)
                _take(_extract_ddg_hits(html))
        except Exception as exc:
            errors.append(f"DuckDuckGo search failed: {exc}"[:180])

    return {"ok": True, "hits": hits[:limit], "empty": len(hits) == 0, "errors": errors}


def scrape_page_text(url: str, *, browser=None) -> str:
    """Fetch a public page and return plain text (profiler-style crawl)."""
    try:
        html = _fetch_page(url, browser=browser)
    except Exception as exc:
        logger.debug("Page fetch failed for %s: %s", url[:80], exc)
        return ""
    if not html:
        return ""
    return _html_to_text(html)[:20_000]


_DIRECTORY_HOSTS = (
    "goodfirms.co",
    "clutch.co",
    "justdial.com",
    "sulekha.com",
    "indiamart.com",
    "dir.indiamart.com",
    "designrush.com",
    "themanifest.com",
    "selectedfirms.co",
    "ambitionbox.com",
    "glassdoor.com",
)


def _is_directory_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in _DIRECTORY_HOSTS)


def _is_useful_hit(url: str, title: str = "") -> bool:
    """Drop bare Maps chrome and empty search shells; keep places + business pages."""
    href = _clean_url(url)
    if not href:
        return False
    host = (urlparse(href).hostname or "").lower()
    path = (urlparse(href).path or "").lower()
    if host.endswith("yandex.com") or host.endswith("bing.com"):
        return False
    if _is_maps_url(href):
        if "/maps/place/" in path or "/maps/place/" in href.lower():
            return True
        # maps/search shells are opened directly by prefer_maps; skip as hit targets
        return False
    if "mapfiles" in path or path in {"", "/"}:
        if "google." in host:
            return False
    title_l = (title or "").lower()
    if title_l in {"google maps", "maps", "search"}:
        return False
    return True


_NAME_SUFFIX_SEPS = (
    " - Google Maps",
    " | Google Maps",
    " – Google Maps",
    " · Google Maps",
    " - GoodFirms",
    " | GoodFirms",
    " - Clutch",
    " | Clutch",
    " - Justdial",
    " | Justdial",
    " - IndiaMART",
    " | IndiaMART",
    " - AmbitionBox",
    " | AmbitionBox",
    " | Official Website",
    " - Official Site",
    " | LinkedIn",
)


def _name_from_maps_url(url: str) -> str:
    """Decode a human company name from /maps/place/<Name>/... when the SERP title is empty."""
    path = urlparse(url or "").path or ""
    if "/maps/place/" not in path:
        return ""
    raw = path.split("/maps/place/", 1)[-1]
    segment = raw.split("/", 1)[0]
    # Drop coordinate / data blobs mistakenly glued onto the name
    segment = segment.split("@", 1)[0]
    segment = segment.split("!", 1)[0]
    name = unquote(segment.replace("+", " ")).strip()
    name = _WS_RE.sub(" ", name).strip(" -·|,")
    if len(name) < 2:
        return ""
    return _company_name_from_title(name) or name[:255]


def _company_name_from_title(title: str) -> str:
    name = " ".join((title or "").split()).strip()
    if not name:
        return ""
    low = name.lower()
    for sep in _NAME_SUFFIX_SEPS:
        idx = low.find(sep.lower())
        if idx > 0:
            name = name[:idx].strip()
            low = name.lower()
            break
    # Drop listicle / category / SERP chrome titles — not a single employer
    if any(
        x in low
        for x in (
            "best ",
            "top ",
            "list of ",
            "companies in ",
            "company in ",
            "near me",
            "how many ",
            "how to ",
            "what is ",
            "wikipedia",
            "quora",
            "youtube",
            "salary in ",
            "jobs in ",
            "vacancies",
            "hiring in ",
        )
    ):
        return ""
    # Reject pure category lines like "IT Services Bangalore"
    if re.fullmatch(r"[\w\s&/.-]{0,40}\b(companies|services|agency|agencies|consultants)\b[\w\s&/.-]{0,40}", low):
        if not re.search(r"\b(pvt|private|ltd|limited|inc|llc|corp|technologies|solutions|systems)\b", low):
            # Still allow real firm names that happen to include "services"
            if low.startswith(("best ", "top ")) or " in " in low:
                return ""
    name = name.strip(" -·|,")
    if len(name) < 2:
        return ""
    return name[:255]


def _is_plausible_company_name(name: str, *, industry: str = "", city: str = "") -> bool:
    cleaned = _company_name_from_title(name) if name else ""
    if len(cleaned) < 2:
        return False
    low = cleaned.lower()
    # Reject names that are just the search industry / city
    industry_l = " ".join((industry or "").lower().split())
    city_l = " ".join((city or "").lower().split())
    if industry_l and low == industry_l:
        return False
    if city_l and low == city_l:
        return False
    if industry_l and city_l and low in {f"{industry_l} {city_l}", f"{industry_l} in {city_l}"}:
        return False
    if low in {"google maps", "maps", "search", "results", "home", "login"}:
        return False
    return True


def expand_directory_hits(url: str, *, browser=None, limit: int = 40) -> list[dict[str, str]]:
    """Crawl a public directory page and pull company-like anchors."""
    try:
        html = _fetch_page(url, browser=browser)
    except Exception:
        return []
    if not html:
        return []
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in _ANCHOR_RE.finditer(html):
        href = _normalize_hit_url(match.group(1))
        title = _html_to_text(match.group(2))[:300]
        if not href or href in seen:
            continue
        host = (urlparse(href).hostname or "").lower()
        # Keep deep profile links on the same directory, or outbound company sites
        same_dir = _is_directory_url(href)
        path = (urlparse(href).path or "").strip("/")
        if same_dir and path.count("/") < 1:
            continue
        name = _company_name_from_title(title)
        if len(name) < 3:
            continue
        if any(x in name.lower() for x in ("login", "sign up", "pricing", "contact us", "about us", "blog")):
            continue
        # Prefer profile-ish paths
        if same_dir and not any(x in href.lower() for x in ("/company", "/profile", "/firms/", "/agency", "/business")):
            if path.count("/") < 2:
                continue
        seen.add(href)
        website = ""
        if not same_dir and not _is_maps_url(href):
            website = company_directory_service.own_site_from_url(href) or href
        out.append(
            {
                "url": href if _is_maps_url(href) else (website or href),
                "title": name,
                "description": f"From directory {urlparse(url).hostname}",
                "website": website,
            }
        )
        if len(out) >= limit:
            break
    return out


def _parse_listing(title: str, url: str, snippet: str = "", markdown: str = "") -> dict:
    text = "\n".join(p for p in (title, snippet, markdown) if p)
    # Prefer a cleaned employer name; fall back to the Maps place path when SERP title is a listicle.
    name = _company_name_from_title(title)
    if not name and _is_maps_url(url):
        name = _name_from_maps_url(url)
    if not name and markdown:
        # First non-empty line of the place page is often the business name
        for line in (markdown or "").splitlines():
            cand = _company_name_from_title(line)
            if cand and _is_plausible_company_name(cand):
                name = cand
                break
    website = ""
    for match in _WEBSITE_RE.finditer(text):
        cand = _clean_url(match.group(0))
        if _is_maps_url(cand):
            continue
        own = company_directory_service.own_site_from_url(cand)
        if own:
            website = own
            break
    phone = ""
    m_phone = _PHONE_RE.search(text)
    if m_phone:
        phone = re.sub(r"\s+", " ", m_phone.group(0)).strip()[:40]
    rating = ""
    m_rating = _RATING_RE.search(text)
    if m_rating:
        rating = m_rating.group(1)
    reviews = ""
    m_reviews = _REVIEWS_RE.search(text)
    if m_reviews:
        reviews = m_reviews.group(1).replace(",", "")
    place_id = ""
    m_place = _PLACE_ID_RE.search(url) or _PLACE_ID_RE.search(text)
    if m_place:
        place_id = m_place.group(1)[:120]
    maps_url = _clean_url(url)[:1024] if url and _is_maps_url(url) else ""
    return {
        "name": (name or "")[:255],
        "maps_url": maps_url,
        "website": website[:512],
        "phone": phone,
        "google_rating": rating,
        "google_review_count": reviews,
        "place_id": place_id,
        "snippet": snippet[:1000],
    }


def _parse_glassdoor(markdown: str, url: str) -> dict:
    text = markdown or ""
    rating = ""
    m_rating = _GLASSDOOR_RATING_RE.search(text)
    if m_rating:
        rating = m_rating.group(1)
    reviews = ""
    m_reviews = _GLASSDOOR_REVIEWS_RE.search(text)
    if m_reviews:
        reviews = m_reviews.group(1).replace(",", "")
    return {
        "glassdoor_url": _clean_url(url)[:1024],
        "glassdoor_rating": rating,
        "glassdoor_review_count": reviews,
    }


def _location_line(*, city: str, state: str, country: str, snippet: str = "") -> str:
    parts = [p for p in (city, state, country) if p]
    if parts:
        return ", ".join(parts)
    return " ".join((snippet or "").split())[:255]


def _upsert_company(
    db: Session,
    *,
    listing: dict,
    industry: str,
    city: str,
    state: str,
    country: str,
) -> tuple[str, CompanyDirectoryProfile | None]:
    """Returns (created|updated|skipped, profile)."""
    name = (listing.get("name") or "").strip()
    if len(name) < 2:
        return "skipped", None
    loc = _location_line(city=city, state=state, country=country, snippet=listing.get("snippet") or "")
    if not (city or loc):
        return "skipped", None

    maps_url = listing.get("maps_url") or ""
    place_id = listing.get("place_id") or ""
    # Dedupe by place_id / maps URL in intelligence when possible
    if place_id or maps_url:
        for row in db.scalars(select(CompanyDirectoryProfile).limit(5000)).all():
            intel = row.intelligence if isinstance(row.intelligence, dict) else {}
            locs = intel.get("locations") if isinstance(intel.get("locations"), dict) else {}
            if place_id and str(locs.get("place_id") or "") == place_id:
                profile = row
                created = False
                break
            if maps_url and str(locs.get("google_maps_url") or "") == maps_url:
                profile = row
                created = False
                break
        else:
            profile = None
            created = False
    else:
        profile = None
        created = False

    if profile is None:
        existing = company_directory_service.get_profile(db, name)
        if existing is None:
            profile = company_directory_service.record_details(
                db,
                name,
                website=listing.get("website") or "",
                location=loc,
                industry=industry,
                schedule_followups=False,
            )
            created = True
        else:
            profile = existing
            created = False
            company_directory_service.record_details(
                db,
                name,
                website=listing.get("website") or "",
                location=loc,
                industry=industry,
                schedule_followups=False,
            )

    if profile is None:
        return "skipped", None

    slug = company_classification.normalize_industry(industry)
    industry_label = company_classification.industry_label(slug) if slug else industry

    incoming = company_intelligence.empty_intelligence()
    incoming["basic"]["brand_name"] = name
    incoming["basic"]["registered_name"] = name
    incoming["basic"]["website"] = listing.get("website") or profile.website or ""
    incoming["basic"]["industry"] = (industry_label or industry)[:255]
    incoming["basic"]["headquarters"] = loc[:512]
    incoming["locations"]["city"] = city[:255]
    incoming["locations"]["state"] = state[:255]
    incoming["locations"]["country"] = country[:255]
    incoming["locations"]["headquarters_address"] = loc[:512]
    incoming["locations"]["google_maps_url"] = maps_url
    incoming["locations"]["place_id"] = place_id
    incoming["locations"]["phone"] = listing.get("phone") or ""
    incoming["reputation"]["google_rating"] = listing.get("google_rating") or ""
    incoming["reputation"]["google_review_count"] = listing.get("google_review_count") or ""
    incoming["reputation"]["maps_scraped_at"] = _now().isoformat()
    if listing.get("glassdoor_url"):
        incoming["social"]["glassdoor"] = listing["glassdoor_url"]
    if listing.get("glassdoor_rating"):
        incoming["reputation"]["glassdoor_rating"] = listing["glassdoor_rating"]
    if listing.get("glassdoor_review_count"):
        incoming["reputation"]["glassdoor_review_count"] = listing["glassdoor_review_count"]

    social = listing.get("social") if isinstance(listing.get("social"), dict) else {}
    for key, value in social.items():
        if key in incoming["social"] and value:
            incoming["social"][key] = str(value)[:1024]

    merged = company_intelligence.merge_intelligence(profile.intelligence, incoming)
    profile.intelligence = merged
    flag_modified(profile, "intelligence")
    if not (profile.industry or "").strip() and industry_label:
        profile.industry = industry_label[:255]
    if not (profile.location or "").strip() and loc:
        profile.location = loc[:255]
    if not (profile.website or "").strip() and listing.get("website"):
        profile.website = listing["website"][:512]
    db.flush()
    return ("created" if created else "updated"), profile


def _enrich_social_and_glassdoor(
    db: Session,
    *,
    name: str,
    website: str,
    listing: dict,
    browser=None,
) -> dict:
    """Light enrichment only — homepage social icons. Full profiler/Glassdoor is too slow for bulk Maps scrape."""
    _ = db
    _ = name
    _ = browser
    out = dict(listing)
    social: dict[str, str] = {}
    if website:
        try:
            from backend.app.services import company_web_profiler

            social, _logo = company_web_profiler._signals_from_homepage(website, browser=None)
            if _logo and not out.get("logo_url"):
                out["logo_url"] = _logo
        except Exception:
            logger.debug("Homepage social enrich skipped for %s", website[:80], exc_info=True)
    if social:
        out["social"] = social
    return out


def run_scrape_job(db: Session, job_id: uuid.UUID) -> CompanyMapsScrapeJob:
    job = get_job(db, job_id)
    if job.status == "cancelled":
        return job
    if job.status not in {"queued", "running"}:
        return job

    job.status = "running"
    job.started_at = job.started_at or _now()
    job.stats = _empty_stats()
    db.commit()

    stats = _empty_stats()
    queries = build_search_queries(
        industry=job.industry, city=job.city, state=job.state, country=job.country,
    )
    seen_urls: set[str] = set()
    seen_names: set[str] = set()
    created_names: list[str] = []
    hard_errors = 0
    browser_bundle = _open_browser()
    browser = browser_bundle[2] if browser_bundle else None
    if browser is None:
        stats["warnings"].append(
            "Playwright browser unavailable — using DuckDuckGo HTML search only (Maps page crawl skipped)."
        )

    try:
        for query in queries:
            if _job_was_cancelled(db, job.id):
                break
            if stats["created"] >= job.limit:
                break
            outcome = search_web_hits(query, browser=browser, limit=20)
            stats["searched"] += 1
            for err in outcome.get("errors") or []:
                msg = str(err)[:200]
                if not msg:
                    continue
                # Captcha / challenge messages are soft — still may get DDG hits.
                if "challenged" in msg.lower() or "blocked" in msg.lower() or "fallback" in msg.lower():
                    if msg not in stats["warnings"]:
                        stats["warnings"].append(msg)
                elif msg not in stats["errors"]:
                    stats["errors"].append(msg)
            hits = outcome.get("hits") or []
            if outcome.get("empty") and not hits:
                hard_errors += 1
                continue
            for hit in hits:
                if _job_was_cancelled(db, job.id):
                    break
                if stats["created"] >= job.limit:
                    break
                url = _clean_url(str(hit.get("url") or ""))
                title = str(hit.get("title") or hit.get("name") or "").strip()
                snippet = str(hit.get("description") or hit.get("snippet") or "").strip()
                if not url or url in seen_urls or not _is_useful_hit(url, title):
                    continue
                seen_urls.add(url)

                # Expand public directory pages into individual company hits
                work_hits: list[dict[str, str]] = [{"url": url, "title": title, "description": snippet}]
                if _is_directory_url(url):
                    expanded = expand_directory_hits(url, browser=browser, limit=min(40, job.limit))
                    if expanded:
                        work_hits = expanded

                for item in work_hits:
                    if _job_was_cancelled(db, job.id):
                        break
                    if stats["created"] >= job.limit:
                        break
                    item_url = _clean_url(str(item.get("url") or ""))
                    item_title = str(item.get("title") or "").strip()
                    item_snip = str(item.get("description") or snippet).strip()
                    if not item_url:
                        continue
                    if item_url in seen_urls and item_url != url:
                        continue
                    if item_url != url:
                        seen_urls.add(item_url)

                    page_text = ""
                    if _is_maps_url(item_url):
                        page_text = scrape_page_text(item_url, browser=browser)
                    listing = _parse_listing(item_title, item_url, snippet=item_snip, markdown=page_text)
                    if item.get("website") and not listing.get("website"):
                        listing["website"] = str(item["website"])[:512]
                    if not listing["name"]:
                        listing["name"] = _company_name_from_title(item_title) or _name_from_maps_url(item_url)
                    if not _is_plausible_company_name(
                        listing.get("name") or "",
                        industry=job.industry,
                        city=job.city,
                    ):
                        stats["skipped"] += 1
                        continue
                    listing["name"] = _company_name_from_title(listing["name"]) or listing["name"]
                    # Non-maps directory/company pages: store website, leave maps_url empty
                    if not _is_maps_url(item_url):
                        listing["maps_url"] = ""
                        if not listing.get("website"):
                            own = company_directory_service.own_site_from_url(item_url)
                            if own:
                                listing["website"] = own

                    key = company_directory_service.company_key(listing["name"])
                    if key in seen_names:
                        stats["skipped"] += 1
                        continue
                    seen_names.add(key)
                    stats["parsed"] += 1

                    if stats["created"] < job.limit:
                        listing = _enrich_social_and_glassdoor(
                            db,
                            name=listing["name"],
                            website=listing.get("website") or "",
                            listing=listing,
                            browser=browser,
                        )
                        stats["enriched"] += 1

                    action, profile = _upsert_company(
                        db,
                        listing=listing,
                        industry=job.industry,
                        city=job.city,
                        state=job.state,
                        country=job.country,
                    )
                    if action == "created":
                        stats["created"] += 1
                        if profile:
                            created_names.append(profile.company_name)
                    elif action == "updated":
                        stats["updated"] += 1
                    else:
                        stats["skipped"] += 1

                    job.stats = dict(stats)
                    flag_modified(job, "stats")
                    # Commit progress so admin UI polling can see running stats.
                    if (stats["created"] + stats["updated"]) % 5 == 0 or stats["parsed"] <= 2:
                        db.commit()
                    else:
                        db.flush()

        if created_names:
            # Skip AI during Maps scrape — Gemini credits are unrelated and often exhausted.
            try:
                from backend.app.services import company_logo_service

                company_logo_service.import_logos(db, force=False)
            except Exception:
                logger.exception("Logo import after maps scrape failed")

        job = get_job(db, job_id)
        if job.status == "cancelled":
            job.stats = dict(stats)
            flag_modified(job, "stats")
            db.commit()
            return job
        job.stats = dict(stats)
        flag_modified(job, "stats")
        job.finished_at = _now()
        if hard_errors and stats["created"] == 0 and stats["updated"] == 0 and stats["parsed"] == 0:
            job.status = "failed"
            job.error_message = (stats["errors"][0] if stats["errors"] else "Maps scrape found no listings.")[:500]
        elif hard_errors or stats["errors"]:
            job.status = "completed_with_errors" if (stats["created"] or stats["updated"]) else (
                "failed" if stats["parsed"] == 0 else "completed_with_errors"
            )
            if job.status == "failed":
                job.error_message = (stats["errors"][0] if stats["errors"] else "Maps scrape found no listings.")[:500]
            else:
                job.error_message = ""
        else:
            job.status = "completed"
            job.error_message = ""
        db.commit()
        return job
    except Exception as exc:
        logger.exception("Company maps scrape job %s failed", job_id)
        job = get_job(db, job_id)
        if job.status != "cancelled":
            job.status = "failed"
            job.error_message = str(exc)[:500]
            job.finished_at = _now()
            job.stats = dict(stats)
            flag_modified(job, "stats")
            db.commit()
        return job
    finally:
        if browser_bundle:
            manager, pw, browser_obj = browser_bundle
            try:
                browser_obj.close()
            except Exception:
                pass
            try:
                pw.stop()
            except Exception:
                pass
            try:
                manager.__exit__(None, None, None)
            except Exception:
                pass
