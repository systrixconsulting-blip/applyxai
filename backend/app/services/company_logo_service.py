"""Resolve and store employer logos from the company website domain.

Prefer logos discovered on the company homepage during profiling (og:image,
apple-touch-icon, header logo images). Fall back to a public favicon CDN so the
admin UI always has a mark when a website exists.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import CompanyAiReview, CompanyDirectoryProfile

logger = logging.getLogger("applyxai.company_logo")

_DOMAIN = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$", re.I)
_PLACEHOLDER_LOGO = re.compile(r"google\.com/s2/favicons|icons\.duckduckgo\.com/ip3/", re.I)


def hostname_of(url_or_host: str) -> str:
    text = str(url_or_host or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = f"https://{text}"
    host = (urlparse(text).hostname or "").lower().removeprefix("www.")
    if not host or "." not in host or not _DOMAIN.match(host):
        return ""
    # Skip job boards / social — those are not employer marks.
    blocked = (
        "linkedin.com", "naukri.com", "indeed.com", "glassdoor.com", "shine.com",
        "facebook.com", "twitter.com", "x.com", "instagram.com", "youtube.com",
        "google.com", "google.co.in",
    )
    if any(host == b or host.endswith("." + b) for b in blocked):
        return ""
    return host


def logo_url_for_domain(domain: str) -> str:
    """Stable public favicon URL for a domain (Google favicon CDN, 128px) — last-resort mark."""
    host = hostname_of(domain)
    if not host:
        return ""
    return f"https://www.google.com/s2/favicons?domain={host}&sz=128"


def logo_url_for_website(website: str) -> str:
    return logo_url_for_domain(website)


def is_placeholder_logo(url: str) -> bool:
    return bool(_PLACEHOLDER_LOGO.search(str(url or "")))


def apply_logo(profile: CompanyDirectoryProfile, logo_url: str, *, force: bool = False) -> bool:
    """Store a discovered logo, upgrading empty or favicon-placeholder values."""
    clean = str(logo_url or "").strip()
    if not clean.lower().startswith(("http://", "https://")):
        return False
    current = str(profile.logo_url or "").strip()
    if current and not force and not is_placeholder_logo(current):
        return False
    if current == clean[:512]:
        return False
    profile.logo_url = clean[:512]
    return True


def ensure_logo(profile: CompanyDirectoryProfile, *, force: bool = False) -> bool:
    """Fill logo_url from website (or AI official domain). Returns True when changed."""
    current = str(profile.logo_url or "").strip()
    if current and not force and not is_placeholder_logo(current):
        return False
    website = str(profile.website or "").strip()
    logo = logo_url_for_website(website)
    if not logo:
        return False
    return apply_logo(profile, logo, force=True)


def ensure_logo_from_domains(profile: CompanyDirectoryProfile, domains: list[str], *, force: bool = False) -> bool:
    current = str(profile.logo_url or "").strip()
    if current and not force and not is_placeholder_logo(current):
        return False
    if ensure_logo(profile, force=force):
        return True
    for domain in domains or []:
        logo = logo_url_for_domain(str(domain or ""))
        if logo and apply_logo(profile, logo, force=True):
            return True
    return False


def import_logos(db: Session, *, force: bool = False, limit: int | None = None) -> dict:
    """Fill missing logos for every directory company that has a website or AI domain."""
    from backend.app.core.sqlite_retry import commit_with_retry
    from backend.app.services import company_ai_service

    profiles = list(db.scalars(select(CompanyDirectoryProfile).order_by(CompanyDirectoryProfile.company_name)).all())
    keys = [p.company_key for p in profiles if p.company_key]
    reviews = {
        r.company_key: r
        for r in db.scalars(select(CompanyAiReview).where(CompanyAiReview.company_key.in_(keys))).all()
        if company_ai_service.is_fresh(r)
    } if keys else {}

    filled = 0
    skipped = 0
    missing = 0
    pending = 0
    scanned = 0
    for profile in profiles:
        scanned += 1
        if limit is not None and filled >= int(limit):
            break
        if not force and str(profile.logo_url or "").strip():
            skipped += 1
            continue
        review = reviews.get(profile.company_key)
        domains = list(review.official_domains or []) if review is not None else []
        if ensure_logo_from_domains(profile, domains, force=force):
            filled += 1
            pending += 1
        else:
            missing += 1
        if pending >= 100:
            commit_with_retry(db, attempts=20, base_delay=0.05)
            pending = 0
    if pending:
        commit_with_retry(db, attempts=20, base_delay=0.05)
    return {
        "scanned": scanned,
        "filled": filled,
        "skipped": skipped,
        "missing": missing,
        "message": (
            f"Imported logos for {filled} compan{'y' if filled == 1 else 'ies'} "
            f"({skipped} already had a logo, {missing} still need a website)."
            if filled or skipped or missing
            else "No companies to update."
        ),
    }
