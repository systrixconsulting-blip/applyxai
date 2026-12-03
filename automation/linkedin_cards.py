"""LinkedIn job-search helpers that do not need a browser.

The classic results page (`/jobs/search/`) lists `li[data-occludable-job-id]`.
LinkedIn now redirects that URL to `/jobs/search-results/`, where each card is a
`div[role=button]` and the open job id lives in `currentJobId`.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlencode, urlparse

# Stable hooks on the server-driven results page. Hashed class names are not used.
SEMANTIC_CARD_CSS = (
    'div[role="button"][componentkey^="job-card"], '
    'div[componentkey^="job-card-component-ref-"]'
)

_WORK_STYLES = ("On-site", "Remote", "Hybrid")
_DATE_TPR = {
    "Past 24 hours": "r86400",
    "Past week": "r604800",
    "Past month": "r2592000",
}
_EXPERIENCE_CODES = {
    "Internship": "1",
    "Entry level": "2",
    "Associate": "3",
    "Mid-Senior level": "4",
    "Director": "5",
    "Executive": "6",
}
_JOB_TYPE_CODES = {
    "Full-time": "F",
    "Part-time": "P",
    "Contract": "C",
    "Temporary": "T",
    "Internship": "I",
    "Volunteer": "V",
}
_WORKPLACE_CODES = {
    "On-site": "1",
    "Remote": "2",
    "Hybrid": "3",
}


def jobs_search_url(
    term: str,
    location: str = "",
    date_posted: str = "",
    *,
    easy_apply: bool = False,
    experience_level: list[str] | None = None,
    job_type: list[str] | None = None,
    on_site: list[str] | None = None,
) -> str:
    """Classic search URL. LinkedIn may redirect it to `/jobs/search-results/`."""
    params: dict[str, str] = {"keywords": term}
    if location and location.strip():
        params["location"] = location.strip()
    tpr = _DATE_TPR.get((date_posted or "").strip())
    if tpr:
        params["f_TPR"] = tpr
    if easy_apply:
        params["f_AL"] = "true"
    experience = ",".join(
        _EXPERIENCE_CODES[name] for name in (experience_level or []) if name in _EXPERIENCE_CODES
    )
    if experience:
        params["f_E"] = experience
    kinds = ",".join(_JOB_TYPE_CODES[name] for name in (job_type or []) if name in _JOB_TYPE_CODES)
    if kinds:
        params["f_JT"] = kinds
    places = ",".join(_WORKPLACE_CODES[name] for name in (on_site or []) if name in _WORKPLACE_CODES)
    if places:
        params["f_WT"] = places
    return "https://www.linkedin.com/jobs/search/?" + urlencode(params)


def job_id_from_url(url: str) -> str:
    query = parse_qs(urlparse(url or "").query)
    for key in ("currentJobId", "currentJobid"):
        values = query.get(key) or []
        if values and str(values[0]).isdigit():
            return str(values[0])
    match = re.search(r"/jobs/view/(\d+)", url or "")
    return match.group(1) if match else ""


def parse_semantic_card_text(text: str) -> dict:
    """Title, company, and location from the plain text of a new-style job card."""
    lines = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("dismiss"):
            continue
        lines.append(line)
    title = lines[0] if lines else ""
    company = lines[1] if len(lines) > 1 else ""
    work_location = "Unknown"
    work_style = "Unknown"
    for line in lines[2:]:
        if not any(style in line for style in _WORK_STYLES):
            continue
        work_location = line
        if "(" in line and ")" in line:
            work_style = line[line.rfind("(") + 1:line.rfind(")")]
            work_location = line[:line.rfind("(")].strip() or "Unknown"
        break
    applied = any(line == "Applied" for line in lines)
    return {
        "title": title,
        "company": company,
        "work_location": work_location,
        "work_style": work_style,
        "applied": applied,
    }


def detail_pane_unavailable(text: str) -> bool:
    """True when the right-hand job pane failed instead of showing the posting."""
    lowered = (text or "").lower()
    return (
        "unable to load the page" in lowered
        or "job posting has been removed" in lowered
        or "job id provided may not be valid" in lowered
    )
