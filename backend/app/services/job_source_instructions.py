"""Per job-source apply instructions for admins and Internal Agents.

Public boards need no API. Search uses public listings; when a candidate must sign in
to apply, the Internal Agent runs that login and apply flow.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import JobSource

APPLY_MODES = ("manual", "easy_apply", "portal", "mail", "desktop")

DEFAULT_CAREER_PAGE: dict[str, Any] = {
    "summary": (
        "Employer career / listing page. Listings are public — no board account and no admin API. "
        "Open jobs, then apply on the company site or ATS. Employer-portal logins use Portal tasks, not board signup."
    ),
    "steps": [
        "Open the public careers or jobs URL and find matching roles (no login for search).",
        "Open the job detail and note the apply CTA (Apply, Apply on company site, Easy Apply, or email).",
        "If the apply host is Greenhouse, Lever, Workday, Ashby, or similar: capture the portal and follow that ATS flow.",
        "When an employer portal needs candidate login: complete the portal account task, then continue apply.",
        "If only a published HR email is available: use mail apply.",
        "After submitting for the candidate, mark the application applied (manual or automation result).",
    ],
    # Board registration is not required for career pages; ATS logins are PortalAccountTask.
    "login_required_to_search": False,
    "login_required_to_apply": False,
    "apply_modes": ["portal", "mail", "manual"],
    "notes": "Never store an admin password for this source. Candidate credentials stay in the agent vault / portal task.",
}

DEFAULT_FEED: dict[str, Any] = {
    "summary": "Public RSS/Atom feed for discovery only. Applying happens on the job URL in each item.",
    "steps": [
        "Discovery pulls public feed items into the catalogue (no candidate login).",
        "Open the job URL from the listing.",
        "Follow the employer/ATS apply path; Internal Agent handles candidate login when required.",
    ],
    "login_required_to_search": False,
    "login_required_to_apply": False,
    "apply_modes": ["portal", "mail", "manual"],
    "notes": "",
}

# Built-in boards: how search vs apply works for the Internal Agent.
DEFAULTS: dict[str, dict[str, Any]] = {
    "linkedin": {
        "summary": "LinkedIn Jobs. Search public/job listings; apply via Easy Apply (desktop agent) or company site. Candidate LinkedIn login required to apply.",
        "steps": [
            "Open the pre-filled LinkedIn Jobs search from the brief (public browsing where allowed).",
            "Prefer Easy Apply roles when the candidate desktop agent / Easy Apply path is enabled.",
            "For non–Easy Apply: open the company site or ATS from the posting and apply there.",
            "Ensure the candidate LinkedIn login is saved and Connected before applying.",
            "Mark applied after Easy Apply or manual submit; LinkedIn is not auto-submitted by central Playwright.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["easy_apply", "desktop", "manual", "portal"],
        "notes": "Platform LinkedIn toggle gates desktop Easy Apply. Treat LinkedIn as manual/desktop — not a public feed.",
    },
    "naukri": {
        "summary": "Naukri. Public job search; on-site Apply needs candidate Naukri login. Company-site links may use portal/mail apply.",
        "steps": [
            "Open the Naukri search URL from the brief and collect matching jobs.",
            "For Naukri Apply: candidate account must be Connected in Job site logins.",
            "If the posting redirects to employer careers / ATS: use portal or mail apply.",
            "Desktop agent can run Naukri apply when the Naukri platform source is enabled.",
            "Confirm submission and mark applied.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["desktop", "manual", "portal", "mail"],
        "notes": "No automated RSS. Candidate login is agent-managed.",
    },
    "naukri-campus": {
        "summary": "Naukri Campus (fresher/campus). Same pattern as Naukri — public search, login to apply.",
        "steps": [
            "Search campus listings with the brief keywords.",
            "Apply with a Connected Naukri/Campus candidate login, or follow company-site apply.",
            "Mark applied when done.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "desktop", "portal"],
        "notes": "",
    },
    "indeed-india": {
        "summary": "Indeed India. Browse public results; apply on Indeed or continue to employer site.",
        "steps": [
            "Run the Indeed search from the brief.",
            "Use Indeed Apply when available after candidate Indeed login is Connected.",
            "Otherwise open the employer apply URL and use portal / mail / manual apply.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal", "mail"],
        "notes": "",
    },
    "foundit": {
        "summary": "Foundit (Monster India). Public search; apply with candidate Foundit account or employer redirect.",
        "steps": [
            "Search Foundit with brief keywords/location.",
            "Apply on Foundit after login is Connected, or follow company/ATS link.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "shine": {
        "summary": "Shine.com public listings; candidate Shine login for on-site apply.",
        "steps": [
            "Search Shine from the brief link.",
            "Apply on Shine with Connected login, or continue to employer site.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "timesjobs": {
        "summary": "TimesJobs public search; login for apply or employer redirect.",
        "steps": [
            "Search TimesJobs.",
            "Apply on-site with Connected login or open employer apply URL.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "placementindia": {
        "summary": "PlacementIndia listings. Prefer employer apply links from the posting.",
        "steps": [
            "Search PlacementIndia.",
            "Open job detail → employer/apply URL → portal or mail apply as appropriate.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal", "mail"],
        "notes": "",
    },
    "internshala": {
        "summary": "Internshala internships/jobs. Public browse; Internshala account required to apply.",
        "steps": [
            "Search Internshala from the brief.",
            "Apply after Internshala login is Connected.",
            "Complete any Internshala assessment/cover questions the form asks.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual"],
        "notes": "",
    },
    "unstop": {
        "summary": "Unstop jobs/competitions. Public listings; Unstop login to apply.",
        "steps": [
            "Search Unstop jobs.",
            "Apply with Connected Unstop login; complete profile fields if prompted.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual"],
        "notes": "",
    },
    "wellfound": {
        "summary": "Wellfound (AngelList) startup jobs. Public browse; login to apply / express interest.",
        "steps": [
            "Search Wellfound.",
            "Apply or message with Connected Wellfound login.",
            "If redirect to company ATS, use portal apply.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "instahyre": {
        "summary": "Instahyre. Candidate profile + login; apply / recruiter interest from the board.",
        "steps": [
            "Search Instahyre.",
            "Ensure Connected login and complete profile before applying.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual"],
        "notes": "",
    },
    "cutshort": {
        "summary": "Cutshort. Public jobs; login to apply or chat with recruiters.",
        "steps": [
            "Search Cutshort.",
            "Apply with Connected login or follow company link.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "hirist": {
        "summary": "Hirist (tech). Public search; login to apply.",
        "steps": [
            "Search Hirist.",
            "Apply with Connected login or employer ATS link.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "iimjobs": {
        "summary": "iimjobs. Public listings for mid/senior roles; login to apply.",
        "steps": [
            "Search iimjobs.",
            "Apply with Connected login or company site.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal"],
        "notes": "",
    },
    "facebook-jobs": {
        "summary": "Facebook hiring posts. Found via public web search — never by admin Facebook login. Apply per post (form, messenger, or external link).",
        "steps": [
            "Use Firecrawl / web search or the Facebook jobs search link — do not use an admin Facebook session for discovery.",
            "Open the hiring post; follow Apply, external careers link, or contact instructions.",
            "If an external ATS/career page: portal or mail apply.",
            "Only use a candidate Facebook login if the post itself requires it to apply.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal", "mail"],
        "notes": "Discovery must not log into Facebook as the platform admin.",
    },
    "aicte-internship": {
        "summary": "AICTE Internship portal. Public internship listings; student login to apply.",
        "steps": [
            "Browse public internship listings on the AICTE portal.",
            "Apply with the candidate student account after login is Connected.",
            "Complete any internship-specific profile/documents required by the portal.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual"],
        "notes": "",
    },
    "careerjet-india": {
        "summary": "Careerjet aggregator. Opens employer sites — apply on the destination, not Careerjet itself.",
        "steps": [
            "Search Careerjet.",
            "Follow through to the employer/ATS URL and apply there (portal/mail/manual).",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["portal", "mail", "manual"],
        "notes": "Aggregator: real apply is almost always off-site.",
    },
    "jooble-india": {
        "summary": "Jooble aggregator. Apply on the employer site linked from the result.",
        "steps": [
            "Search Jooble.",
            "Open employer apply URL → portal / mail / manual.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["portal", "mail", "manual"],
        "notes": "",
    },
    "jora-india": {
        "summary": "Jora aggregator. Continue to employer apply page.",
        "steps": [
            "Search Jora.",
            "Open employer listing and complete apply there.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["portal", "mail", "manual"],
        "notes": "",
    },
    "jobrapido": {
        "summary": "Jobrapido aggregator. Apply on destination employer sites.",
        "steps": [
            "Search Jobrapido.",
            "Follow employer link → apply via portal/mail/manual.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["portal", "mail", "manual"],
        "notes": "",
    },
    "talent": {
        "summary": "Talent.com aggregator. Apply on the linked employer page.",
        "steps": [
            "Search Talent.com.",
            "Open employer apply path.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["portal", "mail", "manual"],
        "notes": "",
    },
}

for _key in (
    "jobiba", "jobcenter", "yuvajobs", "freshersworld", "freshersnow", "freshersvoice",
    "geeksforgeeks-jobs", "uplers", "hirastra", "jobhunt-network", "prepinsta", "jobskar",
):
    DEFAULTS[_key] = {
        "summary": f"{_key.replace('-', ' ').title()} public job listings. Search without login; apply on-site or via employer link.",
        "steps": [
            "Open the board search from the brief.",
            "Collect matching jobs from public pages.",
            "Apply with Connected board login when on-site apply exists, otherwise follow employer/ATS/mail.",
        ],
        "login_required_to_search": False,
        "login_required_to_apply": True,
        "apply_modes": ["manual", "portal", "mail"],
        "notes": "",
    }


def _clean_steps(steps: Any) -> list[str]:
    if isinstance(steps, str):
        parts = [line.strip(" •-\t") for line in steps.splitlines()]
        return [p for p in parts if p][:20]
    if not isinstance(steps, list):
        return []
    out: list[str] = []
    for item in steps:
        text = str(item or "").strip()
        if text:
            out.append(text[:500])
        if len(out) >= 20:
            break
    return out


def _clean_modes(modes: Any) -> list[str]:
    if isinstance(modes, str):
        modes = [m.strip() for m in modes.replace(";", ",").split(",")]
    if not isinstance(modes, list):
        return ["manual"]
    allowed = []
    for mode in modes:
        key = str(mode or "").strip().lower()
        if key in APPLY_MODES and key not in allowed:
            allowed.append(key)
    return allowed or ["manual"]


def normalize(data: dict | None, *, fallback: dict | None = None) -> dict:
    base = dict(fallback or DEFAULT_CAREER_PAGE)
    raw = data if isinstance(data, dict) else {}
    summary = str(raw.get("summary") or base.get("summary") or "").strip()[:2000]
    steps = _clean_steps(raw.get("steps")) or list(base.get("steps") or [])
    modes = _clean_modes(raw.get("apply_modes") if "apply_modes" in raw else base.get("apply_modes"))
    login_apply = raw.get("login_required_to_apply", base.get("login_required_to_apply", True))
    if isinstance(login_apply, str):
        login_apply = login_apply.strip().lower() in {"1", "true", "yes", "y"}
    login_search = raw.get("login_required_to_search", base.get("login_required_to_search", False))
    if isinstance(login_search, str):
        login_search = login_search.strip().lower() in {"1", "true", "yes", "y"}
    return {
        "summary": summary,
        "steps": steps,
        "login_required_to_search": bool(login_search),
        "login_required_to_apply": bool(login_apply),
        "apply_modes": modes,
        "notes": str(raw.get("notes") if "notes" in raw else base.get("notes") or "").strip()[:2000],
        "updated_at": str(raw.get("updated_at") or "")[:64],
        "is_custom": bool(raw.get("is_custom")),
    }


def default_for_key(key: str, *, access_method: str = "") -> dict:
    cleaned = str(key or "").strip().lower()
    if cleaned in DEFAULTS:
        return normalize(DEFAULTS[cleaned], fallback=DEFAULTS[cleaned])
    if cleaned.startswith("co-") or access_method == "browser_search":
        return normalize(DEFAULT_CAREER_PAGE)
    return normalize(DEFAULT_FEED)


def instructions_for(row: JobSource) -> dict:
    settings = dict(row.settings or {})
    stored = settings.get("apply_instructions")
    fallback = default_for_key(row.key, access_method=row.access_method or "")
    if isinstance(stored, dict) and (str(stored.get("summary") or "").strip() or stored.get("steps")):
        out = normalize(stored, fallback=fallback)
        out["is_custom"] = True
        return out
    out = fallback
    out["is_custom"] = False
    return out


def registration_required_from_instructions(data: dict | None) -> bool:
    """True when the candidate needs a board/portal account to search or apply."""
    tip = data or {}
    return bool(tip.get("login_required_to_search")) or bool(tip.get("login_required_to_apply"))


def registration_category_from_instructions(data: dict | None) -> str:
    return "required" if registration_required_from_instructions(data) else "not_required"


def instructions_for_platform(db: Session, platform: str) -> dict:
    """Resolve apply instructions for a job's platform key (JobSource.key / Job.platform)."""
    key = str(platform or "").strip().lower()
    if not key:
        return public_instructions_dict(default_for_key(""))
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is not None:
        return public_instructions(row)
    return public_instructions_dict(default_for_key(key))


def public_instructions_dict(data: dict) -> dict:
    tip = normalize(data)
    return {
        "summary": tip["summary"],
        "steps": tip["steps"],
        "login_required_to_search": tip["login_required_to_search"],
        "login_required_to_apply": tip["login_required_to_apply"],
        "apply_modes": tip["apply_modes"],
        "notes": tip["notes"],
        "updated_at": tip.get("updated_at") or None,
        "is_custom": bool(tip.get("is_custom")),
        "registration_required": registration_required_from_instructions(tip),
        "registration_category": registration_category_from_instructions(tip),
    }


def board_login_required_for_platform(db: Session, platform: str) -> bool:
    """False for company career / public feed defaults — board account not needed to apply."""
    return bool(instructions_for_platform(db, platform).get("registration_required"))


def public_instructions(row: JobSource) -> dict:
    data = instructions_for(row)
    return {
        "summary": data["summary"],
        "steps": data["steps"],
        "login_required_to_search": data["login_required_to_search"],
        "login_required_to_apply": data["login_required_to_apply"],
        "apply_modes": data["apply_modes"],
        "notes": data["notes"],
        "updated_at": data.get("updated_at") or None,
        "is_custom": data["is_custom"],
        "registration_required": registration_required_from_instructions(data),
        "registration_category": registration_category_from_instructions(data),
    }


def set_instructions(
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
    row = db.scalar(select(JobSource).where(JobSource.key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Source not found", 404)
    payload = normalize(
        {
            "summary": summary,
            "steps": steps,
            "login_required_to_search": login_required_to_search,
            "login_required_to_apply": login_required_to_apply,
            "apply_modes": apply_modes,
            "notes": notes,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "is_custom": True,
        },
        fallback=default_for_key(key, access_method=row.access_method or ""),
    )
    if not payload["summary"]:
        raise AppError("VALIDATION_ERROR", "Summary is required.", 422)
    if not payload["steps"]:
        raise AppError("VALIDATION_ERROR", "Add at least one step.", 422)
    settings = dict(row.settings or {})
    settings["apply_instructions"] = payload
    row.settings = settings
    db.flush()
    return row


def seed_missing(db: Session, rows: list[JobSource]) -> int:
    """Persist defaults for known built-in boards only (not every co-* career page)."""
    filled = 0
    for row in rows:
        key = str(row.key or "")
        if key not in DEFAULTS:
            continue
        settings = dict(row.settings or {})
        if isinstance(settings.get("apply_instructions"), dict) and settings["apply_instructions"].get("summary"):
            continue
        payload = default_for_key(key, access_method=row.access_method or "")
        payload["updated_at"] = datetime.now(timezone.utc).isoformat()
        payload["is_custom"] = False
        settings["apply_instructions"] = payload
        row.settings = settings
        filled += 1
    if filled:
        db.flush()
    return filled
