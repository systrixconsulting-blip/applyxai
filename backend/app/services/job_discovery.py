"""Authorized job discovery. Extends the jobs catalogue. Does not browse or apply."""

from __future__ import annotations

import json
import logging
import re
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import Job, JobDiscoveryRun, JobFieldChange, JobSource
from backend.app.services.outbound_fetch import SourceFailure, fetch_text, inspect_url
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret

logger = logging.getLogger("applyxai.discovery")

BLOCKED_HOST_SUFFIXES = ("linkedin.com", "naukri.com")
# Never treat search-engine results pages as a company career site.
SEARCH_ENGINE_HOST_SUFFIXES = (
    "google.com", "google.co.in", "bing.com", "duckduckgo.com", "yahoo.com",
    "yandex.com", "baidu.com", "search.yahoo.com",
)

# Job boards with no approved public feed or API. They are never collected
# automatically: the candidate's Internal Agent searches each site by hand and
# the candidate approves every application. (key, name, job-search link)
MANUAL_JOB_SOURCES = (
    ("naukri", "Naukri", "https://www.naukri.com/"),
    ("indeed-india", "Indeed India", "https://in.indeed.com/"),
    ("foundit", "Foundit", "https://www.foundit.in/"),
    ("shine", "Shine", "https://www.shine.com/"),
    ("timesjobs", "TimesJobs", "https://www.timesjobs.com/"),
    ("placementindia", "PlacementIndia", "https://www.placementindia.com/"),
    ("linkedin", "LinkedIn Jobs", "https://www.linkedin.com/jobs/"),
    ("careerjet-india", "Careerjet India", "https://www.careerjet.co.in/"),
    ("jooble-india", "Jooble India", "https://in.jooble.org/"),
    ("jora-india", "Jora India", "https://in.jora.com/"),
    ("jobrapido", "Jobrapido", "https://in.jobrapido.com/"),
    ("talent", "Talent.com", "https://in.talent.com/"),
    ("jobiba", "Jobiba", "https://jobiba.com/"),
    ("jobcenter", "JobCenter", "https://jobcenter.in/"),
    ("yuvajobs", "YuvaJobs", "https://www.yuvajobs.com/"),
    ("hirist", "Hirist", "https://www.hirist.tech/"),
    ("iimjobs", "iimjobs", "https://www.iimjobs.com/"),
    ("instahyre", "Instahyre", "https://www.instahyre.com/"),
    ("cutshort", "Cutshort", "https://cutshort.io/jobs"),
    ("wellfound", "Wellfound", "https://wellfound.com/jobs"),
    ("geeksforgeeks-jobs", "GeeksforGeeks Jobs", "https://www.geeksforgeeks.org/jobs/"),
    ("uplers", "Uplers", "https://www.uplers.com/"),
    ("freshersworld", "Freshersworld", "https://www.freshersworld.com/"),
    ("freshersnow", "FreshersNow", "https://www.freshersnow.com/"),
    ("freshersvoice", "FreshersVoice", "https://www.freshersvoice.com/"),
    ("internshala", "Internshala", "https://internshala.com/"),
    ("unstop", "Unstop", "https://unstop.com/jobs"),
    ("naukri-campus", "Naukri Campus", "https://www.naukri.com/campus/"),
    ("hirastra", "Hirastra", "https://hirastra.com/"),
    ("jobhunt-network", "JobHunt Network", "https://jobhuntnetwork.in/"),
    ("prepinsta", "PrepInsta", "https://prepinsta.com/"),
    ("jobskar", "Jobskar", "https://www.jobskar.com/"),
    ("aicte-internship", "AICTE Internship", "https://internship.aicte-india.org/"),
    # Hiring posts on Facebook pages and groups. Facebook has no public job API and hides posts behind a login,
    # so these are found through web search (Firecrawl), never by logging in to Facebook.
    ("facebook-jobs", "Facebook Jobs", "https://www.facebook.com/jobs/"),
)

UNSUPPORTED_KEYS = frozenset(key for key, _name, _url in MANUAL_JOB_SOURCES)
MANUAL_JOB_SOURCE_MAP = {key: (name, url) for key, name, url in MANUAL_JOB_SOURCES}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")


def build_search_url(key: str, *, query: str = "", location: str = "") -> str:
    """Build a pre-filled live job-search URL for one of the built-in boards."""
    info = MANUAL_JOB_SOURCE_MAP.get(key)
    base = info[1] if info else ""
    q = (query or "").strip()
    loc = (location or "").strip()
    if not q and not loc:
        return base
    slug = _slug(q)
    params = lambda pairs: urlencode([(k, v) for k, v in pairs if v])  # noqa: E731
    if key == "naukri":
        return f"https://www.naukri.com/jobs-in-india?{params([('k', q), ('l', loc)])}"
    if key == "indeed-india":
        return f"https://in.indeed.com/jobs?{params([('q', q), ('l', loc)])}"
    if key == "foundit":
        return f"https://www.foundit.in/srp/results?{params([('query', q), ('locations', loc)])}"
    if key == "shine":
        return f"https://www.shine.com/job-search/{slug or 'all'}-jobs?{params([('q', q), ('loc', loc)])}"
    if key == "timesjobs":
        return f"https://www.timesjobs.com/candidate/job-search.html?{params([('searchType', 'personalizedSearch'), ('from', 'submit'), ('txtKeywords', q), ('txtLocation', loc)])}"
    if key == "placementindia":
        return f"https://www.placementindia.com/job-search/search.php?{params([('q', q), ('location', loc)])}"
    if key == "linkedin":
        return f"https://www.linkedin.com/jobs/search/?{params([('keywords', q), ('location', loc)])}"
    if key == "careerjet-india":
        return f"https://www.careerjet.co.in/search/jobs?{params([('s', q), ('l', loc)])}"
    if key == "jooble-india":
        return f"https://in.jooble.org/SearchResult?{params([('ukw', q), ('rgns', loc)])}"
    if key == "jora-india":
        return f"https://in.jora.com/j?{params([('q', q), ('l', loc)])}"
    if key == "jobrapido":
        return f"https://in.jobrapido.com/?{params([('w', q), ('l', loc)])}"
    if key == "talent":
        return f"https://in.talent.com/jobs?{params([('k', q), ('l', loc)])}"
    if key in {"jobiba", "jobcenter", "yuvajobs", "freshersnow", "freshersvoice", "hirastra", "jobhunt-network", "prepinsta", "jobskar"}:
        return f"{base.rstrip('/')}/?{params([('s', q)])}"
    if key == "hirist":
        return f"https://www.hirist.tech/search/{slug}" if slug else base
    if key == "iimjobs":
        return f"https://www.iimjobs.com/search/{slug}" if slug else base
    if key == "instahyre":
        return f"https://www.instahyre.com/search-jobs/?{params([('q', q)])}"
    if key == "cutshort":
        return f"https://cutshort.io/jobs?{params([('q', q)])}"
    if key == "wellfound":
        return f"https://wellfound.com/jobs?{params([('q', q)])}"
    if key == "geeksforgeeks-jobs":
        return f"https://www.geeksforgeeks.org/jobs?{params([('search', q)])}"
    if key == "uplers":
        return f"https://www.uplers.com/talent/?{params([('q', q)])}"
    if key == "freshersworld":
        return f"https://www.freshersworld.com/jobs/jobsearch/{slug}-jobs" if slug else base
    if key == "internshala":
        return f"https://internshala.com/jobs/{slug}-jobs/" if slug else base
    if key == "unstop":
        return f"https://unstop.com/jobs?{params([('search', q)])}"
    if key == "naukri-campus":
        return f"https://www.naukri.com/campus/jobs?{params([('k', q)])}"
    if key == "facebook-jobs":
        return f"https://www.facebook.com/search/posts/?{params([('q', ' '.join(p for p in ('hiring', q, loc) if p))])}"
    return base
MERGE_JACCARD = 0.85
REVIEW_JACCARD = 0.55
RUN_TIMEOUT = timedelta(seconds=120)
EMPLOYMENT = {
    "full time": "full_time", "full-time": "full_time", "full_time": "full_time",
    "part time": "part_time", "part-time": "part_time", "part_time": "part_time",
    "contract": "contract", "internship": "internship", "intern": "internship",
}
WORK = {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite", "on-site": "onsite", "on site": "onsite"}
FILLABLE = (
    "company", "location", "description", "country", "city", "employer_website", "application_url",
    "responsibilities", "salary_currency", "salary_period", "education", "industry", "employment_type",
    "work_setting", "experience_level",
)
TRACKED = FILLABLE + ("title", "required_skills", "preferred_skills", "salary_min", "salary_max", "experience_min", "experience_max")


def reset_rate_limits(db: Session | None = None) -> None:
    if db is None:
        return
    db.execute(update(JobSource).values(last_fetch_at=None))
    db.flush()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _safe(text: str) -> str:
    cleaned = re.sub(r"(?i)(password|token|authorization|api_key|secret)=\S+", r"\1=redacted", text or "")
    lowered = cleaned.lower()
    if any(word in lowered for word in ("password", "authorization", "bearer ", "private key")):
        return "redacted"
    return cleaned[:200]


def host_blocked(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == suffix or host.endswith("." + suffix) for suffix in BLOCKED_HOST_SUFFIXES)


def is_search_engine_url(url: str) -> bool:
    """True for Google/Bing/etc. result pages — not a real employer career URL."""
    parsed = urlparse(str(url or "").strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if not host:
        return False
    if any(host == suffix or host.endswith("." + suffix) for suffix in SEARCH_ENGINE_HOST_SUFFIXES):
        return True
    path = (parsed.path or "").lower()
    return path.startswith("/search") or "/search?" in str(url or "").lower()


_CAREER_URL_MARKERS = (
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


def clean_http_url(url: str) -> str:
    text = str(url or "").strip()
    if not text.startswith(("http://", "https://")):
        return ""
    if is_search_engine_url(text):
        return ""
    return text[:1024]


def site_origin(url: str) -> str:
    """scheme://host for a URL (main website root)."""
    text = clean_http_url(url)
    if not text:
        return ""
    parsed = urlparse(text)
    if not parsed.scheme or not parsed.hostname:
        return ""
    host = parsed.hostname.lower()
    port = f":{parsed.port}" if parsed.port else ""
    return f"{parsed.scheme.lower()}://{host}{port}"


def looks_like_career_page(url: str) -> bool:
    """True when the URL path/host clearly indicates a careers/jobs page."""
    text = clean_http_url(url)
    if not text:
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
    return any(marker in blob for marker in _CAREER_URL_MARKERS)


def website_url(row: JobSource) -> str:
    """Main corporate website (homepage), never a search-engine URL."""
    settings = row.settings or {}
    for raw in (
        settings.get("corporate_website"),
        settings.get("website_url"),
        settings.get("main_website"),
    ):
        text = clean_http_url(str(raw or ""))
        if text and not looks_like_career_page(text):
            return text
        if text:
            # Careers subdomain still has a usable origin as the main site.
            origin = site_origin(text)
            if origin:
                return origin
    # Fall back: authorized_url / search_url if they are homepages; else their origin.
    for raw in (row.authorized_url, settings.get("search_url"), settings.get("career_page_url")):
        text = clean_http_url(str(raw or ""))
        if not text:
            continue
        if not looks_like_career_page(text):
            return text
        origin = site_origin(text)
        if origin:
            return origin
    return ""


def career_page_url(row: JobSource) -> str:
    """Dedicated careers/jobs page only — empty when unknown."""
    settings = row.settings or {}
    for raw in (
        settings.get("career_page_url"),
        settings.get("careers_url"),
        row.authorized_url,
        settings.get("search_url"),
    ):
        text = clean_http_url(str(raw or ""))
        if text and looks_like_career_page(text):
            return text
    return ""


def real_career_url(row: JobSource) -> str:
    """Best open URL for agents: dedicated career page, else main website."""
    return career_page_url(row) or website_url(row)


def apply_site_urls(row: JobSource, *, website: str = "", career_page: str = "") -> JobSource:
    """Persist main website and/or dedicated career page into settings + authorized_url."""
    settings = dict(row.settings or {})
    site = clean_http_url(website) if website else website_url(row)
    career = clean_http_url(career_page) if career_page else career_page_url(row)
    if career and not looks_like_career_page(career):
        # Caller passed a homepage as career — treat as website instead.
        if not site:
            site = career
        career = ""
    if site and looks_like_career_page(site):
        # Caller passed a careers URL as website — keep origin as website.
        if not career:
            career = site
        site = site_origin(site) or site
    if site:
        settings["corporate_website"] = site[:1024]
        settings["website_url"] = site[:1024]
    if career:
        settings["career_page_url"] = career[:1024]
    elif "career_page_url" in settings and career_page == "":
        # Explicit clear only when empty string passed as career_page and website was also managed —
        # keep existing when not provided via the empty-default path above.
        pass
    row.settings = settings
    # authorized_url stays the best agent-facing link (career preferred).
    best = career or site
    if best:
        row.authorized_url = best[:1024]
    return row


def sync_site_url_fields(row: JobSource) -> bool:
    """Normalize settings so website_url and career_page_url are both populated when possible."""
    settings = dict(row.settings or {})
    before = (settings.get("website_url"), settings.get("corporate_website"), settings.get("career_page_url"), row.authorized_url)
    site = website_url(row)
    career = career_page_url(row)
    # Infer from authorized_url / search_url when one side is missing.
    for raw in (row.authorized_url, settings.get("search_url"), settings.get("career_page_url"), settings.get("corporate_website")):
        text = clean_http_url(str(raw or ""))
        if not text:
            continue
        if looks_like_career_page(text):
            career = career or text
            site = site or site_origin(text)
        else:
            site = site or text
    if site:
        settings["corporate_website"] = site[:1024]
        settings["website_url"] = site[:1024]
    if career:
        settings["career_page_url"] = career[:1024]
    best = career or site
    if best:
        row.authorized_url = best[:1024]
    row.settings = settings
    after = (settings.get("website_url"), settings.get("corporate_website"), settings.get("career_page_url"), row.authorized_url)
    return before != after


def normalize_url(url: str, *, allow_board_hosts: bool = False) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    if is_search_engine_url(url):
        return ""
    if not allow_board_hosts and host_blocked(url):
        return ""
    query = urlencode([(k, v) for k, v in parse_qsl(parsed.query) if not k.lower().startswith("utm_")])
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.hostname.lower(), path, "", query, ""))


def _words(value: str) -> set[str]:
    return {part for part in re.findall(r"[a-z0-9]+", (value or "").lower()) if len(part) > 2}


def company_key(name: str) -> str:
    words = [w for w in _words(name) if w not in {"inc", "ltd", "llc", "pvt", "limited", "private"}]
    return " ".join(words)


def title_key(title: str) -> str:
    return " ".join(sorted(_words(title)))


def jaccard(left: str, right: str) -> float:
    a, b = _words(left), _words(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _salary(value) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if number < 0 or number > 10_000_000:
        return None
    return number


def _when(value) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _skills(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",")]
    return [str(item).strip() for item in value if str(item).strip()][:40]


def _location(raw: str) -> tuple[str, str, str]:
    text = (raw or "").strip()
    if "," not in text:
        return text, "", ""
    city, country = [part.strip() for part in text.split(",", 1)]
    return text, city[:120], country[:80]


def normalize_listing(raw: dict, *, allow_board_hosts: bool = False) -> dict:
    """Map a source record. Missing values stay empty. Invalid numbers stay unknown."""
    title = str(raw.get("title") or "").strip()[:500]
    external_id = str(raw.get("external_id") or "").strip()[:64]
    if not title or not external_id:
        raise SourceFailure("invalid_response", "title and external id are required")
    location, city, country = _location(str(raw.get("location") or ""))
    if raw.get("city"):
        city = str(raw["city"]).strip()[:120]
    if raw.get("country"):
        country = str(raw["country"]).strip()[:80]
    employment = EMPLOYMENT.get(str(raw.get("employment_type") or "").strip().lower(), "")
    work = WORK.get(str(raw.get("work_setting") or "").strip().lower(), "")
    job_url = normalize_url(str(raw.get("job_url") or raw.get("url") or ""), allow_board_hosts=allow_board_hosts)
    application_url = normalize_url(str(raw.get("application_url") or ""), allow_board_hosts=allow_board_hosts) or job_url
    record = {
        "external_id": external_id,
        "title": title,
        "company": str(raw.get("company") or "").strip()[:255],
        "location": location[:255],
        "city": city,
        "country": country,
        "job_url": job_url[:1024],
        "application_url": application_url[:1024],
        "employer_website": normalize_url(str(raw.get("employer_website") or ""))[:1024],
        "description": str(raw.get("description") or "")[:20000],
        "responsibilities": str(raw.get("responsibilities") or "")[:20000],
        "required_skills": _skills(raw.get("required_skills")),
        "preferred_skills": _skills(raw.get("preferred_skills")),
        "experience_min": _salary(raw.get("experience_min")),
        "experience_max": _salary(raw.get("experience_max")),
        "salary_min": _salary(raw.get("salary_min")),
        "salary_max": _salary(raw.get("salary_max")),
        "salary_currency": str(raw.get("salary_currency") or "").strip()[:8],
        "salary_period": str(raw.get("salary_period") or "").strip()[:16],
        "employment_type": employment,
        "work_setting": work,
        "education": str(raw.get("education") or "").strip()[:255],
        "industry": str(raw.get("industry") or "").strip()[:120],
        "posted_at": _when(raw.get("posted_at")),
        "expires_at": _when(raw.get("expires_at")),
        "available": raw.get("available", True),
    }
    filled = sum(1 for key in ("title", "company", "location", "description", "job_url", "employment_type") if record[key])
    record["completeness"] = int(filled / 6 * 100)
    return record


MAX_XML_ELEMENTS = 2000
MAX_XML_DEPTH = 20


def parse_feed(payload: str) -> list[dict]:
    if len(payload or "") > 1_000_000:
        raise SourceFailure("invalid_response", "feed is too large")
    lowered = (payload or "").lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        raise SourceFailure("invalid_response", "xml entities are not allowed")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise SourceFailure("invalid_response", "feed xml is invalid") from exc
    count = 0

    def _walk(node, depth: int) -> None:
        nonlocal count
        if depth > MAX_XML_DEPTH:
            raise SourceFailure("invalid_response", "xml document is too deep")
        count += 1
        if count > MAX_XML_ELEMENTS:
            raise SourceFailure("invalid_response", "xml document is too large")
        for child in list(node):
            _walk(child, depth + 1)

    _walk(root, 1)
    rows = []
    for item in root.iter():
        tag = item.tag.rsplit("}", 1)[-1]
        if tag not in {"item", "entry"}:
            continue
        fields = {child.tag.rsplit("}", 1)[-1]: (child.text or "").strip() for child in list(item)}
        link = fields.get("link") or ""
        for child in list(item):
            if child.tag.rsplit("}", 1)[-1] == "link" and child.get("href"):
                link = child.get("href") or link
        rows.append({
            "external_id": fields.get("guid") or fields.get("id") or link,
            "title": fields.get("title") or "",
            "description": fields.get("description") or fields.get("summary") or "",
            "job_url": link,
            "company": fields.get("company") or fields.get("author") or "",
            "location": fields.get("location") or "",
            "posted_at": fields.get("pubDate") or fields.get("updated") or None,
        })
    return rows


def fetch_feed(url: str, timeout: float = 10.0, *, resolver=None, opener=None) -> str:
    del timeout
    if host_blocked(url):
        raise SourceFailure("unsupported", "this host is not an authorized discovery source")
    inspect_url(url)
    return fetch_text(url, resolver=resolver, opener=opener)


def fetch_robots_body(url: str, *, resolver=None, opener=None) -> str:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.hostname}/robots.txt"
    return fetch_text(robots_url, resolver=resolver, opener=opener)


def robots_decision_for(body: str | None, url: str) -> str:
    """Return allow, disallow, or unavailable. A missing policy fails closed."""
    if body is None:
        return "unavailable"
    parser = RobotFileParser()
    parser.parse(body.splitlines())
    allowed = parser.can_fetch("ApplyXAI-Discovery/1.0", url) and parser.can_fetch("*", url)
    return "allow" if allowed else "disallow"


def ensure_builtin_sources(db: Session) -> None:
    review_due = datetime(2030, 1, 1, tzinfo=timezone.utc)
    for key, name, search_url in MANUAL_JOB_SOURCES:
        row = db.scalar(select(JobSource).where(JobSource.key == key))
        if row is None:
            row = JobSource(
                key=key,
                name=name,
                access_method="browser_search",
                permission_status="operator_recorded",
                authorization_status="approved",
                review_due_at=review_due,
                enabled=True,
                authorized_url=search_url,
                capabilities={"discover": True, "browser_search": True, "search_url": search_url},
                settings={"search_url": search_url},
            )
            db.add(row)
        else:
            row.name = name
            row.authorized_url = search_url
            if row.access_method in {"not_authorized", "manual_search", ""} or row.authorization_status == "unsupported":
                row.access_method = "browser_search"
                row.permission_status = "operator_recorded"
                row.authorization_status = "approved"
                row.review_due_at = review_due
                row.enabled = True
            row.capabilities = {"discover": True, "browser_search": True, "search_url": search_url}
            settings_row = dict(row.settings or {})
            settings_row["search_url"] = search_url
            row.settings = settings_row
    db.flush()


def source_kind(row: JobSource) -> str:
    """Classify a source for admin/agent UI: job portal, company career site, or public feed."""
    key = str(row.key or "").strip().lower()
    method = str(row.access_method or "").strip().lower()
    if method == "public_feed":
        return "public_feed"
    if key.startswith("co-") or " careers" in str(row.name or "").lower():
        return "company_career"
    return "job_portal"


def source_kind_label(kind: str) -> str:
    if kind == "company_career":
        return "Company career site"
    if kind == "public_feed":
        return "Public feed"
    return "Job portal"


def public_source(row: JobSource) -> dict:
    from backend.app.services import company_classification, job_source_instructions

    settings = {k: v for k, v in (row.settings or {}).items() if k != "secret"}
    kind = source_kind(row)
    site = website_url(row) if kind == "company_career" else ""
    career = career_page_url(row) if kind == "company_career" else ""
    open_url = real_career_url(row) if kind == "company_career" else (
        "" if is_search_engine_url(row.authorized_url or "") else (row.authorized_url or "")
    )
    tip = job_source_instructions.public_instructions(row)
    standard = ""
    standard_label = ""
    industry_slug = ""
    industry_label = ""
    if kind == "company_career":
        standard = str(settings.get("company_standard") or "").strip().lower()
        if standard not in company_classification.COMPANY_STANDARDS:
            # Lazy classify so UI stays useful before backfill finishes.
            classified = company_classification.classify_job_source_row(row)
            standard = classified["company_standard"]
            standard_label = classified["company_standard_label"]
            industry_slug = classified["industry"]
            industry_label = classified["industry_label"]
        else:
            standard_label = str(
                settings.get("company_standard_label")
                or company_classification.company_standard_label(standard)
            )
            industry_slug = str(settings.get("industry_slug") or "").strip().lower()
            if industry_slug not in company_classification.INDUSTRIES:
                industry_slug = company_classification.normalize_industry(
                    str(settings.get("industry") or settings.get("industry_label") or "")
                )
            industry_label = str(
                settings.get("industry_label")
                or company_classification.industry_label(industry_slug)
            )
    return {
        "key": row.key,
        "name": row.name,
        "access_method": row.access_method,
        "source_kind": kind,
        "source_kind_label": source_kind_label(kind),
        "company_standard": standard,
        "company_standard_label": standard_label,
        "industry": industry_slug,
        "industry_label": industry_label,
        "permission_status": row.permission_status,
        "authorization_status": row.authorization_status,
        "permission_basis": row.permission_basis,
        "terms_reference": row.terms_reference,
        # Prefer dedicated career page, else main website — never a Google/Bing search link.
        "authorized_url": open_url,
        "website_url": site,
        "career_page_url": career,
        "approved_by_user_id": row.approved_by_user_id,
        "approved_at": row.approved_at,
        "review_due_at": row.review_due_at,
        "suspension_reason": row.suspension_reason,
        "robots_decision": row.robots_decision,
        "robots_checked_at": row.robots_checked_at,
        "enabled": row.enabled,
        "capabilities": row.capabilities or {},
        "settings": settings,
        "apply_instructions": tip,
        "registration_required": tip.get("registration_required", False),
        "registration_category": tip.get("registration_category", "not_required"),
        **public_credential(row),
        "rate_limit_per_minute": row.rate_limit_per_minute,
        "last_success_at": row.last_success_at,
        "last_failure_at": row.last_failure_at,
        "last_error": row.last_error,
        "discovered_count": row.discovered_count,
        "duplicate_count": row.duplicate_count,
        "failure_count": row.failure_count,
        "rate_limit_count": row.rate_limit_count,
    }


def set_site_urls(db: Session, key: str, *, website_url: str = "", career_page_url: str = "") -> JobSource:
    """Admin: set main website and dedicated career page separately."""
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    website_in = str(website_url or "")
    career_in = str(career_page_url or "")
    site = clean_http_url(website_in)
    career = clean_http_url(career_in)
    if website_in.strip() and not site:
        raise AppError("VALIDATION_ERROR", "Main website must be an http(s) URL (not a search page).", 422)
    if career_in.strip() and not career:
        raise AppError("VALIDATION_ERROR", "Career page must be an http(s) URL (not a search page).", 422)
    if website_in.strip() == "" and career_in.strip() == "":
        raise AppError("VALIDATION_ERROR", "Provide a main website and/or career page URL.", 422)
    settings = dict(row.settings or {})
    if website_in.strip() != "":
        settings["corporate_website"] = site[:1024]
        settings["website_url"] = site[:1024]
    if career_in.strip() != "":
        settings["career_page_url"] = career[:1024]
    row.settings = settings
    # Prefer career page, else website — read from settings we just wrote (avoid kwarg name clash).
    best = (
        clean_http_url(str(settings.get("career_page_url") or ""))
        or clean_http_url(str(settings.get("website_url") or settings.get("corporate_website") or ""))
        or site
        or career
    )
    if best:
        row.authorized_url = best[:1024]
    db.flush()
    return row


def register_feed(db: Session, *, key: str, name: str, feed_url: str, access_method: str = "public_feed") -> JobSource:
    ensure_builtin_sources(db)
    cleaned = key.strip().lower()
    method = "browser_search" if access_method == "browser_search" else "public_feed"
    if method == "public_feed" and (cleaned in UNSUPPORTED_KEYS or host_blocked(feed_url)):
        raise AppError("SOURCE_UNSUPPORTED", "This source is not authorized for automated RSS collection.", 409)
    normalized = normalize_url(feed_url, allow_board_hosts=(method == "browser_search"))
    if not normalized:
        raise AppError("INVALID_FEED", "URL must be an http(s) address.", 422)
    try:
        inspect_url(feed_url)
    except SourceFailure as exc:
        raise AppError("INVALID_FEED", "URL is not an allowed public address.", 422) from exc
    row = db.scalar(select(JobSource).where(JobSource.key == cleaned))
    if row is None:
        row = JobSource(key=cleaned, name=name.strip()[:120] or cleaned)
        db.add(row)
    else:
        row.name = name.strip()[:120] or row.name or cleaned
    if method == "browser_search":
        row.access_method = "browser_search"
        row.permission_status = "operator_recorded"
        row.authorization_status = "approved"
        row.review_due_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
        row.authorized_url = normalized
        row.enabled = True
        row.capabilities = {"discover": True, "browser_search": True, "search_url": normalized}
        row.settings = {"search_url": normalized}
        db.flush()
        return row
    if row.permission_status == "unsupported":
        raise AppError("SOURCE_UNSUPPORTED", "This source is not authorized for automated collection.", 409)
    row.access_method = "public_feed"
    row.permission_status = "pending_review"
    row.authorization_status = "pending"
    row.permission_basis = ""
    row.terms_reference = ""
    row.authorized_url = normalized
    row.approved_by_user_id = None
    row.approved_at = None
    row.enabled = False
    row.robots_decision = "unchecked"
    row.capabilities = {"discover": True, "details": False, "refresh": True}
    row.settings = {"feed_url": normalized}
    db.flush()
    return row


def approve_source(
    db: Session, key: str, admin_id: uuid.UUID, *, permission_basis: str, terms_reference: str, review_due_at: datetime,
) -> JobSource:
    """Record an operator approval. This is not verification by the source provider."""
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    if row.authorization_status == "unsupported" or row.permission_status == "unsupported":
        raise AppError("SOURCE_UNSUPPORTED", "This source is not authorized for automated collection.", 409)
    if review_due_at <= _now():
        raise AppError("APPROVAL_EXPIRED", "The review date must be in the future.", 422)
    row.authorization_status = "approved"
    row.permission_status = "operator_recorded"
    row.permission_basis = permission_basis.strip()[:500]
    row.terms_reference = terms_reference.strip()[:500]
    row.approved_by_user_id = admin_id
    row.approved_at = _now()
    row.review_due_at = review_due_at
    row.suspension_reason = ""
    row.enabled = False
    return row


def suspend_source(db: Session, key: str, reason: str) -> JobSource:
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    row.authorization_status = "suspended"
    row.enabled = False
    row.suspension_reason = (reason or "suspended").strip()[:255]
    return row


def apply_robots(db: Session, row: JobSource, *, fetcher=None) -> str:
    url = (row.settings or {}).get("feed_url") or row.authorized_url
    if not url:
        row.robots_decision = "unavailable"
        return row.robots_decision
    try:
        body = fetcher(url) if fetcher is not None else fetch_robots_body(url)
    except SourceFailure:
        row.robots_decision = "unavailable"
        row.robots_checked_at = _now()
        return row.robots_decision
    row.robots_decision = robots_decision_for(body, url)
    row.robots_checked_at = _now()
    return row.robots_decision


def set_enabled(db: Session, key: str, enabled: bool, *, robots_fetcher=None) -> JobSource:
    ensure_builtin_sources(db)
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    if not enabled:
        row.enabled = False
        return row
    if row.access_method == "browser_search":
        row.authorization_status = "approved"
        row.permission_status = "operator_recorded"
        row.suspension_reason = ""
        row.enabled = True
        return row
    if row.authorization_status != "approved":
        raise AppError("SOURCE_NOT_APPROVED", "A feed cannot be enabled without an approved source record.", 409)
    if row.review_due_at is None or row.review_due_at <= _now():
        raise AppError("APPROVAL_EXPIRED", "Source approval has expired.", 409)
    if row.access_method == "public_feed" and not (row.settings or {}).get("feed_url"):
        raise AppError("INVALID_FEED", "A feed URL is required.", 422)
    decision = apply_robots(db, row, fetcher=robots_fetcher)
    if decision != "allow":
        raise AppError("POLICY_BLOCKED", "Robots policy does not allow this feed, or the policy could not be checked.", 409)
    row.enabled = True
    return row


def public_credential(row: JobSource) -> dict:
    """Safe credential status for admin UI — never returns secrets or ciphertext."""
    payload = credential_payload(row)
    return {
        "key": row.key,
        "credential_configured": bool(row.secret_ciphertext),
        "credential_username": str(payload.get("username") or "").strip(),
        "has_password": bool(str(payload.get("password") or "").strip()),
        "has_secret": bool(str(payload.get("secret") or "").strip()),
    }


def credential_payload(row: JobSource) -> dict:
    raw = decrypt_secret(row.secret_ciphertext or "") if row.secret_ciphertext else ""
    if not raw:
        return {}
    if raw.lstrip().startswith("{"):
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return {
                    "username": str(data.get("username") or "").strip(),
                    "password": str(data.get("password") or "").strip(),
                    "secret": str(data.get("secret") or "").strip(),
                }
        except json.JSONDecodeError:
            pass
    return {"username": "", "password": "", "secret": raw}


def store_secret(
    db: Session,
    key: str,
    secret: str = "",
    *,
    username: str = "",
    password: str = "",
) -> JobSource:
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    user = str(username or "").strip()
    pwd = str(password or "").strip()
    token = str(secret or "").strip()
    if token and len(token) < 8:
        raise AppError("INVALID_SECRET", "API token is too short (min 8 characters).", 422)
    if pwd and len(pwd) < 4:
        raise AppError("INVALID_SECRET", "Password is too short.", 422)
    if pwd and not user:
        raise AppError("INVALID_SECRET", "Username / email is required with a password.", 422)
    if not pwd and not token:
        raise AppError("INVALID_SECRET", "Enter a password or an API token (at least 8 characters).", 422)
    existing = credential_payload(row)
    payload = {
        "username": user or existing.get("username") or "",
        "password": pwd or existing.get("password") or "",
        "secret": token or existing.get("secret") or "",
    }
    if not payload["password"] and not payload["secret"]:
        raise AppError("INVALID_SECRET", "Enter a password or an API token.", 422)
    # Optional feed/API secret only — public browser boards need no admin login.
    # Candidate site authentication is handled by the Internal Agent, not job sources.
    row.secret_ciphertext = encrypt_secret(json.dumps(payload))
    return row


def revoke_secret(db: Session, key: str) -> JobSource:
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    row.secret_ciphertext = ""
    return row


def _within_rate(db: Session, source: JobSource, now: datetime) -> bool:
    limit = max(int(source.rate_limit_per_minute or 1), 1)
    gap = timedelta(seconds=60 / limit)
    cutoff = now - gap
    result = db.execute(
        update(JobSource)
        .where(JobSource.id == source.id)
        .where(or_(JobSource.last_fetch_at.is_(None), JobSource.last_fetch_at <= cutoff))
        .values(last_fetch_at=now)
    )
    db.flush()
    return int(result.rowcount or 0) == 1


def _claim_lease(db: Session, source: JobSource, owner: str, now: datetime) -> bool:
    result = db.execute(
        update(JobSource)
        .where(JobSource.id == source.id)
        .where(or_(
            JobSource.run_lease_owner == "",
            JobSource.run_lease_expires_at.is_(None),
            JobSource.run_lease_expires_at <= now,
        ))
        .values(run_lease_owner=owner, run_lease_expires_at=now + RUN_TIMEOUT)
    )
    db.flush()
    return int(result.rowcount or 0) == 1


def _release_lease(db: Session, source: JobSource, owner: str) -> None:
    db.execute(
        update(JobSource)
        .where(JobSource.id == source.id, JobSource.run_lease_owner == owner)
        .values(run_lease_owner="", run_lease_expires_at=None)
    )
    db.flush()


def _apply_status(job: Job, record: dict, now: datetime) -> str | None:
    if record["available"] is False:
        job.listing_status = "unavailable"
        return "unavailable"
    if record["expires_at"] is not None and record["expires_at"] <= now:
        job.listing_status = "expired"
        return "expired"
    return None


def _snippet(value) -> str:
    return str(value if value is not None else "")[:500]


def _record_change(db: Session, job: Job, source: JobSource, field: str, action: str, previous, incoming) -> None:
    db.add(JobFieldChange(
        job_id=job.id, source_key=source.key, field_name=field, action=action,
        previous_value=_snippet(previous), incoming_value=_snippet(incoming),
    ))


def _assign_fields(db: Session, job: Job, source: JobSource, record: dict, *, replace: bool) -> None:
    for name in TRACKED:
        incoming = record.get(name)
        if incoming in (None, "", []):
            continue
        current = getattr(job, name)
        if current in (None, "", []):
            setattr(job, name, incoming)
            if job.id is not None:
                _record_change(db, job, source, name, "filled_blank", current, incoming)
            continue
        if current == incoming:
            continue
        if replace and job.platform == source.key and record["completeness"] >= (job.completeness or 0):
            _record_change(db, job, source, name, "updated", current, incoming)
            setattr(job, name, incoming)
        else:
            if job.id is not None:
                _record_change(db, job, source, name, "kept", current, incoming)
    job.company_key = company_key(job.company)
    job.title_key = title_key(job.title)
    job.completeness = max(job.completeness or 0, record["completeness"])


def _same_listing(db: Session, platform: str, external_id: str) -> Job | None:
    return db.scalar(select(Job).where(Job.platform == platform, Job.external_id == external_id))


def _by_url(db: Session, url: str) -> Job | None:
    if not url:
        return None
    return db.scalar(select(Job).where(Job.job_url == url, Job.canonical_job_id.is_(None)))


def _similar(db: Session, record: dict) -> tuple[Job | None, float]:
    company = company_key(record["company"])
    title = title_key(record["title"])
    if not company or not title:
        return None, 0.0
    stmt = select(Job).where(
        Job.canonical_job_id.is_(None),
        Job.company_key == company,
        Job.title_key == title,
    )
    if record["city"]:
        stmt = stmt.where(or_(Job.city == "", Job.city == record["city"]))
    rows = db.scalars(stmt).all()
    best, score = None, 0.0
    for row in rows:
        similarity = jaccard(record["description"], row.description or record["title"])
        if similarity >= score:
            best, score = row, similarity
    return best, score


def _remember_company(db: Session, source: JobSource, company: str) -> None:
    """Save every employer a search turns up so it is listed under admin Companies."""
    name = str(company or "").strip()
    try:
        from backend.app.services import company_directory_service, company_names

        if not company_names.is_employer(name, company_names.board_names(db)):
            return
        company_directory_service.get_or_create_profile(db, name)
    except Exception:
        pass


def ingest_listing(db: Session, source: JobSource, raw: dict, now: datetime | None = None, *, allow_board_hosts: bool = False) -> str:
    now = now or _now()
    record = normalize_listing(raw, allow_board_hosts=allow_board_hosts)
    _remember_company(db, source, record["company"])
    existing = _same_listing(db, source.key, record["external_id"])
    if existing is not None:
        replace = record["completeness"] >= (existing.completeness or 0)
        _assign_fields(db, existing, source, record, replace=replace)
        existing.platform = source.key
        existing.last_refreshed_at = now
        outcome = _apply_status(existing, record, now)
        if outcome is None and existing.listing_status == "active":
            existing.listing_status = "updated"
        if existing.canonical_job_id is not None:
            canonical = db.get(Job, existing.canonical_job_id)
            if canonical is not None:
                _assign_fields(db, canonical, source, record, replace=False)
        try:
            from backend.app.services.portal_service import capture_portal
            capture_portal(db, application_url=record["application_url"], employer_website=record["employer_website"], company_name=record["company"], discovered_via=f"ingest:{source.key}")
        except Exception:
            pass
        return outcome or "updated"
    url_match = _by_url(db, record["job_url"])
    similar, score = (None, 0.0) if url_match is not None else _similar(db, record)
    canonical = url_match or (similar if score >= MERGE_JACCARD else None)
    uncertain = canonical is None and similar is not None and score >= REVIEW_JACCARD
    job = Job(
        platform=source.key,
        external_id=record["external_id"],
        title=record["title"],
        company=record["company"],
        location=record["location"],
        city=record["city"],
        country=record["country"],
        job_url=record["job_url"],
        application_url=record["application_url"],
        employer_website=record["employer_website"],
        description=record["description"],
        responsibilities=record["responsibilities"],
        required_skills=record["required_skills"],
        preferred_skills=record["preferred_skills"],
        experience_min=record["experience_min"],
        experience_max=record["experience_max"],
        salary_min=record["salary_min"],
        salary_max=record["salary_max"],
        salary_currency=record["salary_currency"],
        salary_period=record["salary_period"],
        employment_type=record["employment_type"],
        work_setting=record["work_setting"],
        education=record["education"],
        industry=record["industry"],
        posted_at=record["posted_at"],
        expires_at=record["expires_at"],
        completeness=record["completeness"],
        discovered_at=now,
        last_refreshed_at=now,
        listing_status="discovered",
        verification_status="needs_review" if uncertain else "unverified",
        company_key=company_key(record["company"]),
        title_key=title_key(record["title"]),
    )
    outcome = _apply_status(job, record, now)
    if canonical is not None:
        job.listing_status = "duplicate"
        job.canonical_job_id = canonical.id
        outcome = "duplicate"
    elif outcome is None:
        job.listing_status = "active"
        outcome = "discovered"
    db.add(job)
    db.flush()
    # Auto-capture employer portal (pending-only, never approved here)
    try:
        from backend.app.services.portal_service import capture_portal
        capture_portal(db, application_url=record["application_url"], employer_website=record["employer_website"], company_name=record["company"], discovered_via=f"ingest:{source.key}")
    except Exception:
        pass
    if canonical is not None:
        _assign_fields(db, canonical, source, record, replace=False)
        canonical.last_refreshed_at = now
    return outcome


def recover_runs(db: Session, now: datetime | None = None) -> int:
    now = now or _now()
    db.flush()
    rows = db.scalars(select(JobDiscoveryRun).where(JobDiscoveryRun.status == "running")).all()
    recovered = 0
    for row in rows:
        if row.started_at is not None and row.started_at + RUN_TIMEOUT <= now:
            row.status = "failed"
            row.failure_category = "timeout"
            row.finished_at = now
            row.error_message = "discovery run timed out"
            source = db.get(JobSource, row.source_id)
            if source is not None and source.run_lease_owner:
                source.run_lease_owner = ""
                source.run_lease_expires_at = None
            recovered += 1
    return recovered


def _feed_url_for(source: JobSource, now: datetime, db: Session) -> str:
    """Validate source + claim rate window. Caller must commit before network I/O."""
    if not source.enabled:
        raise SourceFailure("source_disabled", "source is disabled")
    if source.authorization_status != "approved" or source.robots_decision != "allow":
        raise SourceFailure("unsupported", "source is not approved for collection")
    if not _within_rate(db, source, now):
        source.rate_limit_count += 1
        raise SourceFailure("rate_limit", "source rate limit")
    if source.access_method != "public_feed":
        raise SourceFailure("unsupported", "no adapter for this access method")
    url = (source.settings or {}).get("feed_url") or ""
    if host_blocked(url):
        raise SourceFailure("unsupported", "this host is not an authorized discovery source")
    inspect_url(url)
    return url


def _listings_for(db: Session, source: JobSource, fetcher, now: datetime) -> list[dict]:
    url = _feed_url_for(source, now, db)
    # Commit rate-limit / lease writes before the HTTP fetch so SQLite is not locked for seconds.
    db.commit()
    payload = fetcher(url) if fetcher is not None else fetch_feed(url)
    return parse_feed(payload)


def run_source(db: Session, source: JobSource, *, idempotency_key: str, fetcher=None, now: datetime | None = None) -> JobDiscoveryRun:
    now = now or _now()
    source_id = source.id
    db.flush()
    recover_runs(db, now)
    existing = db.scalar(select(JobDiscoveryRun).where(JobDiscoveryRun.idempotency_key == idempotency_key))
    if existing is not None:
        return existing
    if not _claim_lease(db, source, idempotency_key, now):
        raise AppError("DISCOVERY_BUSY", "Discovery is already running.", 409)
    run = JobDiscoveryRun(source_id=source_id, status="running", idempotency_key=idempotency_key, started_at=now)
    db.add(run)
    db.flush()
    run_id = run.id
    # Persist the lease, then release the write lock before any network I/O.
    db.commit()
    source = db.get(JobSource, source_id)
    run = db.get(JobDiscoveryRun, run_id)
    assert source is not None and run is not None
    try:
        listings = _listings_for(db, source, fetcher, now)
    except SourceFailure as exc:
        run.status = "failed"
        run.failure_category = exc.category
        run.error_message = _safe(str(exc))
        run.finished_at = now
        source.failure_count += 1
        source.last_failure_at = now
        source.last_error = run.error_message
        logger.info("job_discovery source=%s run=%s status=failed category=%s", source.key, run.id, exc.category)
        _release_lease(db, source, idempotency_key)
        db.flush()
        return run
    except Exception:
        # Keep the lease from sticking if the fetch crashed mid-flight.
        try:
            source = db.get(JobSource, source_id) or source
            run = db.get(JobDiscoveryRun, run_id) or run
            if run.status == "running":
                run.status = "failed"
                run.failure_category = "error"
                run.error_message = "discovery interrupted"
                run.finished_at = _now()
            _release_lease(db, source, idempotency_key)
            db.commit()
        except Exception:
            db.rollback()
        raise
    for raw in listings:
        try:
            outcome = ingest_listing(db, source, raw, now)
        except SourceFailure:
            run.jobs_rejected += 1
            continue
        if outcome == "discovered":
            run.jobs_discovered += 1
        elif outcome == "updated":
            run.jobs_updated += 1
        elif outcome == "duplicate":
            run.duplicates += 1
        elif outcome == "expired":
            run.expired += 1
        elif outcome == "unavailable":
            run.jobs_updated += 1
        else:
            run.jobs_rejected += 1
    run.status = "completed"
    run.finished_at = now
    source.last_success_at = now
    source.last_error = ""
    source.discovered_count += run.jobs_discovered
    source.duplicate_count += run.duplicates
    logger.info(
        "job_discovery source=%s run=%s status=completed discovered=%s updated=%s duplicates=%s",
        source.key, run.id, run.jobs_discovered, run.jobs_updated, run.duplicates,
    )
    _release_lease(db, source, idempotency_key)
    db.flush()
    return run


def discover(db: Session, key: str, *, idempotency_key: str, fetcher=None) -> JobDiscoveryRun:
    ensure_builtin_sources(db)
    source = db.scalar(select(JobSource).where(JobSource.key == key))
    if source is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    return run_source(db, source, idempotency_key=idempotency_key, fetcher=fetcher)


def scheduled_discover(db: Session, fetcher=None) -> int:
    if not settings.JOB_DISCOVERY_ENABLED:
        return 0
    ensure_builtin_sources(db)
    recover_runs(db)
    hour = _now().strftime("%Y%m%d%H")
    started = 0
    for source in db.scalars(select(JobSource).where(JobSource.enabled.is_(True))).all():
        try:
            run_source(db, source, idempotency_key=f"schedule:{source.key}:{hour}", fetcher=fetcher)
            started += 1
        except AppError:
            break
    return started


def list_sources(db: Session) -> list[dict]:
    from backend.app.services import job_source_instructions

    ensure_builtin_sources(db)
    rows = list(db.scalars(select(JobSource).order_by(JobSource.key)).all())
    # Seed board defaults once (public careers pages + built-ins) so admins can edit them.
    job_source_instructions.seed_missing(db, rows)
    return [public_source(row) for row in rows]


def set_apply_instructions(
    db: Session,
    key: str,
    *,
    summary: str,
    steps: list[str] | str | None = None,
    login_required_to_search: bool = False,
    login_required_to_apply: bool = True,
    apply_modes: list[str] | None = None,
    notes: str = "",
) -> JobSource:
    from backend.app.services import job_source_instructions

    ensure_builtin_sources(db)
    return job_source_instructions.set_instructions(
        db, key,
        summary=summary,
        steps=steps,
        login_required_to_search=login_required_to_search,
        login_required_to_apply=login_required_to_apply,
        apply_modes=apply_modes,
        notes=notes,
    )


def list_runs(db: Session, key: str) -> list[dict]:
    source = db.scalar(select(JobSource).where(JobSource.key == key))
    if source is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    rows = db.scalars(
        select(JobDiscoveryRun).where(JobDiscoveryRun.source_id == source.id).order_by(JobDiscoveryRun.created_at.desc()).limit(50)
    ).all()
    return [_public_run(row) for row in rows]


def get_run(db: Session, run_id: uuid.UUID) -> dict:
    row = db.get(JobDiscoveryRun, run_id)
    if row is None:
        raise AppError("NOT_FOUND", "Discovery run not found", 404)
    return _public_run(row)


def _public_run(row: JobDiscoveryRun) -> dict:
    return {
        "id": row.id,
        "source_id": row.source_id,
        "status": row.status,
        "jobs_discovered": row.jobs_discovered,
        "jobs_updated": row.jobs_updated,
        "jobs_rejected": row.jobs_rejected,
        "duplicates": row.duplicates,
        "expired": row.expired,
        "failure_category": row.failure_category,
        "started_at": row.started_at,
        "finished_at": row.finished_at,
    }


def health(db: Session) -> dict:
    ensure_builtin_sources(db)
    sources = db.scalars(select(JobSource)).all()
    enabled = [row for row in sources if row.enabled]
    return {
        "discovery_enabled": settings.JOB_DISCOVERY_ENABLED,
        "brief_board_scrape_gated": True,
        "brief_search_interval_hours": settings.BRIEF_SEARCH_INTERVAL_HOURS,
        "sources_total": len(sources),
        "sources_enabled": len(enabled),
        "sources_approved": sum(1 for row in sources if row.authorization_status == "approved"),
        "last_success_at": max((row.last_success_at for row in sources if row.last_success_at), default=None),
        "failure_count": sum(row.failure_count for row in sources),
        "rate_limit_count": sum(row.rate_limit_count for row in sources),
        "running": int(db.scalar(select(func.count()).select_from(JobDiscoveryRun).where(JobDiscoveryRun.status == "running")) or 0),
    }
