"""Tell real employer names apart from job-board names and job-title fragments scraped off listing pages."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import JobSource

# A single word from this set marks the text as a job title or listing label, not an employer.
_ROLE_WORDS = frozenset({
    "administrator", "admin", "developer", "engineer", "consultant", "analyst", "manager", "architect", "specialist",
    "intern", "internship", "job", "jobs", "hiring", "vacancy", "vacancies", "opening", "openings", "fresher",
    "freshers", "executive", "associate", "designer", "tester", "trainee", "officer", "apply", "wfh", "experience",
    "years", "year", "yrs", "salary", "walkin", "walk-in", "urgent", "operator", "clerk", "recruiter", "advisor",
    "candidates", "candidate", "contractor", "requirement", "programming", "maintenance", "setter", "supervisor",
    "coordinator", "assistant", "technician", "itsm", "itom", "itam", "cmdb", "hrsd", "secops",
})
# Whole-text matches: work types, platform skills and places.
_NOT_COMPANIES = frozenset({
    "full time", "part time", "full-time", "part-time", "contract", "permanent", "temporary", "hybrid", "onsite",
    "remote", "ams", "fsm", "csm", "grc", "sam", "ham", "fsm/csm", "csm/fsm", "others", "other", "ios", "android",
    "java", "python", "devops", "cloud", "security", "workspaces", "growth", "detect",
    # places
    "bangalore", "bengaluru", "hyderabad", "pune", "chennai", "mumbai", "delhi", "new delhi", "gurgaon", "gurugram",
    "noida", "greater noida", "kolkata", "ahmedabad", "india", "pan india", "ncr", "national", "nagpur", "nashik",
    "dhanbad", "jaipur", "lucknow", "indore", "bhopal", "surat", "vadodara", "kochi", "cochin", "coimbatore",
    "trivandrum", "thiruvananthapuram", "visakhapatnam", "vizag", "patna", "ranchi", "bhubaneswar", "chandigarh",
    "mohali", "mysore", "mysuru", "mangalore", "madurai", "navi mumbai", "thane", "faridabad", "ghaziabad", "goa",
    "kerala", "karnataka", "maharashtra", "telangana", "tamil nadu", "gujarat", "rajasthan", "haryana",
    "uttar pradesh", "west bengal", "germany", "americas", "apac", "emea", "usa", "us", "uk", "united states",
    "united kingdom", "canada", "australia", "singapore", "dubai", "uae", "europe", "asia", "worldwide", "global",
    "anywhere",
})
_ID_LIKE = re.compile(r"\d{3,}")


def board_names(db: Session) -> set[str]:
    """Lower-cased names that stand for a job board, never for an employer."""
    from backend.app.services.job_discovery import MANUAL_JOB_SOURCES

    # Built-in boards count even before their rows exist in the database.
    names: set[str] = {"linkedin", "naukri", "board"}
    for key, name, _url in MANUAL_JOB_SOURCES:
        names.add(key.replace("-", " ").replace("_", " ").lower())
        names.add(name.strip().lower())
    # Skip co-* career-page imports (thousands of employers) — only real board feeds count.
    for key, name in db.execute(
        select(JobSource.key, JobSource.name).where(~JobSource.key.like("co-%"))
    ):
        source_key = str(key or "").strip().lower()
        names.add(source_key.replace("-", " ").replace("_", " "))
        names.add(str(name or "").strip().lower())
    names.discard("")
    return names


def looks_like_company(name: str | None, *, strict: bool = False) -> bool:
    """False for ids, places, skills and job-title fragments.

    `strict` also rejects separators and brackets. Use it for names guessed from link text; names that a job
    posting itself declares as the hiring organization (and rows already stored) use the relaxed check.
    """
    text = " ".join(str(name or "").split())
    if len(text) < 2 or len(text) > 80:
        return False
    low = text.lower()
    if low in _NOT_COMPANIES or _ID_LIKE.search(text):
        return False
    if strict and ("[" in text or "(" in text or " - " in text or "|" in text or " at " in low):
        return False
    words = re.findall(r"[a-z][a-z-]*", low)
    if not words or any(word in _ROLE_WORDS for word in words):
        return False
    # Comma lists of skills or places ("Cmdb, Itom, Itsm") and slash lists are not an employer.
    parts = [p.strip() for p in re.split(r"[,/]", low) if p.strip()]
    return not (len(parts) > 1 and all(p in _NOT_COMPANIES or p in _ROLE_WORDS for p in parts))


def employer_or_blank(name: str | None, boards: set[str]) -> str:
    """The employer name for display, or "" when the stored value is a job board or other non-employer text."""
    text = " ".join(str(name or "").split())
    return text if is_employer(text, boards) else ""


def is_employer(name: str | None, boards: set[str], *, strict: bool = False) -> bool:
    text = " ".join(str(name or "").split())
    return looks_like_company(text, strict=strict) and text.lower() not in boards
