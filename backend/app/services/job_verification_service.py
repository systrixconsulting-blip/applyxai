"""Strict check of a job posting and its company: genuine (green), doubt (yellow) or scam (red).

Rules decide, not a model. A scam posting is blocked from every apply path and nobody can override it.
A doubtful one waits for the agent: approve it and the resume is prepared and sent, reject it and it stays blocked.
A genuine one is prepared and applied automatically when it matches well enough.
"""

from __future__ import annotations

import hashlib
import re
import socket
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from urllib.parse import urlparse

from sqlalchemy import select

from backend.app.core.errors import AppError
from backend.app.models import CompanyTrust, Job, JobVerification
from backend.app.services.company_trust_service import FREE_MAIL, PAYMENT_PATTERNS, VAGUE_PATTERNS
from backend.app.services.job_discovery import company_key

AUTO_APPLY_MIN_SCORE = 70
RECHECK_AFTER = timedelta(days=14)
DNS_TIMEOUT_SEC = 3.0

# Hosts that belong to a job board or social site, never to the employer itself.
BOARD_HOSTS = (
    "linkedin.com", "naukri.com", "internshala.com", "cutshort.io", "wellfound.com", "shine.com", "timesjobs.com",
    "freshersworld.com", "placementindia.com", "jobiba.com", "jora.com", "jobcenter.in", "hirastra.com",
    "facebook.com", "indeed.com", "glassdoor.com", "foundit.in", "monster.com", "aicte-india.org", "telegram.org",
    "t.me", "whatsapp.com", "instagram.com", "twitter.com", "x.com",
)
# Boards that screen employers before a posting goes live. A posting from them earns a little trust, never enough alone.
VETTED_PLATFORMS = {
    "linkedin", "naukri", "internshala", "cutshort", "wellfound", "aicte-internship", "shine", "timesjobs",
    "freshersworld", "indeed", "foundit",
}
ATS_HOSTS = (
    "greenhouse.io", "lever.co", "myworkdayjobs.com", "ashbyhq.com", "smartrecruiters.com", "workable.com",
    "icims.com", "zohorecruit.com", "bamboohr.com", "recruitee.com",
)
SHORTENERS = ("bit.ly", "tinyurl.com", "cutt.ly", "rb.gy", "t.co", "goo.gl", "is.gd", "shorturl.at")
GENERIC_COMPANIES = {"", "confidential", "hiring", "company", "company name", "n/a", "na", "undisclosed", "anonymous", "private"}

_MONEY_ASKS = [re.compile(p, re.I) for p in [
    r"security deposit", r"refundable (deposit|amount|fee)", r"training fee", r"kit (fee|charges)", r"joining fee",
    r"(pay|send|transfer)\s.{0,30}(money|amount|fee|charges)", r"pay (a |the )?fee", r"registration (amount|charges)",
]]
_UNREALISTIC = [re.compile(p, re.I) for p in [
    r"earn\s+(up to\s+)?(₹|rs\.?|inr)?\s*\d[\d,]*\s*(/|per)\s*(day|week)", r"100\s*%\s*(job\s*)?guarantee",
    r"no (interview|experience)\b.{0,40}(high|huge|lakh)", r"(typing|data entry) job.{0,60}(earn|income)",
]]
_SENSITIVE = [re.compile(p, re.I) for p in [
    r"(aadhaar|aadhar|pan card|bank (account|details)|\botp\b|\bcvv\b|passport copy).{0,40}(send|share|submit|required|mandatory)",
    r"(send|share|submit|provide).{0,40}(aadhaar|aadhar|pan card|bank (account|details)|\botp\b|\bcvv\b)",
]]
_CRYPTO = re.compile(r"gift card|bitcoin|crypto wallet|western union|usdt", re.I)
_MESSAGING_ONLY = re.compile(r"(whats\s?app|telegram)[^.\n]{0,40}\+?\d[\d\s-]{8,}", re.I)
_URGENT = re.compile(r"!!!|urgent(ly)? (hiring|requirement)|limited seats|hurry up", re.I)

LABELS = {
    # scam
    "asks_for_payment": "Asks the applicant to pay money or promises a guaranteed placement",
    "unrealistic_offer": "Promises unrealistic pay or a job with no interview or experience",
    "asks_for_sensitive_details": "Asks for bank, ID or OTP details at the application stage",
    "crypto_or_gift_cards": "Mentions gift cards, crypto or money transfer services",
    "company_blocked_by_admin": "An admin has already marked this company as untrustworthy",
    "several_warning_signs": "Several warning signs together",
    # doubt
    "free_mail_contact": "Only a free personal email (Gmail, Yahoo...) is given as contact",
    "contact_domain_mismatch": "Contact email does not match the company's own website",
    "employer_site_not_resolving": "The company website does not open",
    "company_name_missing": "The company name is missing or generic",
    "messaging_app_contact": "Applicants are told to contact a WhatsApp or Telegram number",
    "shortened_link": "Application link is a shortened URL that hides the real site",
    "urgent_language": "Pushy, urgent hiring language",
    # positive
    "named_company": "A real company name is given",
    "vetted_job_board": "Listed on a job board that screens employers",
    "full_job_description": "Full job description with role and location",
    "salary_stated": "Salary is stated and sensible",
    "skills_listed": "Required skills are listed",
    "employer_site_resolves": "The company's own website opens and matches the job",
    "trusted_hiring_system": "Applications go through a known hiring system",
    "careers_subdomain": "Dedicated careers page",
    "contact_matches_company": "Contact email belongs to the company's own domain",
    "admin_verified_company": "An admin has already verified this company",
    "local_test_destination": "Local test destination",
    # AI company review
    "ai_flagged_scam": "AI review found strong signs of a scam or an impersonated company",
    "ai_doubts_company": "AI review raised concerns about this company",
    "ai_domain_mismatch": "Contact email is not on the company's real website (AI review)",
    "ai_verified_company": "AI review recognised the company as an established employer",
}
# AI only counts as proof of a scam when it is this sure and names concrete red flags.
AI_SCAM_CONFIDENCE = 80
AI_GENUINE_CONFIDENCE = 70
# Annoying but common in honest postings: these only count towards a scam verdict when piled up.
WEAK_FLAGS = {"company_name_missing", "urgent_language", "ai_doubts_company"}
HARD_FLAGS = {
    "asks_for_payment", "unrealistic_offer", "asks_for_sensitive_details", "crypto_or_gift_cards", "company_blocked_by_admin",
    "ai_flagged_scam",
}
_LOOKUP = object()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _host(url: str) -> str:
    return (urlparse(url or "").hostname or "").lower().strip(".")


def _on(host: str, suffixes) -> bool:
    return any(host == s or host.endswith("." + s) for s in suffixes)


def employer_host(job: Job) -> str:
    """The employer's own host, or '' when the job only points at a job board or social site."""
    for url in (job.employer_website, job.application_url):
        host = _host(url)
        if host and not _on(host, BOARD_HOSTS) and not _on(host, SHORTENERS) and not host.endswith(".applyxai.test"):
            if job.platform and job.platform.lower() in host.split(".")[:-1]:
                continue
            return host
    return ""


@lru_cache(maxsize=2048)
def _resolves(host: str) -> bool:
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        future = pool.submit(socket.getaddrinfo, host, 443)
        future.result(timeout=DNS_TIMEOUT_SEC)
        return True
    except (FutureTimeout, OSError, UnicodeError):
        return False
    finally:
        pool.shutdown(wait=False)


def prefetch_dns(hosts: set[str]) -> None:
    """Resolve many hosts in parallel so a page of jobs does not wait on them one by one."""
    todo = [h for h in hosts if h]
    if not todo:
        return
    with ThreadPoolExecutor(max_workers=min(8, len(todo))) as pool:
        list(pool.map(_resolves, todo))


def _contact_domains(job: Job) -> list[str]:
    domains: list[str] = []
    contacts = job.published_contacts if isinstance(job.published_contacts, list) else []
    for c in contacts:
        if isinstance(c, dict):
            email = str(c.get("email") or c.get("value") or "")
            if "@" in email:
                domains.append(email.split("@")[-1].lower())
    for m in re.findall(r"[\w\.\-]+@([\w\.\-]+\.[a-z]{2,})", (job.description or "")[:8000], re.I):
        domains.append(m.lower())
    return domains


def fingerprint(job: Job) -> str:
    raw = "|".join(str(p) for p in (
        job.company, job.title, len(job.description or ""), len(job.responsibilities or ""), job.application_url,
        job.employer_website, job.jd_status, job.salary_min, job.salary_max, job.published_contacts,
    ))
    return hashlib.sha1(raw.encode("utf-8", "ignore")).hexdigest()


def _fresh_review(db, job: Job):
    from backend.app.services import company_ai_service as ai

    key = ai.key_for(job)
    return ai.fresh_reviews(db, [key]).get(key) if key else None


def assess(db, job: Job, review=_LOOKUP) -> dict:
    """Rule check plus whatever the AI company review found. Returns verdict, score and the flag/signal codes behind it."""
    if review is _LOOKUP:
        review = _fresh_review(db, job)
    flags: list[str] = []
    signals: list[str] = []
    if any(_host(u).endswith(".applyxai.test") for u in (job.application_url, job.employer_website, job.job_url)):
        return {"verdict": "genuine", "score": 100, "flags": [], "signals": ["local_test_destination"]}
    text = " ".join([job.title or "", job.description or "", job.responsibilities or ""])
    body = (job.description or "") + " " + (job.responsibilities or "")

    # --- hard scam signs
    if any(p.search(text) for p in PAYMENT_PATTERNS) or any(p.search(text) for p in _MONEY_ASKS):
        flags.append("asks_for_payment")
    if any(p.search(text) for p in VAGUE_PATTERNS) or any(p.search(text) for p in _UNREALISTIC):
        flags.append("unrealistic_offer")
    if any(p.search(text) for p in _SENSITIVE):
        flags.append("asks_for_sensitive_details")
    if _CRYPTO.search(text):
        flags.append("crypto_or_gift_cards")
    ckey = (job.company_key or company_key(job.company or "")).strip()
    trust = db.scalar(select(CompanyTrust).where(CompanyTrust.company_key == ckey)) if ckey else None
    admin_reviewed = trust is not None and trust.reviewed_by_user_id is not None
    if admin_reviewed and trust.verdict == "rejected":
        flags.append("company_blocked_by_admin")

    # --- soft warning signs
    name = (job.company or "").strip()
    from backend.app.services.company_ai_service import plausible_employer

    named = plausible_employer(name)
    if not named:
        flags.append("company_name_missing")
    employer = employer_host(job)
    contacts = _contact_domains(job)
    if contacts and all(d in FREE_MAIL for d in contacts):
        flags.append("free_mail_contact")
    elif contacts and employer and not any(c.endswith(employer) or employer.endswith(c) or employer.endswith("." + c) for c in contacts):
        if not all(d in FREE_MAIL for d in contacts):
            flags.append("contact_domain_mismatch")
    if _MESSAGING_ONLY.search(body) and not [d for d in contacts if d not in FREE_MAIL]:
        flags.append("messaging_app_contact")
    if _on(_host(job.application_url), SHORTENERS):
        flags.append("shortened_link")
    if _URGENT.search(text):
        flags.append("urgent_language")
    if employer and not _resolves(employer):
        flags.append("employer_site_not_resolving")

    # --- positive evidence
    score = 0
    if named:
        signals.append("named_company"); score += 25
    if (job.platform or "").lower() in VETTED_PLATFORMS:
        signals.append("vetted_job_board"); score += 20
    if len(body.strip()) >= 200 and job.title and (job.location or job.city or job.work_setting):
        signals.append("full_job_description"); score += 25
    if (job.salary_min or job.salary_max) and (not (job.salary_min and job.salary_max) or job.salary_max >= job.salary_min):
        signals.append("salary_stated"); score += 10
    if job.required_skills:
        signals.append("skills_listed"); score += 5
    if employer and "employer_site_not_resolving" not in flags:
        if _on(employer, ATS_HOSTS):
            signals.append("trusted_hiring_system"); score += 20
        else:
            signals.append("employer_site_resolves"); score += 30
        if employer.startswith(("careers.", "jobs.", "career.")):
            signals.append("careers_subdomain"); score += 5
        if any(c.endswith(employer) or employer.endswith(c) for c in contacts):
            signals.append("contact_matches_company"); score += 15
    if admin_reviewed and trust.verdict == "verified":
        signals.append("admin_verified_company"); score += 40

    # --- AI company review: evidence only. It can vouch for an established employer, never clear a rule-based scam.
    if review is not None and named:
        if review.verdict == "scam" and review.confidence >= AI_SCAM_CONFIDENCE and review.red_flags:
            flags.append("ai_flagged_scam")
        elif review.verdict != "genuine" and review.red_flags:
            flags.append("ai_doubts_company")
        elif review.verdict == "genuine" and review.recognised and review.confidence >= AI_GENUINE_CONFIDENCE and review.legitimacy >= 70:
            official = [d.lower() for d in (review.official_domains or [])]
            outside = [d for d in contacts if d not in FREE_MAIL and not any(d == o or d.endswith("." + o) for o in official)]
            if official and outside and "contact_domain_mismatch" not in flags:
                flags.append("ai_domain_mismatch")
            elif not (admin_reviewed and trust.verdict == "rejected"):
                signals.append("ai_verified_company"); score += 45

    soft = [f for f in flags if f not in HARD_FLAGS]
    score = max(0, min(100, score - 15 * len(soft)))
    if set(flags) & HARD_FLAGS:
        verdict = "scam"
    elif len([f for f in soft if f not in WEAK_FLAGS]) >= 2 or len(soft) >= 3:
        verdict = "scam"
        flags.append("several_warning_signs")
    elif not flags and score >= AUTO_APPLY_MIN_SCORE:
        verdict = "genuine"
    else:
        verdict = "doubt"
    return {"verdict": verdict, "score": score, "flags": sorted(set(flags)), "signals": sorted(set(signals))}


def _summary(result: dict, job: Job) -> str:
    verdict = result["verdict"]
    who = (job.company or "This company").strip() or "This company"
    if verdict == "scam":
        why = "; ".join(LABELS[f] for f in result["flags"] if f in HARD_FLAGS) or "; ".join(LABELS[f] for f in result["flags"] if f != "several_warning_signs")
        return f"Looks like a scam. {why}. Blocked from applying."
    if verdict == "genuine":
        return f"{who} and this opening check out (score {result['score']}). " + "; ".join(LABELS[s] for s in result["signals"][:4]) + "."
    if result["flags"]:
        return "Some things need a human look: " + "; ".join(LABELS[f] for f in result["flags"][:3]) + "."
    return f"Not enough proof yet that {who} is real (score {result['score']}). The agent decides before anything is sent."


def verify_job(db, job: Job, *, force: bool = False, ai: bool = False, refresh_ai: bool = False, review=_LOOKUP) -> JobVerification:
    """Check one job. ai=True asks the AI about the company first when it has no review yet (refresh_ai: asks again)."""
    from backend.app.services import company_ai_service

    if ai and company_ai_service.reviewable(job):
        reviews, _new = company_ai_service.review_companies(db, [job], max_new=1, force=refresh_ai)
        review = reviews.get(company_ai_service.key_for(job))
    elif review is _LOOKUP:
        review = _fresh_review(db, job)
    row = db.scalar(select(JobVerification).where(JobVerification.job_id == job.id))
    fp = fingerprint(job)
    reviewed_at = _aware(review.checked_at) if review is not None else None
    if (
        row is not None and not force and row.fingerprint == fp and row.checked_at
        and _aware(row.checked_at) > _now() - RECHECK_AFTER
        and (_aware(row.ai_review_at) if row.ai_review_at else None) == reviewed_at
    ):
        return row
    result = assess(db, job, review)
    if row is None:
        row = JobVerification(job_id=job.id)
        db.add(row)
    row.verdict = result["verdict"]
    row.score = result["score"]
    row.red_flags = result["flags"]
    row.positive_signals = result["signals"]
    row.summary = _summary(result, job)
    row.fingerprint = fp
    row.checked_at = _now()
    row.ai_review_at = reviewed_at
    row.ai_summary = review.summary if review is not None else ""
    row.ai_confidence = review.confidence if review is not None else None
    row.ai_company_type = review.company_type if review is not None else ""
    db.flush()
    return row


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def view(row: JobVerification | None) -> dict:
    if row is None:
        return {"verdict": "unchecked", "status": "unchecked", "label": "Not checked", "tone": "slate", "score": None,
                "flags": [], "signals": [], "summary": "", "decision": "", "decision_note": "", "decided_at": None,
                "checked_at": None, "can_apply": False, "needs_approval": False, "blocked": False,
                "ai": {"checked": False, "summary": "", "confidence": None, "company_type": ""}}
    decision = row.decision or ""
    if row.verdict == "scam":
        status, label, tone = "scam", "Scam — blocked", "red"
    elif decision == "rejected":
        status, label, tone = "rejected", "Rejected by agent", "red"
    elif row.verdict == "genuine":
        status, label, tone = "genuine", "Genuine", "green"
    elif decision == "approved":
        status, label, tone = "approved", "Doubt — agent approved", "amber"
    else:
        status, label, tone = "doubt", "Doubt — needs approval", "amber"
    can_apply = status in {"genuine", "approved"}
    return {
        "verdict": row.verdict, "status": status, "label": label, "tone": tone, "score": row.score,
        "flags": [{"code": f, "label": LABELS.get(f, f)} for f in (row.red_flags or [])],
        "signals": [{"code": s, "label": LABELS.get(s, s)} for s in (row.positive_signals or [])],
        "summary": row.summary, "decision": decision, "decision_note": row.decision_note,
        "decided_at": row.decided_at.isoformat() if row.decided_at else None,
        "checked_at": row.checked_at.isoformat() if row.checked_at else None,
        "can_apply": can_apply, "needs_approval": status == "doubt", "blocked": status in {"scam", "rejected"},
        "ai": {"checked": row.ai_review_at is not None, "summary": row.ai_summary or "", "confidence": row.ai_confidence,
               "company_type": row.ai_company_type or ""},
    }


def views_for(db, jobs: list[Job], *, ai_new: int = 0) -> dict[uuid.UUID, dict]:
    """Verification view for each job. Jobs never checked (or changed since) are checked now.

    ai_new > 0 also asks the AI about up to that many companies that have no review yet; every other job of those
    companies is re-checked with the answer, so the whole list moves together.
    """
    from backend.app.services import company_ai_service as company_ai

    if not jobs:
        return {}
    prefetch_dns({employer_host(j) for j in jobs})
    if ai_new > 0:
        _reviews, fresh = company_ai.review_companies(db, jobs, max_new=ai_new)
        if fresh:
            apply_company_reviews(db, fresh)
    reviews = company_ai.fresh_reviews(db, {company_ai.key_for(j) for j in jobs})
    rows = {r.job_id: r for r in db.scalars(select(JobVerification).where(JobVerification.job_id.in_([j.id for j in jobs])))}
    out: dict[uuid.UUID, dict] = {}
    changed = False
    for job in jobs:
        before = rows.get(job.id)
        stamp = before.checked_at if before is not None else None
        row = verify_job(db, job, review=reviews.get(company_ai.key_for(job)))
        changed = changed or before is None or row.checked_at != stamp
        out[job.id] = view(row)
    if changed:
        db.commit()
    return out


def apply_company_reviews(db, company_keys: set[str], limit: int = 2000) -> int:
    """A company just got an AI review: re-check every job it posted so lists and counts agree."""
    from backend.app.services import company_ai_service as company_ai

    # The review key comes from the company name (company_ai_service.key_for), not from the stored company_key,
    # which is blank or spelled differently on some rows.
    candidates = db.scalars(select(Job).where(Job.canonical_job_id.is_(None), Job.company != "").limit(limit * 5))
    jobs = [j for j in candidates if company_ai.key_for(j) in company_keys][:limit]
    if not jobs:
        return 0
    prefetch_dns({employer_host(j) for j in jobs})
    reviews = company_ai.fresh_reviews(db, company_keys)
    for job in jobs:
        verify_job(db, job, review=reviews.get(company_ai.key_for(job)))
    db.commit()
    return len(jobs)


def status_expression():
    """SQL twin of view(): blocked (scam or agent-rejected), genuine, or doubt. Unchecked jobs count as doubt."""
    from sqlalchemy import case

    return case(
        (JobVerification.verdict == "scam", "blocked"),
        (JobVerification.decision == "rejected", "blocked"),
        (JobVerification.verdict == "genuine", "genuine"),
        else_="doubt",
    )


def ensure_checked(db, limit: int = 5000) -> int:
    """Give every job without a verdict one. Only jobs never seen before cost anything."""
    jobs = list(db.scalars(
        select(Job).outerjoin(JobVerification, JobVerification.job_id == Job.id)
        .where(JobVerification.id.is_(None), Job.canonical_job_id.is_(None)).limit(limit)
    ))
    if not jobs:
        return 0
    from backend.app.services import company_ai_service as company_ai

    prefetch_dns({employer_host(j) for j in jobs})
    reviews = company_ai.fresh_reviews(db, {company_ai.key_for(j) for j in jobs})
    for job in jobs:
        verify_job(db, job, review=reviews.get(company_ai.key_for(job)))
    db.commit()
    return len(jobs)


def gate(db, job: Job) -> JobVerification:
    """Raise unless this job may be prepared and applied to. The AI looks at the company first if it has not yet."""
    row = verify_job(db, job, ai=True)
    state = view(row)
    if state["status"] == "scam":
        raise AppError("JOB_BLOCKED_SCAM", "This posting looks like a scam and is blocked from applying.", 409)
    if state["status"] == "rejected":
        raise AppError("JOB_REJECTED_BY_AGENT", "An agent rejected this job. It cannot be applied to.", 409)
    if state["status"] == "doubt":
        raise AppError("JOB_NEEDS_AGENT_APPROVAL", "This job is doubtful. An agent must approve it first.", 409)
    return row


def block_if_scam(db, job: Job) -> None:
    """Used on every apply path: only scam and agent-rejected jobs stop here. Doubt is the agent's call."""
    try:
        row = verify_job(db, job)
    except Exception:  # noqa: BLE001 - a failed check must never stop a normal application
        return
    state = view(row)
    if state["status"] == "scam":
        raise AppError("JOB_BLOCKED_SCAM", "This posting looks like a scam and is blocked from applying.", 409)
    if state["status"] == "rejected":
        raise AppError("JOB_REJECTED_BY_AGENT", "An agent rejected this job. It cannot be applied to.", 409)


def decide(db, staff_id: uuid.UUID, job_id: uuid.UUID, decision: str, note: str = "") -> JobVerification:
    if decision not in {"approved", "rejected"}:
        raise AppError("VALIDATION_ERROR", "Decision must be approved or rejected.", 422)
    job = db.get(Job, job_id)
    if job is None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    row = verify_job(db, job)
    if row.verdict == "scam" and decision == "approved":
        raise AppError("JOB_BLOCKED_SCAM", "A scam posting cannot be approved.", 409)
    row.decision = decision
    row.decision_note = (note or "").strip()[:500]
    row.decided_by_user_id = staff_id
    row.decided_at = _now()
    db.flush()
    return row
