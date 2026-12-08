"""AI review of an employer: is this a real, established company, and does the posting fit it?

One review per company is stored and reused for every job that company posts. The model only gives evidence;
job_verification_service decides what it counts for. It can lift a company the rules could not vouch for,
but it can never clear a posting the rules flagged as a scam.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from sqlalchemy import func, select

from backend.app.core.errors import AppError
from backend.app.models import CompanyAiReview, Job
from backend.app.services import ai_service
from backend.app.services.ai_service import AiTask
from backend.app.services.company_names import looks_like_company
from backend.app.services.job_discovery import company_key
from backend.app.services.platform_settings_service import get_effective_ai

logger = logging.getLogger("applyxai.company_review")

FEATURE = "applications"
FRESH_FOR = timedelta(days=45)
FAILURE_PAUSE_SEC = 600
PER_CALL_TIMEOUT_SEC = 45
VERDICTS = {"genuine", "doubt", "scam"}
COMPANY_TYPES = {
    "mnc", "large_enterprise", "it_services", "product_company", "startup", "bank_finance", "government",
    "staffing_agency", "small_business", "unknown", "suspicious",
}
GENERIC = {"", "confidential", "hiring", "company", "company name", "n/a", "na", "undisclosed", "anonymous", "private"}

_failed: dict[str, float] = {}
_CELERY_OK: bool | None = None
_CELERY_LOCK = threading.Lock()
_LOCAL_AI_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="company-ai")

SYSTEM = """You are a strict recruitment-fraud analyst for an Indian job-application service. You are given an employer name and a job posting that names it. Decide whether the EMPLOYER is a real, established organisation, and whether the posting is consistent with it.

Rules:
- Use only what you actually know. Never invent facts, domains, offices or headcounts. If you do not recognise the company, say so: set recognised=false, verdict="doubt" and a low confidence.
- verdict="genuine" only when you are confident the name is an established real employer (for example a multinational, a large Indian enterprise or IT services firm, a listed company, a bank, a well-known product company or a well-funded startup). The name must match that employer, not a look-alike or misspelling of it.
- A staffing or consulting agency you cannot place, or a small company you do not know, is "doubt", not "genuine".
- verdict="scam" only for strong evidence: a known fraud pattern, a brand being impersonated (look-alike name, unrelated contact domain), or a posting that asks for money, documents or OTPs. Do not call an unfamiliar company a scam just because you do not know it.
- official_domains: the company's real website domains, only if you are sure of them. Otherwise [].
- legitimacy is 0-100 for the employer; confidence is 0-100 for how sure you are of your own verdict.

Reply with one JSON object and nothing else:
{"recognised": bool, "company_type": one of mnc|large_enterprise|it_services|product_company|startup|bank_finance|government|staffing_agency|small_business|unknown|suspicious, "official_domains": [str], "legitimacy": int, "confidence": int, "verdict": "genuine"|"doubt"|"scam", "reasons": [short strings], "red_flags": [short strings, concrete concerns only], "summary": "one or two plain sentences for a recruiter"}"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def key_for(job: Job) -> str:
    # Always from the name: the stored company_key is missing or spelled differently on some rows of the same company.
    return company_key(job.company or "").strip()


@lru_cache(maxsize=1)
def _board_names() -> frozenset[str]:
    from backend.app.services.job_discovery import MANUAL_JOB_SOURCES

    names = {"linkedin", "naukri", "board"}
    for key, name, _url in MANUAL_JOB_SOURCES:
        names.add(key.replace("-", " ").replace("_", " ").lower())
        names.add(name.strip().lower())
    return frozenset(names)


def plausible_employer(name: str | None) -> bool:
    """False for blanks, placeholders, job-board names and job-title fragments scraped in place of a company."""
    text = " ".join(str(name or "").split())
    return (
        len(text) >= 2 and text.lower() not in GENERIC and text.lower() not in _board_names() and looks_like_company(text)
    )


def reviewable(job: Job) -> bool:
    if not plausible_employer(job.company) or not key_for(job):
        return False
    return not any((u or "").lower().find(".applyxai.test") >= 0 for u in (job.application_url, job.employer_website, job.job_url))


def ready(db) -> bool:
    return get_effective_ai(db).feature_on(FEATURE)


def is_fresh(row: CompanyAiReview | None) -> bool:
    return row is not None and _aware(row.checked_at) > _now() - FRESH_FOR


def fresh_reviews(db, keys) -> dict[str, CompanyAiReview]:
    keys = {k for k in keys if k}
    if not keys:
        return {}
    rows = db.scalars(select(CompanyAiReview).where(CompanyAiReview.company_key.in_(keys)))
    return {r.company_key: r for r in rows if is_fresh(r)}


def _context(db, job: Job) -> str:
    from backend.app.services.job_verification_service import _contact_domains, employer_host

    contacts = sorted(set(_contact_domains(job)))[:5]
    parts = [
        f"Employer name: {job.company}",
        f"Job title: {job.title}",
        f"Location: {job.location or job.city or 'not stated'}",
        f"Found on: {job.platform or 'unknown'}",
        f"Employer website host: {employer_host(job) or 'none (only a job-board link)'}",
        f"Contact email domains in the posting: {', '.join(contacts) or 'none'}",
    ]
    # Whatever the directory already knows about this company (from earlier web profiling) helps the AI judge it.
    try:
        from backend.app.services import company_directory_service

        profile = company_directory_service.get_profile(db, job.company or "")
    except Exception:  # noqa: BLE001 - judging must never break because of the directory lookup
        profile = None
    if profile is not None:
        if profile.website:
            parts.append(f"Company website found on the web: {profile.website}")
        if profile.location:
            parts.append(f"Company location on record: {profile.location}")
        if profile.about:
            parts.append(f"About the company: {profile.about[:300]}")
    body = " ".join(((job.description or "") + " " + (job.responsibilities or "")).split())[:1400]
    parts.append(f"Posting text: {body or '(no description available)'}")
    return "\n".join(parts)


def _clean_list(value, limit: int, width: int = 160) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:width] for v in value if str(v).strip()][:limit]


def _clamp(value, default: int = 0) -> int:
    try:
        return max(0, min(100, int(float(value))))
    except (TypeError, ValueError):
        return default


def parse(raw: str) -> dict:
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise AppError("AI_ERROR", "The AI reply was not JSON.", 502)
    try:
        data = json.loads(text[start:end + 1])
    except ValueError as exc:
        raise AppError("AI_ERROR", "The AI reply could not be read.", 502) from exc
    if not isinstance(data, dict):
        raise AppError("AI_ERROR", "The AI reply could not be read.", 502)
    verdict = str(data.get("verdict") or "doubt").lower()
    ctype = str(data.get("company_type") or "unknown").lower()
    domains = []
    for d in _clean_list(data.get("official_domains"), 5, 80):
        host = re.sub(r"^https?://", "", d.lower()).split("/")[0].removeprefix("www.")
        if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host):
            domains.append(host)
    out = {
        "recognised": bool(data.get("recognised")),
        "company_type": ctype if ctype in COMPANY_TYPES else "unknown",
        "official_domains": domains,
        "legitimacy": _clamp(data.get("legitimacy")),
        "confidence": _clamp(data.get("confidence")),
        "verdict": verdict if verdict in VERDICTS else "doubt",
        "reasons": _clean_list(data.get("reasons"), 5),
        "red_flags": _clean_list(data.get("red_flags"), 5),
        "summary": str(data.get("summary") or "").strip()[:500],
    }
    # A model that does not recognise the company cannot vouch for it.
    if not out["recognised"] and out["verdict"] == "genuine":
        out["verdict"] = "doubt"
    return out


def _ask(cfg, job_context: str) -> dict:
    raw = ai_service.complete_with_config(cfg, AiTask.COMPANY_REVIEW, system=SYSTEM, user=job_context, temperature=0, max_tokens=600)
    return parse(raw)


def _store(db, key: str, name: str, result: dict, model: str) -> CompanyAiReview:
    row = db.scalar(select(CompanyAiReview).where(CompanyAiReview.company_key == key))
    if row is None:
        row = CompanyAiReview(company_key=key)
        db.add(row)
    row.company_name = name[:255]
    row.verdict, row.confidence, row.legitimacy = result["verdict"], result["confidence"], result["legitimacy"]
    row.recognised, row.company_type = result["recognised"], result["company_type"]
    row.official_domains, row.reasons, row.red_flags = result["official_domains"], result["reasons"], result["red_flags"]
    row.summary, row.model, row.checked_at = result["summary"], model[:64], _now()
    return row


def _directory_context(db, name: str) -> str:
    """Prompt context when there is no catalogue job — use the directory profile only."""
    from backend.app.services import company_directory_service

    profile = company_directory_service.get_profile(db, name)
    parts = [f"Employer name: {name}", "Job title: (none — directory profile only)", "Found on: company directory"]
    if profile is not None:
        if profile.website:
            parts.append(f"Company website on record: {profile.website}")
        if profile.location:
            parts.append(f"Company location on record: {profile.location}")
        if profile.industry:
            parts.append(f"Industry on record: {profile.industry}")
        if profile.about:
            parts.append(f"About the company: {profile.about[:500]}")
    else:
        parts.append("No website, location, industry or about text on record.")
    parts.append("Posting text: (no job posting available)")
    return "\n".join(parts)


def review_directory_company(db, name: str, *, force: bool = False) -> CompanyAiReview | None:
    """Review one employer from its directory profile when it has no catalogue job.

    Raises AppError when AI is disabled or the name is not a plausible employer.
    Returns None when a fresh review already exists and force is False, or when the provider fails.
    """
    display = " ".join(str(name or "").split())
    if not plausible_employer(display):
        raise AppError("VALIDATION_ERROR", "That does not look like a company name.", 422)
    key = company_key(display).strip()
    if not key:
        raise AppError("VALIDATION_ERROR", "That does not look like a company name.", 422)
    if not ready(db):
        raise AppError("AI_DISABLED", "Platform AI is not enabled for company checks.", 503)

    have = fresh_reviews(db, [key])
    if key in have and not force:
        return have[key]
    if key in _failed and time.monotonic() - _failed[key] < FAILURE_PAUSE_SEC and not force:
        return have.get(key)

    cfg = get_effective_ai(db)
    if not cfg.feature_on(FEATURE):
        raise AppError("AI_DISABLED", "Platform AI is not enabled for company checks.", 503)

    try:
        result = _ask(cfg, _directory_context(db, display))
    except Exception as exc:  # noqa: BLE001
        _failed[key] = time.monotonic()
        logger.warning("AI directory company review failed for %s: %s", key, exc)
        raise AppError("AI_ERROR", "The AI could not review this company right now.", 502) from exc

    row = _store(db, key, display, result, cfg.models.get("strong", ""))
    from backend.app.services import company_directory_service

    domains = row.official_domains or []
    company_directory_service.record_details(
        db, display,
        website=f"https://{domains[0]}" if domains else "",
        location="",
    )
    company_directory_service.schedule_enrichment(display)
    db.flush()
    return row


def review_companies(db, jobs: list[Job], *, max_new: int = 12, force: bool = False) -> tuple[dict[str, CompanyAiReview], set[str]]:
    """Make sure each company among these jobs has a fresh AI review, asking the model for at most max_new of them.

    Returns (every fresh review for these companies, the company keys reviewed just now). Never raises: a provider\n    failure just leaves the company unreviewed for a while.
    """
    picked: dict[str, Job] = {}
    for job in jobs:
        if reviewable(job):
            picked.setdefault(key_for(job), job)
    have = fresh_reviews(db, picked)
    now = time.monotonic()

    def paused(key: str) -> bool:
        return key in _failed and now - _failed[key] < FAILURE_PAUSE_SEC

    todo = [(k, j) for k, j in picked.items() if force or (k not in have and not paused(k))]
    if not todo:
        return have, set()
    try:
        cfg = get_effective_ai(db)
        if not cfg.feature_on(FEATURE):
            return have, set()
    except Exception:  # noqa: BLE001
        return have, set()
    todo = todo[:max_new]
    contexts = {k: _context(db, j) for k, j in todo}
    names = {k: (j.company or "") for k, j in todo}
    model = cfg.models.get("strong", "")
    results: dict[str, dict] = {}
    pool = ThreadPoolExecutor(max_workers=min(6, len(todo)))
    try:
        futures = {k: pool.submit(_ask, cfg, contexts[k]) for k in contexts}
        for k, future in futures.items():
            try:
                results[k] = future.result(timeout=PER_CALL_TIMEOUT_SEC)
            except (AppError, FutureTimeout, Exception) as exc:  # noqa: BLE001 - one bad company must not break the page
                _failed[k] = time.monotonic()
                logger.warning("AI company review failed for %s: %s", k, exc)
    finally:
        pool.shutdown(wait=False)
    by_key = {k: j for k, j in todo}
    for k, result in results.items():
        have[k] = _store(db, k, names[k], result, model)
    if results:
        db.flush()
    # Keep the company listing complete: what the AI is sure of (its website) and the posting's location,
    # then look the company up on the web so the listing shows where it is and what it does.
    from backend.app.services import company_directory_service

    for k in results:
        job = by_key.get(k)
        domains = (have[k].official_domains or []) if have.get(k) else []
        company_directory_service.record_details(
            db, names[k],
            website=f"https://{domains[0]}" if domains else "",
            location=(job.location or job.city or "") if job else "",
        )
        company_directory_service.schedule_enrichment(names[k])
    if results:
        db.flush()
    return have, set(results)


def view(row: CompanyAiReview | None) -> dict | None:
    if row is None:
        return None
    return {
        "verdict": row.verdict, "confidence": row.confidence, "legitimacy": row.legitimacy, "recognised": row.recognised,
        "company_type": row.company_type, "official_domains": row.official_domains or [], "reasons": row.reasons or [],
        "red_flags": row.red_flags or [], "summary": row.summary, "model": row.model,
        "checked_at": _aware(row.checked_at).isoformat(),
    }


def pending(db, jobs: list[Job]) -> int:
    """How many companies among these jobs still wait for a review (so the screen knows to look again shortly)."""
    if not ready(db):
        return 0
    keys = {key_for(j) for j in jobs if reviewable(j)}
    now = time.monotonic()
    keys = {k for k in keys if not (k in _failed and now - _failed[k] < FAILURE_PAUSE_SEC)}
    return len(keys - set(fresh_reviews(db, keys)))


def _celery_enqueue_available() -> bool:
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


def _enqueue_ai_check(name: str, *, force: bool = False) -> bool:
    if _celery_enqueue_available():
        try:
            from backend.app.worker import run_company_ai_check

            run_company_ai_check.delay(name, force)
            return True
        except Exception:
            with _CELERY_LOCK:
                global _CELERY_OK
                _CELERY_OK = False
    try:
        _LOCAL_AI_POOL.submit(run_scheduled_ai_check, name, force=force)
        return True
    except RuntimeError:
        # Interpreter/pool shutting down — fall back to inline so a short script still works.
        try:
            run_scheduled_ai_check(name, force=force)
            return True
        except Exception:
            return False


def run_scheduled_ai_check(name: str, *, force: bool = False) -> str:
    """Background worker entry: AI-check one company (job context when available, else directory)."""
    from backend.app.core.database import SessionLocal

    display = " ".join(str(name or "").split())
    if len(display) < 2 or not plausible_employer(display):
        return "skipped"
    with SessionLocal() as db:
        if not ready(db):
            return "ai_disabled"
        key = company_key(display).strip()
        if not force and key and fresh_reviews(db, [key]).get(key):
            return "fresh"
        job = db.scalar(
            select(Job)
            .where(Job.canonical_job_id.is_(None), func.lower(func.trim(Job.company)) == display.lower())
            .order_by(Job.discovered_at.desc())
            .limit(1)
        )
        try:
            if job is not None and reviewable(job):
                _reviews, fresh = review_companies(db, [job], max_new=1, force=force)
                if fresh:
                    from backend.app.services import job_verification_service

                    job_verification_service.apply_company_reviews(db, fresh)
            else:
                review_directory_company(db, display, force=force)
            db.commit()
            return "checked"
        except AppError as exc:
            db.rollback()
            logger.info("Scheduled AI check skipped for %s: %s", display, exc.code)
            return f"error:{exc.code}"
        except Exception:
            db.rollback()
            logger.exception("Scheduled AI check failed for %s", display)
            return "error"


def schedule_ai_check(company_name: str, *, force: bool = False) -> None:
    """Queue a mandatory AI legitimacy check for a company (no-op when AI is off or review is fresh)."""
    name = " ".join(str(company_name or "").split())
    if len(name) < 2 or not plausible_employer(name):
        return

    def _dispatch() -> None:
        from backend.app.core.database import SessionLocal

        try:
            with SessionLocal() as db:
                if not ready(db):
                    return
                key = company_key(name).strip()
                if not force and key and fresh_reviews(db, [key]).get(key):
                    return
            _enqueue_ai_check(name, force=force)
        except Exception:
            logger.exception("Failed to queue AI check for %s", name)

    threading.Thread(target=_dispatch, name="company-ai-schedule", daemon=True).start()


def schedule_ai_checks(names: list[str], *, force: bool = False) -> int:
    """Queue AI checks for many companies without spawning one thread each. Returns how many were queued."""
    from backend.app.core.database import SessionLocal

    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in names:
        name = " ".join(str(raw or "").split())
        if len(name) < 2 or not plausible_employer(name):
            continue
        key = company_key(name)
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(name)
    if not cleaned:
        return 0

    with SessionLocal() as db:
        if not ready(db):
            return 0
        if not force:
            have = fresh_reviews(db, [company_key(n) for n in cleaned])
            cleaned = [n for n in cleaned if company_key(n) not in have]

    queued = 0
    for name in cleaned:
        if _enqueue_ai_check(name, force=force):
            queued += 1
    return queued


def schedule_unchecked_directory(db, *, limit: int = 500) -> int:
    """Queue AI checks for directory companies that still have no fresh review."""
    if not ready(db):
        return 0
    from backend.app.models import CompanyDirectoryProfile

    profiles = list(db.scalars(select(CompanyDirectoryProfile).order_by(CompanyDirectoryProfile.company_name)).all())
    keys = [p.company_key for p in profiles if p.company_key]
    have = fresh_reviews(db, keys)
    names = [
        (p.company_name or p.company_key)
        for p in profiles
        if p.company_key and p.company_key not in have and plausible_employer(p.company_name or p.company_key)
    ][: max(1, min(int(limit or 500), 5000))]
    return schedule_ai_checks(names)
