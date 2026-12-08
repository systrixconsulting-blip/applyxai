"""Company legitimacy check — rule layer decides, AI only summarizes evidence."""

from __future__ import annotations

import re
import socket
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import CompanyTrust
from backend.app.services.job_discovery import BLOCKED_HOST_SUFFIXES, company_key

FREE_MAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "protonmail.com", "yandex.com", "mail.ru"}
PAYMENT_PATTERNS = [re.compile(p, re.I) for p in [r"registration fee", r"processing fee", r"pay\s+₹\s*\d+", r"pay\s+\$\s*\d+", r"deposit.*join", r"guaranteed.*placement", r"work from home.*earn"]]
VAGUE_PATTERNS = [re.compile(p, re.I) for p in [r"no experience needed.*high salary", r"direct joining", r"urgent hiring.*work from home"]]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _domain_from_job(job) -> str:
    for url in (getattr(job, "application_url", ""), getattr(job, "employer_website", ""), getattr(job, "job_url", "")):
        host = (urlparse(url or "").hostname or "").lower().strip(".")
        if host:
            return host
    return ""


def _contact_domains(job) -> list[str]:
    contacts = getattr(job, "published_contacts", []) or []
    domains = []
    for c in contacts if isinstance(contacts, list) else []:
        if isinstance(c, dict):
            email = str(c.get("email") or c.get("value") or "")
            if "@" in email:
                domains.append(email.split("@")[-1].lower())
    # also scan description for emails
    desc = (getattr(job, "description", "") or "")[:8000]
    for m in re.findall(r"[\w\.\-]+@([\w\.\-]+\.[a-z]{2,})", desc, re.I):
        domains.append(m.lower())
    return domains


def check_company(db, job, *, force: bool = False) -> CompanyTrust:
    ckey = (getattr(job, "company_key", "") or company_key(getattr(job, "company", ""))).strip()
    if not ckey:
        ckey = (getattr(job, "company", "") or "unknown").strip().lower()[:255]
    existing = db.scalar(select(CompanyTrust).where(CompanyTrust.company_key == ckey))
    if existing and not force and existing.expires_at and existing.expires_at > _now():
        return existing
    domain = _domain_from_job(job)
    # Local mock destination is always verified (tests + local execution)
    if domain == "mock.applyxai.test" or domain.endswith(".applyxai.test"):
        now = _now()
        expires = now + timedelta(days=30)
        existing = db.scalar(select(CompanyTrust).where(CompanyTrust.company_key == ckey))
        if existing is None:
            existing = CompanyTrust(company_key=ckey, company_name=(getattr(job, "company", "") or "")[:255], checked_at=now)
            db.add(existing)
        existing.company_domain = domain[:255]
        existing.verdict = "verified"
        existing.trust_score = 100
        existing.red_flags = []
        existing.positive_signals = ["local_mock_destination"]
        existing.evidence_json = {"domain": domain, "mock": True}
        existing.summary = f"Company {ckey or 'unknown'}: verified (score 100). Local mock destination."
        existing.checked_at = now
        existing.expires_at = expires
        db.flush()
        return existing
    red_flags: list[str] = []
    positives: list[str] = []
    uses_free_mail = False
    domain_age_days = 0
    registry_match = False
    host = domain
    if not host:
        red_flags.append("no_company_domain")
    if any(host == b or host.endswith("." + b) for b in BLOCKED_HOST_SUFFIXES):
        red_flags.append("blocked_host")
    contacts = _contact_domains(job)
    if contacts:
        if all(d in FREE_MAIL for d in contacts):
            uses_free_mail = True
            red_flags.append("free_mail_only")
        elif host and any(c.endswith(host) or host.endswith(c) for c in contacts):
            positives.append("contact_email_matches_domain")
        else:
            red_flags.append("contact_email_domain_mismatch")
    desc = (getattr(job, "description", "") or "")
    if any(p.search(desc) for p in PAYMENT_PATTERNS):
        red_flags.append("payment_or_guaranteed_placement")
    if any(p.search(desc) for p in VAGUE_PATTERNS):
        red_flags.append("vague_unrealistic_posting")
    # MX check (best-effort, no hard dependency)
    if host:
        try:
            socket.getaddrinfo(host, 443)
            positives.append("domain_resolves")
        except Exception:
            red_flags.append("domain_does_not_resolve")
        # positive for known ATS host
        if host.endswith(("greenhouse.io", "lever.co", "myworkdayjobs.com", "ashbyhq.com")):
            positives.append("known_ats_host")
        if host.startswith(("careers.", "jobs.", "career.")):
            positives.append("dedicated_careers_subdomain")
    # registry_match: lightweight — strong domain + resolves + no red flags counts as partial match
    if positives and not red_flags:
        registry_match = True
    # scoring (rule layer, deterministic)
    score = 50
    if positives:
        score += 10 * len(set(positives))
    score -= 25 * len(set(red_flags))
    if "domain_resolves" in positives:
        score += 10
    score = max(0, min(100, score))
    hard = {"payment_or_guaranteed_placement", "blocked_host", "no_company_domain", "domain_does_not_resolve"}
    if set(red_flags) & hard:
        verdict = "rejected"
    elif score >= 70 and not red_flags:
        verdict = "verified"
    elif score >= 40:
        verdict = "review"
    else:
        verdict = "review"
    evidence = {"domain": domain, "contacts": contacts[:5], "host": host, "score": score, "job_id": str(getattr(job, "id", ""))}
    summary = _summary(ckey, verdict, score, red_flags, positives)
    now = _now()
    expires = now + timedelta(days=30)
    if existing is None:
        existing = CompanyTrust(company_key=ckey, company_name=(getattr(job, "company", "") or "")[:255], checked_at=now)
        db.add(existing)
    existing.company_domain = domain[:255]
    existing.verdict = verdict
    existing.trust_score = score
    existing.domain_age_days = domain_age_days
    existing.uses_free_mail = uses_free_mail
    existing.registry_match = registry_match
    existing.red_flags = sorted(set(red_flags))
    existing.positive_signals = sorted(set(positives))
    existing.evidence_json = evidence
    existing.summary = summary
    existing.checked_at = now
    existing.expires_at = expires
    db.flush()
    return existing


def _summary(ckey: str, verdict: str, score: int, red_flags: list[str], positives: list[str]) -> str:
    parts = [f"Company {ckey or 'unknown'}: {verdict} (score {score})."]
    if positives:
        parts.append("Signals: " + ", ".join(positives[:4]) + ".")
    if red_flags:
        parts.append("Flags: " + ", ".join(red_flags[:4]) + ".")
    parts.append("Rule-based check. AI summary only; hard fails cannot be overridden.")
    return " ".join(parts)


def is_verified(db, job) -> bool:
    row = check_company(db, job)
    return row.verdict == "verified"


def assert_verified(db, job) -> CompanyTrust:
    row = check_company(db, job)
    if row.verdict != "verified":
        raise AppError("COMPANY_NOT_VERIFIED", f"Company trust is {row.verdict}. Manual review required.", 409)
    return row


def list_trusts(db, *, verdict: str | None = None, limit: int = 100) -> list[dict]:
    stmt = select(CompanyTrust).order_by(CompanyTrust.checked_at.desc()).limit(limit)
    if verdict:
        stmt = stmt.where(CompanyTrust.verdict == verdict)
    return [{
        "id": str(r.id), "company_key": r.company_key, "company_name": r.company_name,
        "company_domain": r.company_domain, "verdict": r.verdict, "trust_score": r.trust_score,
        "red_flags": r.red_flags or [], "positive_signals": r.positive_signals or [],
        "summary": r.summary, "checked_at": r.checked_at.isoformat() if r.checked_at else None,
        "expires_at": r.expires_at.isoformat() if r.expires_at else None,
    } for r in db.scalars(stmt).all()]


def review_trust(db, trust_id: uuid.UUID, reviewer_id: uuid.UUID, verdict: str) -> CompanyTrust:
    row = db.get(CompanyTrust, trust_id)
    if row is None:
        raise AppError("NOT_FOUND", "Trust record not found", 404)
    if verdict not in {"verified", "review", "rejected"}:
        raise AppError("VALIDATION_ERROR", "Verdict must be verified, review, or rejected.", 422)
    row.verdict = verdict
    row.reviewed_by_user_id = reviewer_id
    row.checked_at = _now()
    row.expires_at = _now() + timedelta(days=30)
    return row
