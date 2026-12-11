"""Structured company intelligence collected during web profiling.

When HR/company profiling runs, scraped pages are summarised into four buckets:
basic firmographics, locations, careers/recruitment, and ATS/application portal.
Unknown values stay empty — never invent facts.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

logger = logging.getLogger("applyxai.company_intelligence")

_JSON_BLOCK = re.compile(r"\{.*\}", re.S)

INTELLIGENCE_SYSTEM = """You extract structured employer intelligence for an Indian job-application platform (ApplyX AI).
You are given the company name and text scraped from public web pages (about, careers, ATS portals).

Rules:
- Use ONLY facts supported by the provided text. Never invent CIN numbers, stock symbols, headcounts, URLs, or office lists.
- If a field is unknown or not evidenced, use "" for strings, [] for arrays, null for booleans/numbers you cannot decide, and false only when the text clearly says no.
- Prefer official careers / company site URLs over job-board aggregators.
- ATS provider examples: Workday, Greenhouse, Lever, iCIMS, Taleo, SuccessFactors, SmartRecruiters, Ashby, Workable, Darwinbox, Zoho Recruit, Naukri RMS, custom.
- company_type must be one of: private, public, startup, mnc, government, nonprofit, unknown (or "").
- operating_status: active, acquired, closed, unknown (or "").

Reply with ONE JSON object only (no markdown) matching this shape:
{
  "basic": {
    "registered_name": "",
    "brand_name": "",
    "logo_url": "",
    "website": "",
    "description": "",
    "industry": "",
    "sub_industry": "",
    "company_type": "",
    "founded_year": null,
    "headquarters": "",
    "employee_count_range": "",
    "parent_company": "",
    "subsidiaries": [],
    "operating_status": "",
    "cin_registration_number": "",
    "stock_symbol": ""
  },
  "locations": {
    "headquarters_address": "",
    "corporate_office": "",
    "branch_offices": [],
    "country": "",
    "state": "",
    "city": "",
    "pin_zip": "",
    "google_maps_url": "",
    "place_id": "",
    "plus_code": "",
    "latitude": "",
    "longitude": "",
    "street_address": "",
    "phone": "",
    "opening_hours": "",
    "development_centres": [],
    "global_delivery_centres": [],
    "remote_working_locations": [],
    "hiring_locations": []
  },
  "reputation": {
    "google_rating": "",
    "google_review_count": "",
    "glassdoor_rating": "",
    "glassdoor_review_count": "",
    "google_price_level": "",
    "maps_scraped_at": ""
  },
  "careers": {
    "careers_page_url": "",
    "job_search_page_url": "",
    "current_vacancies_note": "",
    "job_categories": [],
    "hiring_departments": [],
    "experience_levels": [],
    "fresher_hiring": null,
    "experienced_hiring": null,
    "internship_opportunities": null,
    "graduate_programmes": null,
    "campus_recruitment": null,
    "walk_in_interviews": null,
    "apprenticeships": null,
    "remote_jobs": null,
    "hybrid_jobs": null,
    "contract_employment": null,
    "recruitment_process": "",
    "typical_interview_rounds": "",
    "recruitment_faqs_url": "",
    "public_recruitment_contact": "",
    "employee_referral_programme": null
  },
    "ats": {
    "provider_name": "",
    "portal_url": "",
    "job_listing_url_pattern": "",
    "application_url_pattern": "",
    "registration_page_url": "",
    "login_page_url": "",
    "candidate_account_required": null,
    "guest_application_supported": null,
    "email_verification_required": null,
    "mobile_otp_required": null,
    "captcha_present": null,
    "mfa_requirements": "",
    "resume_upload_formats": [],
    "cover_letter_required": null,
    "mandatory_application_fields": [],
    "candidate_profile_requirements": [],
    "screening_questionnaire": null,
    "application_status_tracking": null,
    "automation_permission_status": "unknown",
    "last_portal_verification_date": ""
  },
  "social": {
    "linkedin": "",
    "facebook": "",
    "twitter": "",
    "instagram": "",
    "youtube": "",
    "github": "",
    "glassdoor": ""
  }
}"""


def empty_intelligence() -> dict[str, Any]:
    return {
        "basic": {
            "registered_name": "",
            "brand_name": "",
            "logo_url": "",
            "website": "",
            "description": "",
            "industry": "",
            "sub_industry": "",
            "company_type": "",
            "founded_year": None,
            "headquarters": "",
            "employee_count_range": "",
            "parent_company": "",
            "subsidiaries": [],
            "operating_status": "",
            "cin_registration_number": "",
            "stock_symbol": "",
        },
        "locations": {
            "headquarters_address": "",
            "corporate_office": "",
            "branch_offices": [],
            "country": "",
            "state": "",
            "city": "",
            "pin_zip": "",
            "google_maps_url": "",
            "place_id": "",
            "plus_code": "",
            "latitude": "",
            "longitude": "",
            "street_address": "",
            "phone": "",
            "opening_hours": "",
            "development_centres": [],
            "global_delivery_centres": [],
            "remote_working_locations": [],
            "hiring_locations": [],
        },
        "reputation": {
            "google_rating": "",
            "google_review_count": "",
            "glassdoor_rating": "",
            "glassdoor_review_count": "",
            "google_price_level": "",
            "maps_scraped_at": "",
        },
        "careers": {
            "careers_page_url": "",
            "job_search_page_url": "",
            "current_vacancies_note": "",
            "job_categories": [],
            "hiring_departments": [],
            "experience_levels": [],
            "fresher_hiring": None,
            "experienced_hiring": None,
            "internship_opportunities": None,
            "graduate_programmes": None,
            "campus_recruitment": None,
            "walk_in_interviews": None,
            "apprenticeships": None,
            "remote_jobs": None,
            "hybrid_jobs": None,
            "contract_employment": None,
            "recruitment_process": "",
            "typical_interview_rounds": "",
            "recruitment_faqs_url": "",
            "public_recruitment_contact": "",
            "employee_referral_programme": None,
        },
        "ats": {
            "provider_name": "",
            "portal_url": "",
            "job_listing_url_pattern": "",
            "application_url_pattern": "",
            "registration_page_url": "",
            "login_page_url": "",
            "candidate_account_required": None,
            "guest_application_supported": None,
            "email_verification_required": None,
            "mobile_otp_required": None,
            "captcha_present": None,
            "mfa_requirements": "",
            "resume_upload_formats": [],
            "cover_letter_required": None,
            "mandatory_application_fields": [],
            "candidate_profile_requirements": [],
            "screening_questionnaire": None,
            "application_status_tracking": None,
            "automation_permission_status": "unknown",
            "last_portal_verification_date": "",
        },
        "social": {
            "linkedin": "",
            "facebook": "",
            "twitter": "",
            "instagram": "",
            "youtube": "",
            "github": "",
            "glassdoor": "",
        },
        "collected_at": None,
        "coverage": {"filled": 0, "total": 0},
    }


def _as_str(value: Any, limit: int = 2000) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    text = " ".join(str(value).split()).strip()
    return text[:limit]


def _as_str_list(value: Any, *, limit_items: int = 40, item_limit: int = 300) -> list[str]:
    if not isinstance(value, list):
        if value in (None, ""):
            return []
        text = _as_str(value, item_limit)
        return [text] if text else []
    out: list[str] = []
    for item in value:
        text = _as_str(item, item_limit)
        if text and text not in out:
            out.append(text)
        if len(out) >= limit_items:
            break
    return out


def _as_bool(value: Any) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "yes", "y", "1"}:
        return True
    if text in {"false", "no", "n", "0"}:
        return False
    return None


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None
    if 1800 <= num <= 2100:
        return num
    return num if 0 < num < 10_000_000 else None


_BOOL_KEYS = {
    "fresher_hiring", "experienced_hiring", "internship_opportunities", "graduate_programmes",
    "campus_recruitment", "walk_in_interviews", "apprenticeships", "remote_jobs", "hybrid_jobs",
    "contract_employment", "employee_referral_programme", "candidate_account_required",
    "guest_application_supported", "email_verification_required", "mobile_otp_required",
    "captcha_present", "cover_letter_required", "screening_questionnaire", "application_status_tracking",
}
_LONG_TEXT_KEYS = {"description", "recruitment_process", "typical_interview_rounds"}


def _merge_section(template: dict[str, Any], raw: Any) -> dict[str, Any]:
    src = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {}
    for key, default in template.items():
        value = src.get(key, default)
        if isinstance(default, list):
            out[key] = _as_str_list(value)
        elif key == "founded_year":
            out[key] = _as_int(value)
        elif key in _BOOL_KEYS:
            out[key] = _as_bool(value)
        else:
            out[key] = _as_str(value, 2000 if key in _LONG_TEXT_KEYS else 512)
    return out


def normalize_intelligence(raw: Any) -> dict[str, Any]:
    base = empty_intelligence()
    src = raw if isinstance(raw, dict) else {}
    for section in ("basic", "locations", "reputation", "careers", "ats", "social"):
        base[section] = _merge_section(base[section], src.get(section))
    base["collected_at"] = _as_str(src.get("collected_at") or "") or None
    base["coverage"] = _coverage(base)
    return base


def _coverage(data: dict[str, Any]) -> dict[str, int]:
    filled = 0
    total = 0
    for section in ("basic", "locations", "reputation", "careers", "ats", "social"):
        block = data.get(section) or {}
        if not isinstance(block, dict):
            continue
        for value in block.values():
            total += 1
            if value is None or value == "" or value == [] or value == "unknown":
                continue
            filled += 1
    return {"filled": filled, "total": total}


def parse_intelligence_json(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    if not text:
        return empty_intelligence()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = _JSON_BLOCK.search(text)
        if not match:
            return empty_intelligence()
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return empty_intelligence()
    return normalize_intelligence(parsed)


def intelligence_search_queries(company: str) -> list[str]:
    quoted = company.strip()
    return [
        f'"{quoted}" official website about company headquarters',
        f'"{quoted}" careers jobs openings "join us" OR "work with us"',
        f'"{quoted}" (greenhouse OR lever OR workday OR icims OR taleo OR smartrecruiters OR ashby) careers',
        f'"{quoted}" recruitment process interview OR fresher OR internship OR campus',
        f'"{quoted}" CIN OR "corporate identification" OR "registered office" OR NSE OR BSE',
    ]


def build_corpus(pages: list[dict[str, str]], *, max_chars: int = 28_000) -> str:
    chunks: list[str] = []
    used = 0
    for page in pages:
        url = _as_str(page.get("url"), 500)
        title = _as_str(page.get("title"), 200)
        text = _as_str(page.get("text"), 8_000)
        if not text and not url:
            continue
        block = f"URL: {url}\nTITLE: {title}\nTEXT:\n{text}\n"
        if used + len(block) > max_chars:
            remain = max_chars - used
            if remain < 400:
                break
            block = block[:remain]
            chunks.append(block)
            break
        chunks.append(block)
        used += len(block)
    return "\n---\n".join(chunks)


def extract_intelligence(db: Session, *, company: str, pages: list[dict[str, str]]) -> dict[str, Any]:
    """Ask the platform AI to structure scraped page text into the intelligence schema."""
    from backend.app.services import ai_service
    from backend.app.services.ai_service import AiTask
    from backend.app.services.platform_settings_service import get_effective_ai

    corpus = build_corpus(pages)
    if len(corpus) < 80:
        return empty_intelligence()

    try:
        cfg = get_effective_ai(db)
    except Exception:
        logger.exception("AI config unavailable for company intelligence")
        return empty_intelligence()
    if cfg is None or not getattr(cfg, "enabled", True):
        return empty_intelligence()

    user = (
        f"Company name: {company}\n\n"
        f"Public page evidence:\n{corpus}\n\n"
        "Extract every supported field. Leave unknowns empty/null."
    )
    try:
        raw = ai_service.complete_with_config(
            cfg,
            AiTask.COMPANY_PROFILE,
            system=INTELLIGENCE_SYSTEM,
            user=user,
            temperature=0,
            max_tokens=2500,
        )
    except Exception:
        logger.exception("Company intelligence AI extract failed for %s", company)
        return empty_intelligence()

    data = parse_intelligence_json(raw)
    data["collected_at"] = datetime.now(timezone.utc).isoformat()
    data["coverage"] = _coverage(data)
    return data


def merge_intelligence(existing: Any, incoming: Any) -> dict[str, Any]:
    """Prefer newly filled values; keep previous non-empty values when the new extract is blank."""
    old = normalize_intelligence(existing)
    new = normalize_intelligence(incoming)
    for section in ("basic", "locations", "reputation", "careers", "ats", "social"):
        merged = dict(old[section])
        for key, value in new[section].items():
            if value is None or value == "" or value == [] or value == "unknown":
                continue
            merged[key] = value
        new[section] = merged
    if not new.get("collected_at"):
        new["collected_at"] = old.get("collected_at")
    new["coverage"] = _coverage(new)
    return new


def heuristic_intelligence(
    *,
    company: str,
    website: str = "",
    about: str = "",
    location: str = "",
    industry: str = "",
    social: dict[str, str] | None = None,
    job_links: list[dict] | None = None,
    pages: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Fill evidenced firmographics/social fields without calling the AI provider."""
    data = empty_intelligence()
    basic = data["basic"]
    locations = data["locations"]
    careers = data["careers"]
    social_out = data["social"]

    basic["brand_name"] = _as_str(company, 255)
    basic["registered_name"] = _as_str(company, 255)
    basic["website"] = _as_str(website, 512)
    basic["description"] = _as_str(about, 2000)
    basic["industry"] = _as_str(industry, 255)
    basic["headquarters"] = _as_str(location, 512)
    if location:
        locations["headquarters_address"] = _as_str(location, 512)
        parts = [p.strip() for p in location.split(",") if p.strip()]
        if parts:
            locations["city"] = parts[0][:255]
        if len(parts) >= 2:
            locations["country"] = parts[-1][:255]

    for key, value in (social or {}).items():
        if key in social_out and value:
            social_out[key] = _as_str(value, 1024)

    for item in job_links or []:
        url = _as_str((item or {}).get("url"), 1024)
        if url.startswith("http") and not careers["careers_page_url"]:
            careers["careers_page_url"] = url
            break

    # Prefer LinkedIn/Facebook page URLs observed as crawled page sources.
    for page in pages or []:
        url = _as_str((page or {}).get("url"), 1024)
        title = _as_str((page or {}).get("title"), 300).lower()
        host = url.lower()
        if "linkedin.com/company/" in host and not social_out["linkedin"]:
            social_out["linkedin"] = url
        if ("facebook.com/" in host or "fb.com/" in host) and not social_out["facebook"]:
            social_out["facebook"] = url
        if ("career" in host or "career" in title or "job" in host) and not careers["careers_page_url"] and url.startswith("http"):
            careers["careers_page_url"] = url

    data["collected_at"] = datetime.now(timezone.utc).isoformat()
    data["coverage"] = _coverage(data)
    return data


def intelligence_for_api(raw: Any) -> dict[str, Any]:
    return normalize_intelligence(raw)
