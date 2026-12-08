"""
Search the public web (Firecrawl) for HR contacts and job links when a company appears in automation.
"""

from __future__ import annotations

import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from automation.company_contacts import contact_key, extract_published_contacts, merge_contacts
from backend.app.core.errors import AppError
from backend.app.models import CompanyDirectoryProfile
from backend.app.services import firecrawl_client

logger = logging.getLogger("applyxai.company_directory")

_STATUS_IDLE, _STATUS_RUNNING, _STATUS_READY, _STATUS_FAILED = "idle", "running", "ready", "failed"
ENRICH_COOLDOWN = timedelta(days=7)
_MAX_QUERIES = 4
_MAX_HITS = 5
_MAX_SCRAPES = 10
_CELERY_OK: bool | None = None
_CELERY_LOCK = threading.Lock()
_LOCAL_ENRICH_POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix="company-enrich")

_JOB_URL = re.compile(
    r"https?://(?:[\w.-]+\.)?(?:linkedin\.com/jobs/view/[\w-]+|naukri\.com/[\w/-]*job[\w/-]*|"
    r"boards\.greenhouse\.io/[\w./-]+|jobs\.lever\.co/[\w./-]+|careers\.[\w.-]+/[\w./-]+)",
    re.I,
)
_HR_HINT = re.compile(r"\b(recruiter|talent|hiring|human resources|hr\b|people ops|staffing)\b", re.I)


def company_key(name: str) -> str:
    return " ".join(str(name or "").strip().lower().split())


def _now() -> datetime:
    return datetime.now(timezone.utc)


def get_profile(db: Session, name: str) -> CompanyDirectoryProfile | None:
    key = company_key(name)
    if not key:
        return None
    return db.scalar(select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_key == key))


def record_details(
    db: Session,
    name: str,
    *,
    website: str = "",
    location: str = "",
    industry: str = "",
    about: str = "",
    schedule_followups: bool = True,
) -> CompanyDirectoryProfile | None:
    """Store what we know about a company (from the AI review or enrichment). Only fills blanks, never overwrites."""
    if not str(name or "").strip():
        return None
    profile = get_or_create_profile(db, name, schedule_followups=schedule_followups)
    changed = False
    for field, value in (("website", website), ("location", location), ("industry", industry), ("about", about)):
        cleaned = str(value or "").strip()
        if cleaned and not str(getattr(profile, field) or "").strip():
            limit = 512 if field in {"website"} else 2000
            setattr(profile, field, cleaned[:limit])
            changed = True
    if changed or not str(profile.logo_url or "").strip():
        from backend.app.services import company_logo_service

        if company_logo_service.ensure_logo(profile):
            changed = True
    if changed:
        db.flush()
    return profile


# Hosts that are job boards or social sites, never the company's own website.
_NOT_OWN_SITE = (
    "linkedin.com", "naukri.com", "indeed.com", "glassdoor", "shine.com", "found.com", "wellfound",
    "instahyre.com", "unstop.com", "timesjobs", "freshersworld", "internshala", "facebook.com", "twitter.com",
    "x.com", "youtube.com", "instagram.com", "github.com", "cutshort", "placementindia", "hirastra",
    "jobiba", "jora", "applyxai.test", "ziprecruiter.com", "monster.com", "careerbuilder.com", "simplyhired",
    "zippia.com", "livecareer.com", "careerjet", "jooble", "adzuna", "talent.com", "jobsora",
    "workopolis", "snagajob", "eluta", "resume-builder", "applyxai.test",
    # Company-data aggregators and applicant-tracking hosts: they describe the company, they are not its website.
    "zoominfo.com", "rocketreach", "leadiq.com", "crunchbase.com", "vaia", "growjo", "theorg.com",
    "apollo.io", "lusha.com", "signalhire.com", "dnb.com", "myworkdayjobs.com", "greenhouse.io",
    "lever.co", "ashbyhq.com", "workable.com", "smartrecruiters.com", "icims.com", "breezy.hr",
    "ultipro.com", "successfactors", "taleo", "oraclecloud.com", "jazzhr.com", "pinpoint.com",
)


def own_site_from_url(url: str) -> str:
    """The company's own website (https://domain) when this URL is one, else ""."""
    from urllib.parse import urlparse

    parsed = urlparse(str(url or "").strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    labels = set(host.split("."))
    excluded = any(host == bad or host.endswith("." + bad) or bad in labels for bad in _NOT_OWN_SITE)
    if not host or "." not in host or excluded:
        return ""
    return f"https://{host}"


def get_or_create_profile(db: Session, name: str, *, schedule_followups: bool = True) -> CompanyDirectoryProfile:
    key = company_key(name)
    display = str(name or "").strip()[:255]
    row = get_profile(db, name)
    if row is not None:
        if display and row.company_name != display:
            row.company_name = display
        return row
    row = CompanyDirectoryProfile(company_key=key, company_name=display, status=_STATUS_IDLE)
    db.add(row)
    db.flush()
    # Every new company must get an AI legitimacy check and HR web profiling once listed.
    # Bulk importers pass schedule_followups=False and queue those themselves in batches.
    if schedule_followups:
        try:
            from backend.app.services import company_ai_service

            company_ai_service.schedule_ai_check(display)
        except Exception:
            logger.exception("Failed to queue AI check for new company %s", display)
        try:
            schedule_enrichment(display)
        except Exception:
            logger.exception("Failed to queue HR profiling for new company %s", display)
    return row


def _firecrawl_ready(db: Session) -> bool:
    try:
        from backend.app.services.platform_settings_service import get_effective_firecrawl_api_key

        return bool(get_effective_firecrawl_api_key(db))
    except Exception:
        return False


def _celery_enqueue_available() -> bool:
    """Probe Celery once; avoid multi-second connection refusals on every bulk item."""
    global _CELERY_OK
    with _CELERY_LOCK:
        if _CELERY_OK is not None:
            return _CELERY_OK
        try:
            from backend.app.worker import configured_broker_url

            if not configured_broker_url():
                _CELERY_OK = False
                return False
            import redis
            from backend.app.core.config import get_settings

            settings = get_settings()
            url = (settings.REDIS_URL or configured_broker_url()).strip()
            if not url:
                _CELERY_OK = False
                return False
            redis.Redis.from_url(url, socket_connect_timeout=0.5, socket_timeout=0.5).ping()
            _CELERY_OK = True
        except Exception:
            _CELERY_OK = False
        return _CELERY_OK


def _enqueue_enrichment_key(key: str) -> None:
    """Hand one company key to Celery, or a bounded local pool when the broker is down."""
    if _celery_enqueue_available():
        try:
            from backend.app.worker import run_company_directory_enrichment

            run_company_directory_enrichment.delay(key)
            return
        except Exception:
            with _CELERY_LOCK:
                global _CELERY_OK
                _CELERY_OK = False
    try:
        _LOCAL_ENRICH_POOL.submit(_run_enrichment_sync, key)
    except RuntimeError:
        # Pool shutting down — run inline so short scripts still finish.
        _run_enrichment_sync(key)


def schedule_enrichment(company_name: str, *, force: bool = False) -> None:
    """Queue web profiling for a new company (no-op if Firecrawl is not configured)."""
    name = str(company_name or "").strip()
    if len(name) < 2:
        return

    def _dispatch() -> None:
        from backend.app.core.database import SessionLocal

        with SessionLocal() as db:
            if not _firecrawl_ready(db):
                return
            profile = get_or_create_profile(db, name)
            if not force:
                if profile.status == _STATUS_RUNNING:
                    db.commit()
                    return
                if profile.last_enriched_at and _now() - profile.last_enriched_at < ENRICH_COOLDOWN:
                    db.commit()
                    return
            profile.status = _STATUS_RUNNING
            profile.error_message = ""
            db.commit()
            key = profile.company_key

        _enqueue_enrichment_key(key)

    threading.Thread(target=_dispatch, name="company-enrich-schedule", daemon=True).start()


def schedule_enrichment_bulk(db: Session, names: list[str], *, force: bool = False) -> dict:
    """Queue many companies for HR profiling in one pass. Returns queued / skipped counts and names."""
    from backend.app.core.sqlite_retry import commit_with_retry

    queued: list[str] = []
    skipped_ready = 0
    skipped_running = 0
    if not _firecrawl_ready(db):
        return {"queued": [], "skipped_ready": 0, "skipped_running": 0}

    keys: list[str] = []
    seen: set[str] = set()
    pending_keys: list[str] = []
    batch_size = 25
    for raw in names:
        name = " ".join(str(raw or "").split())
        if len(name) < 2:
            continue
        key = company_key(name)
        if not key or key in seen:
            continue
        seen.add(key)
        profile = get_or_create_profile(db, name)
        if profile.status == _STATUS_RUNNING:
            skipped_running += 1
            continue
        if not force:
            if profile.status == _STATUS_READY and profile.last_enriched_at:
                skipped_ready += 1
                continue
            if profile.last_enriched_at and _now() - profile.last_enriched_at < ENRICH_COOLDOWN:
                skipped_ready += 1
                continue
        profile.status = _STATUS_RUNNING
        profile.error_message = ""
        queued.append(profile.company_name or name)
        keys.append(profile.company_key)
        pending_keys.append(profile.company_key)
        if len(pending_keys) >= batch_size:
            commit_with_retry(db, attempts=20, base_delay=0.15)
            for item in pending_keys:
                _enqueue_enrichment_key(item)
            pending_keys.clear()
    if pending_keys:
        commit_with_retry(db, attempts=20, base_delay=0.15)
        for item in pending_keys:
            _enqueue_enrichment_key(item)
    return {"queued": queued, "skipped_ready": skipped_ready, "skipped_running": skipped_running}


def _run_enrichment_sync(company_key_value: str) -> None:
    from backend.app.core.database import SessionLocal

    with SessionLocal() as db:
        try:
            enrich_profile(db, company_key_value)
            db.commit()
        except Exception:
            logger.exception("Company directory enrichment failed for %s", company_key_value)
            db.rollback()
            profile = db.scalar(
                select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_key == company_key_value)
            )
            if profile is not None:
                profile.status = _STATUS_FAILED
                profile.error_message = "Profiling failed. Try again from the company page."
                db.commit()


def _search_queries(company: str) -> list[str]:
    quoted = company.strip()
    return [
        f'"{quoted}" recruiter email OR hiring contact',
        f'"{quoted}" HR talent acquisition contact phone',
        f'"{quoted}" careers jobs apply site:linkedin.com OR site:naukri.com',
        f'"{quoted}" about headquarters location website',
    ][: _MAX_QUERIES]


def _hit_url(hit: dict[str, Any]) -> str:
    for field in ("url", "link", "sourceURL"):
        value = str(hit.get(field) or "").strip()
        if value.startswith("http"):
            return value
    return ""


def _hit_title(hit: dict[str, Any]) -> str:
    return str(hit.get("title") or hit.get("metadata", {}).get("title") or "")[:300]


def _hit_snippet(hit: dict[str, Any]) -> str:
    parts = [hit.get("description"), hit.get("snippet"), hit.get("markdown")]
    meta = hit.get("metadata") if isinstance(hit.get("metadata"), dict) else {}
    parts.append(meta.get("description"))
    return "\n".join(str(p) for p in parts if p)[:50_000]


def _extract_job_links(text: str, page_url: str) -> list[dict]:
    found: dict[str, dict] = {}
    for match in _JOB_URL.finditer(text or ""):
        url = match.group(0).split("?")[0].rstrip("/")
        if url not in found:
            found[url] = {"url": url[:1024], "title": "", "source_url": page_url[:1024]}
    if page_url and _JOB_URL.search(page_url):
        clean = page_url.split("?")[0]
        if clean not in found:
            found[clean] = {"url": clean[:1024], "title": "", "source_url": clean[:1024]}
    return list(found.values())


def _contacts_from_page(text: str, *, page_url: str, page_title: str) -> list[dict]:
    rows = extract_published_contacts(text)
    out: list[dict] = []
    for row in rows:
        enriched = {**row, "sources": [{"url": page_url[:1024], "title": page_title[:300]}]}
        if _HR_HINT.search(text) and not enriched.get("role"):
            enriched["role"] = "Recruiting / HR (inferred from page)"
        out.append(enriched)
    return out


def _merge_directory_contacts(*groups: list) -> list[dict]:
    merged: dict[str, dict] = {}
    order: list[str] = []
    for group in groups:
        for raw in group or []:
            if not isinstance(raw, dict):
                continue
            base = {k: str(raw.get(k) or "")[:500] for k in ("name", "email", "phone", "role", "link")}
            key = contact_key(base)
            if not key:
                continue
            sources = raw.get("sources") if isinstance(raw.get("sources"), list) else []
            current = merged.get(key)
            if current is None:
                merged[key] = {**base, "sources": list(sources)}
                order.append(key)
                continue
            for field in ("name", "email", "phone", "role", "link"):
                if not current[field] and base[field]:
                    current[field] = base[field]
            for src in sources:
                if isinstance(src, dict) and src.get("url") and src not in current["sources"]:
                    current["sources"].append(src)
    return [merged[k] for k in order]


def enrich_profile(db: Session, key_or_name: str) -> CompanyDirectoryProfile:
    key = company_key(key_or_name)
    profile = db.scalar(select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_key == key))
    if profile is None:
        profile = get_or_create_profile(db, key_or_name)
    company = profile.company_name or key_or_name
    profile.status = _STATUS_RUNNING
    profile.error_message = ""
    db.flush()

    if not _firecrawl_ready(db):
        profile.status = _STATUS_FAILED
        profile.error_message = "Add a Firecrawl API key under Admin → Settings → Integrations."
        return profile

    seen_urls: set[str] = set()
    contacts: list[dict] = []
    job_links: dict[str, dict] = {}
    source_pages: list[dict] = []
    scrape_budget = _MAX_SCRAPES
    website = ""
    about = ""

    for query in _search_queries(company):
        try:
            hits = firecrawl_client.search_web(query, limit=_MAX_HITS, db=db)
        except AppError as exc:
            profile.status = _STATUS_FAILED
            profile.error_message = exc.message[:2000]
            return profile
        for hit in hits:
            url = _hit_url(hit)
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = _hit_title(hit)
            snippet = _hit_snippet(hit)
            # Only trust a "website" when the page actually talks about this company (a job board's
            # results page for "Barri" is not Barri's website).
            if not website and company.strip().lower() in (title or snippet or "").lower():
                website = own_site_from_url(url)
            if not about and snippet and company.strip().lower() in snippet.lower():
                about = " ".join(snippet.split())[:600]
            contacts.extend(_contacts_from_page(snippet, page_url=url, page_title=title))
            for link in _extract_job_links(snippet, url):
                job_links[link["url"]] = link
            if scrape_budget <= 0:
                continue
            scrape_budget -= 1
            data = firecrawl_client.scrape_url(url, db=db)
            markdown = str(data.get("markdown") or data.get("content") or "")
            meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
            page_title = str(meta.get("title") or title)[:300]
            source_pages.append({"url": url[:1024], "title": page_title})
            if not website:
                website = own_site_from_url(url)
            description = str(meta.get("description") or "").strip()
            if description and own_site_from_url(url):
                about = " ".join(description.split())[:600]
            contacts.extend(_contacts_from_page(markdown, page_url=url, page_title=page_title))
            for link in _extract_job_links(markdown, url):
                job_links[link["url"]] = link

    if website:
        record_details(db, company, website=website)
    if about:
        record_details(db, company, about=about)
    profile = get_profile(db, company) or profile
    profile.contacts = _merge_directory_contacts(contacts)
    profile.job_links = sorted(job_links.values(), key=lambda row: row["url"])[:50]
    profile.source_pages = source_pages[:30]
    profile.last_enriched_at = _now()
    profile.status = _STATUS_READY if profile.contacts or profile.job_links else _STATUS_READY
    if not profile.contacts and not profile.job_links:
        profile.error_message = "No public HR contacts or job links found yet. Try again later or add jobs from automation."
    return profile


def profiling_snapshot(profile: CompanyDirectoryProfile | None) -> dict:
    if profile is None:
        return {"status": _STATUS_IDLE, "last_enriched_at": None, "error": "", "sources_scraped": 0}
    return {
        "status": profile.status,
        "last_enriched_at": profile.last_enriched_at.isoformat() if profile.last_enriched_at else None,
        "error": (profile.error_message or "")[:500],
        "sources_scraped": len(profile.source_pages or []),
    }


def directory_contacts_for_api(profile: CompanyDirectoryProfile | None) -> list[dict]:
    if profile is None:
        return []
    out: list[dict] = []
    for row in profile.contacts or []:
        if not isinstance(row, dict):
            continue
        out.append({
            "name": str(row.get("name") or ""),
            "email": str(row.get("email") or ""),
            "phone": str(row.get("phone") or ""),
            "role": str(row.get("role") or ""),
            "link": str(row.get("link") or ""),
            "sources": row.get("sources") if isinstance(row.get("sources"), list) else [],
            "jobs": [],
        })
    return out
