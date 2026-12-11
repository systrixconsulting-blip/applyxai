"""Company directory profiles — public-web profiling and stored HR contacts."""

from __future__ import annotations

import json
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from automation.company_contacts import contact_key, extract_published_contacts, merge_contacts
from backend.app.core.config import PROJECT_ROOT
from backend.app.models import CompanyDirectoryProfile

logger = logging.getLogger("applyxai.company_directory")

_STATUS_IDLE, _STATUS_RUNNING, _STATUS_READY, _STATUS_FAILED = "idle", "running", "ready", "failed"
ENRICH_COOLDOWN = timedelta(days=7)
_MAX_QUERIES = 5
_MAX_HITS = 5
_MAX_SCRAPES = 12
_CELERY_OK: bool | None = None
_CELERY_LOCK = threading.Lock()
_LOCAL_ENRICH_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="company-enrich")

# Bulk progress: in-memory + JSON so API restarts keep totals / resume workers.
_BULK_LOCK = threading.Lock()
_BULK_PROGRESS_PATH = PROJECT_ROOT / "storage" / "bulk_profiling_progress.json"
_BULK_HYDRATED = False
_WORKERS_RESUMED = False
_BULK_PROGRESS: dict[str, Any] = {
    "status": "idle",  # idle | queuing | running | completed | failed
    "total": 0,
    "queued": 0,
    "running": 0,
    "done": 0,
    "failed": 0,
    "skipped_ready": 0,
    "skipped_running": 0,
    "skipped_no_website": 0,
    "message": "",
    "started_at": None,
    "finished_at": None,
    "keys": set(),
}


def _persist_bulk_progress() -> None:
    with _BULK_LOCK:
        payload = {k: v for k, v in _BULK_PROGRESS.items() if k != "keys"}
        payload["keys"] = sorted(str(k) for k in (_BULK_PROGRESS.get("keys") or set()) if k)
    try:
        _BULK_PROGRESS_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = _BULK_PROGRESS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=True), encoding="utf-8")
        tmp.replace(_BULK_PROGRESS_PATH)
    except OSError:
        logger.warning("Could not persist bulk profiling progress to %s", _BULK_PROGRESS_PATH)


def _hydrate_bulk_progress() -> None:
    global _BULK_HYDRATED
    if _BULK_HYDRATED:
        return
    _BULK_HYDRATED = True
    try:
        raw = _BULK_PROGRESS_PATH.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError, TypeError):
        return
    if not isinstance(data, dict):
        return
    keys = {str(k) for k in (data.get("keys") or []) if k}
    with _BULK_LOCK:
        if _BULK_PROGRESS.get("status") not in {"idle", None} and (_BULK_PROGRESS.get("keys") or set()):
            # Live memory already has a newer batch — keep it.
            return
        _BULK_PROGRESS.update({
            "status": str(data.get("status") or "idle"),
            "total": int(data.get("total") or len(keys) or 0),
            "queued": int(data.get("queued") or 0),
            "running": int(data.get("running") or 0),
            "done": int(data.get("done") or 0),
            "failed": int(data.get("failed") or 0),
            "skipped_ready": int(data.get("skipped_ready") or 0),
            "skipped_running": int(data.get("skipped_running") or 0),
            "skipped_no_website": int(data.get("skipped_no_website") or 0),
            "message": str(data.get("message") or ""),
            "started_at": data.get("started_at"),
            "finished_at": data.get("finished_at"),
            "keys": keys,
        })


def _set_bulk_progress(**fields: Any) -> None:
    with _BULK_LOCK:
        _BULK_PROGRESS.update(fields)
    _persist_bulk_progress()


def begin_bulk_progress(*, message: str = "Queuing companies for profiling…") -> None:
    _hydrate_bulk_progress()
    with _BULK_LOCK:
        # Keep in-flight keys when queueing another wave so totals stay honest.
        prev_status = str(_BULK_PROGRESS.get("status") or "idle")
        keep_keys: set[str] = (
            set(_BULK_PROGRESS.get("keys") or set())
            if prev_status in {"queuing", "running"}
            else set()
        )
        _BULK_PROGRESS.update({
            "status": "queuing",
            "total": len(keep_keys),
            "queued": len(keep_keys),
            "running": 0,
            "done": 0,
            "failed": 0,
            "skipped_ready": 0,
            "skipped_running": 0,
            "skipped_no_website": 0,
            "message": message,
            "started_at": _BULK_PROGRESS.get("started_at") or _now().isoformat(),
            "finished_at": None,
            "keys": keep_keys,
        })
    _persist_bulk_progress()


def note_bulk_queued(keys: list[str], *, skipped_ready: int = 0, skipped_running: int = 0, skipped_no_website: int = 0) -> None:
    with _BULK_LOCK:
        key_set: set[str] = set(_BULK_PROGRESS.get("keys") or set())
        key_set.update(k for k in keys if k)
        total = len(key_set)
        _BULK_PROGRESS.update({
            "status": "running" if total else "completed",
            "keys": key_set,
            "total": total,
            "queued": total,
            "running": total,
            "done": 0,
            "failed": 0,
            "skipped_ready": skipped_ready,
            "skipped_running": skipped_running,
            "skipped_no_website": skipped_no_website,
            "message": (
                f"Profiling {total} compan{'y' if total == 1 else 'ies'} in the background…"
                if total
                else "Nothing to profile."
            ),
            "finished_at": None if total else _now().isoformat(),
        })
    _persist_bulk_progress()


def _adopt_running_keys(db: Session) -> list[str]:
    """Ensure every DB row still marked running is tracked in bulk progress."""
    running_keys = list(
        db.scalars(
            select(CompanyDirectoryProfile.company_key).where(
                CompanyDirectoryProfile.status == _STATUS_RUNNING
            )
        ).all()
    )
    if not running_keys:
        return []
    with _BULK_LOCK:
        key_set: set[str] = set(_BULK_PROGRESS.get("keys") or set())
        missing = [k for k in running_keys if k and k not in key_set]
        if missing or str(_BULK_PROGRESS.get("status") or "idle") == "idle":
            key_set.update(k for k in running_keys if k)
            total = max(int(_BULK_PROGRESS.get("total") or 0), len(key_set))
            _BULK_PROGRESS.update({
                "status": "running",
                "keys": key_set,
                "total": total,
                "queued": max(int(_BULK_PROGRESS.get("queued") or 0), total),
                "finished_at": None,
                "started_at": _BULK_PROGRESS.get("started_at") or _now().isoformat(),
                "message": (
                    _BULK_PROGRESS.get("message")
                    or f"Profiling {total} companies in the background…"
                ),
            })
    if missing or running_keys:
        _persist_bulk_progress()
    return running_keys


def resume_interrupted_profiling(db: Session) -> int:
    """After API restart, re-queue profiles left in running (worker pool was wiped)."""
    global _WORKERS_RESUMED
    _hydrate_bulk_progress()
    running_keys = _adopt_running_keys(db)
    if _WORKERS_RESUMED:
        return 0
    _WORKERS_RESUMED = True
    if not running_keys:
        return 0
    logger.info("Resuming interrupted company profiling for %s companies", len(running_keys))
    keys = list(running_keys)

    def _requeue() -> None:
        for key in keys:
            try:
                _enqueue_enrichment_key(key)
            except Exception:
                logger.exception("Failed to resume profiling for %s", key)

    threading.Thread(target=_requeue, name="company-enrich-resume", daemon=True).start()
    return len(keys)


def profiling_progress(db: Session) -> dict[str, Any]:
    """Live bulk/profile progress for the admin Companies page."""
    from sqlalchemy import func

    _hydrate_bulk_progress()
    resume_interrupted_profiling(db)

    running_n = int(
        db.scalar(
            select(func.count()).select_from(CompanyDirectoryProfile).where(
                CompanyDirectoryProfile.status == _STATUS_RUNNING
            )
        )
        or 0
    )
    with _BULK_LOCK:
        meta = dict(_BULK_PROGRESS)
        keys: set[str] = set(meta.get("keys") or set())
        status = str(meta.get("status") or "idle")
        total = int(meta.get("total") or 0)
        started_at = meta.get("started_at")
        message = str(meta.get("message") or "")

    done = 0
    failed = 0
    still_running = 0
    if keys:
        # Chunk IN queries for large bulk sets.
        by_key: dict[str, CompanyDirectoryProfile] = {}
        key_list = list(keys)
        for i in range(0, len(key_list), 800):
            chunk = key_list[i : i + 800]
            for row in db.scalars(
                select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_key.in_(chunk))
            ).all():
                by_key[row.company_key] = row
        for key in keys:
            row = by_key.get(key)
            if row is None:
                done += 1
                continue
            if row.status == _STATUS_RUNNING:
                still_running += 1
            elif row.status == _STATUS_FAILED:
                failed += 1
                done += 1
            else:
                # ready / idle after worker finished or aborted
                done += 1
        total = max(total, len(keys))
        if status in {"queuing", "running"} and still_running == 0 and total > 0:
            status = "completed"
            message = (
                f"Profiling finished: {done - failed} ready, {failed} failed "
                f"(of {total})."
            )
            with _BULK_LOCK:
                _BULK_PROGRESS["status"] = status
                _BULK_PROGRESS["message"] = message
                _BULK_PROGRESS["finished_at"] = _now().isoformat()
                _BULK_PROGRESS["running"] = 0
                _BULK_PROGRESS["done"] = done
                _BULK_PROGRESS["failed"] = failed
                _BULK_PROGRESS["total"] = total
            _persist_bulk_progress()
        elif status in {"queuing", "running"}:
            message = f"Profiling in background: {done} of {total} done · {still_running} running…"
            with _BULK_LOCK:
                prev_done = int(_BULK_PROGRESS.get("done") or 0)
                _BULK_PROGRESS["status"] = "running" if still_running else status
                _BULK_PROGRESS["running"] = still_running
                _BULK_PROGRESS["done"] = done
                _BULK_PROGRESS["failed"] = failed
                _BULK_PROGRESS["total"] = total
                _BULK_PROGRESS["message"] = message
            # Persist occasionally so a restart keeps an accurate done/total watermark.
            if done != prev_done and (done % 25 == 0 or still_running == 0):
                _persist_bulk_progress()
    elif status == "queuing":
        still_running = running_n
        message = message or "Queuing companies for profiling…"
    elif running_n > 0:
        # Last-resort fallback if adopt somehow found nothing to track.
        status = "running"
        total = max(total, running_n)
        still_running = running_n
        message = f"Profiling in background: {done} of {total} done · {still_running} running…"

    active = status in {"queuing", "running"} or still_running > 0
    return {
        "active": active,
        "status": status,
        "total": total or still_running,
        "queued": int(meta.get("queued") or total or 0),
        "running": still_running if keys or status != "idle" else running_n,
        "done": done,
        "failed": failed,
        "skipped_ready": int(meta.get("skipped_ready") or 0),
        "skipped_running": int(meta.get("skipped_running") or 0),
        "skipped_no_website": int(meta.get("skipped_no_website") or 0),
        "message": message,
        "started_at": started_at,
        "finished_at": meta.get("finished_at") if not active else None,
        "percent": int(round((done / total) * 100)) if total else (100 if status == "completed" else 0),
    }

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
    # New companies stay idle until an admin runs profiling from the company page.
    # Optional AI legitimacy follow-up may still be scheduled by callers that want it.
    if schedule_followups:
        try:
            from backend.app.services import company_ai_service

            company_ai_service.schedule_ai_check(display)
        except Exception:
            logger.exception("Failed to queue AI check for new company %s", display)
    return row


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
    """Queue public-web profiling for a company (requires a saved website)."""
    name = str(company_name or "").strip()
    if len(name) < 2:
        return

    def _dispatch() -> None:
        from backend.app.core.database import SessionLocal

        with SessionLocal() as db:
            profile = get_or_create_profile(db, name)
            website = str(profile.website or "").strip()
            if not website.lower().startswith(("http://", "https://")):
                profile.status = _STATUS_FAILED
                profile.error_message = "Add the company website (https://…) before running company profiling."
                db.commit()
                return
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
    skipped_no_website = 0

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
        website = str(profile.website or "").strip()
        if not website.lower().startswith(("http://", "https://")):
            skipped_no_website += 1
            continue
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
    note_bulk_queued(
        keys,
        skipped_ready=skipped_ready,
        skipped_running=skipped_running,
        skipped_no_website=skipped_no_website,
    )
    return {
        "queued": queued,
        "keys": keys,
        "skipped_ready": skipped_ready,
        "skipped_running": skipped_running,
        "skipped_no_website": skipped_no_website,
    }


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
    from backend.app.services.company_intelligence import intelligence_search_queries

    quoted = company.strip()
    # HR contacts + firmographics / careers / ATS intelligence.
    queries = [
        f'"{quoted}" recruiter email OR hiring contact',
        f'"{quoted}" HR talent acquisition contact phone',
        *intelligence_search_queries(quoted),
    ]
    # Prefer unique order while capping scrape fan-out.
    seen: set[str] = set()
    out: list[str] = []
    for query in queries:
        key = query.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(query)
        if len(out) >= _MAX_QUERIES:
            break
    return out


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
    """Public-web profiling: company website + Google/social discovery (no Firecrawl)."""
    from backend.app.services import company_intelligence, company_web_profiler

    key = company_key(key_or_name)
    profile = db.scalar(select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_key == key))
    if profile is None:
        profile = get_or_create_profile(db, key_or_name)
    company = profile.company_name or key_or_name
    website = str(profile.website or "").strip()
    profile.status = _STATUS_RUNNING
    profile.error_message = ""
    db.flush()

    if not website.lower().startswith(("http://", "https://")):
        profile.status = _STATUS_FAILED
        profile.error_message = "Add the company website (https://…) before running company profiling."
        return profile

    try:
        crawled = company_web_profiler.run(company, website)
    except Exception as exc:
        logger.exception("Company web profiler failed for %s", company)
        profile.status = _STATUS_FAILED
        profile.error_message = f"Profiling failed: {exc}"[:2000]
        return profile

    page_corpus = [
        {"url": p.url[:1024], "title": (p.title or "")[:300], "text": (p.text or "")[:8000]}
        for p in crawled.pages
    ]
    # Heuristics always run so firmographics/social fill even when platform AI is off/out of credits.
    heuristic = company_intelligence.heuristic_intelligence(
        company=company,
        website=website or crawled.website,
        about=crawled.about,
        location=crawled.location,
        industry=crawled.industry,
        social=getattr(crawled, "social", None) or {},
        job_links=crawled.job_links,
        pages=page_corpus,
    )
    ai_intel = company_intelligence.extract_intelligence(db, company=company, pages=page_corpus)
    intelligence = company_intelligence.merge_intelligence(getattr(profile, "intelligence", None), heuristic)
    intelligence = company_intelligence.merge_intelligence(intelligence, ai_intel)
    # Always keep crawl-discovered social URLs even if AI returns an empty social block.
    social_block = intelligence.setdefault("social", {})
    if not isinstance(social_block, dict):
        social_block = {}
        intelligence["social"] = social_block
    for key, value in (getattr(crawled, "social", None) or {}).items():
        clean = str(value or "").strip()
        if clean.startswith("http") and key in {"linkedin", "facebook", "twitter", "instagram", "youtube", "github"}:
            social_block[key] = clean[:1024]
    intelligence = company_intelligence.normalize_intelligence(intelligence)
    basic = intelligence.get("basic") if isinstance(intelligence.get("basic"), dict) else {}
    locations = intelligence.get("locations") if isinstance(intelligence.get("locations"), dict) else {}
    careers = intelligence.get("careers") if isinstance(intelligence.get("careers"), dict) else {}

    website_out = website or str(basic.get("website") or "") or crawled.website
    about = crawled.about or str(basic.get("description") or "")
    industry = crawled.industry or str(basic.get("industry") or "")
    location = (
        crawled.location
        or str(basic.get("headquarters") or "")
        or str(locations.get("headquarters_address") or "")
        or ", ".join(
            part for part in (
                str(locations.get("city") or "").strip(),
                str(locations.get("state") or "").strip(),
                str(locations.get("country") or "").strip(),
            ) if part
        )
    )

    job_links: dict[str, dict] = {str(item.get("url") or ""): item for item in crawled.job_links if item.get("url")}
    for career_url in (careers.get("careers_page_url"), careers.get("job_search_page_url")):
        clean = str(career_url or "").strip()
        if clean.startswith("http") and clean not in job_links:
            job_links[clean] = {"url": clean[:1024], "title": "Careers", "source_url": clean[:1024]}

    if website_out or about or industry or location:
        record_details(
            db,
            company,
            website=website_out,
            about=about,
            industry=industry,
            location=location,
        )
    profile = get_profile(db, company) or profile
    # Profiling may refine fields on re-run — prefer newly evidenced values over stale blanks/wrong guesses.
    if website_out:
        profile.website = website_out[:512]
    if about:
        profile.about = about[:2000]
    if industry:
        profile.industry = industry[:255]
    if location:
        profile.location = location[:255]
    existing_contacts = list(profile.contacts or []) if isinstance(profile.contacts, list) else []
    profile.contacts = _merge_directory_contacts(existing_contacts, crawled.contacts)
    profile.job_links = sorted(job_links.values(), key=lambda row: row["url"])[:50]
    profile.source_pages = (crawled.source_pages or [])[:30]

    # Prefer homepage-discovered brand logos over Google favicon placeholders.
    from backend.app.services import company_logo_service

    discovered_logo = str(getattr(crawled, "logo_url", "") or "").strip()
    intel_logo = str(basic.get("logo_url") or "").strip()
    chosen_logo = discovered_logo or intel_logo
    current_logo = str(profile.logo_url or "").strip()
    needs_brand_logo = (not current_logo) or company_logo_service.is_placeholder_logo(current_logo)
    if needs_brand_logo and not chosen_logo and website_out:
        # Fallback when the crawler returned pages but missed logo_url (stale worker / partial crawl).
        try:
            html = company_web_profiler._http_get(website_out)
            chosen_logo = company_web_profiler.extract_logo_url(website_out, html)
        except Exception:
            logger.debug("Homepage logo fallback failed for %s", company, exc_info=True)
    if chosen_logo:
        company_logo_service.apply_logo(profile, chosen_logo, force=needs_brand_logo)
        if isinstance(basic, dict):
            basic["logo_url"] = str(profile.logo_url or chosen_logo)[:1024]
            intelligence["basic"] = basic
    elif not current_logo:
        company_logo_service.ensure_logo(profile)

    # Replace JSON payload + flag_modified so SQLite persists nested social/careers updates.
    from sqlalchemy.orm.attributes import flag_modified

    profile.intelligence = dict(intelligence)
    flag_modified(profile, "intelligence")
    profile.last_enriched_at = _now()

    has_signal = bool(
        profile.contacts
        or profile.job_links
        or profile.source_pages
        or (intelligence.get("coverage") or {}).get("filled")
        or about
    )
    if has_signal:
        profile.status = _STATUS_READY
        # Soft warnings from Google/social blocks — do not fail the run.
        if crawled.warnings:
            profile.error_message = "; ".join(crawled.warnings)[:2000]
        else:
            profile.error_message = ""
    else:
        profile.status = _STATUS_FAILED
        detail = "; ".join(crawled.warnings) if crawled.warnings else ""
        profile.error_message = (
            detail
            or "No public company details or HR contacts found yet. Check the website URL and try again."
        )[:2000]
    return profile


_FIRECRAWL_STALE = re.compile(
    r"(insufficient credits|firecrawl\.dev|plan credits resetting|remaining_credits)",
    re.I,
)


def clear_stale_firecrawl_error(profile: CompanyDirectoryProfile | None) -> bool:
    """Drop leftover Firecrawl billing failures from the old company-profiling path."""
    if profile is None:
        return False
    msg = str(profile.error_message or "")
    if not msg or not _FIRECRAWL_STALE.search(msg):
        return False
    profile.error_message = ""
    if profile.status == _STATUS_FAILED:
        profile.status = _STATUS_IDLE
    return True


def profiling_snapshot(profile: CompanyDirectoryProfile | None) -> dict:
    if profile is None:
        return {"status": _STATUS_IDLE, "last_enriched_at": None, "error": "", "sources_scraped": 0}
    clear_stale_firecrawl_error(profile)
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
