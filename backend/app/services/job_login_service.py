"""Candidate job-site logins. Passwords are stored encrypted and are never returned by any API.

The candidate sees the user name they saved. The assigned agent only sees whether a login is added.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import JobSiteLogin, JobSource, User
from backend.app.services.platform_settings_service import encrypt_secret
from backend.app.services.staff_service import assert_candidate_assignment

# Legacy login keys saved before the admin job-source list: map them to the current source key.
ALIASES = {"indeed": "indeed-india"}
REVERSE_ALIASES = {v: k for k, v in ALIASES.items()}
MAX_CUSTOM = 20


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]


def _approved_sites(db: Session) -> list[tuple[str, str]]:
    """Every admin-approved and enabled job source, in name order."""
    from backend.app.services import job_discovery

    job_discovery.ensure_builtin_sources(db)
    rows = db.scalars(
        select(JobSource).where(
            JobSource.authorization_status == "approved",
            JobSource.enabled.is_(True),
        ).order_by(JobSource.name)
    ).all()
    return [(row.key, row.name or row.key) for row in rows]


def _all_source_keys(db: Session) -> set[str]:
    from backend.app.services import job_discovery

    job_discovery.ensure_builtin_sources(db)
    return set(db.scalars(select(JobSource.key)).all())


def _rows(db: Session, user_id: uuid.UUID) -> dict[str, JobSiteLogin]:
    return {row.site_key: row for row in db.scalars(select(JobSiteLogin).where(JobSiteLogin.user_id == user_id))}


# Where an agent creates the candidate's account. Sources not listed open their home page instead.
SIGNUP_URLS = {
    "naukri": "https://www.naukri.com/registration/createAccount",
    "linkedin": "https://www.linkedin.com/signup",
    "indeed-india": "https://secure.indeed.com/auth?hl=en_IN",
    "foundit": "https://www.foundit.in/seeker/registration",
    "shine": "https://www.shine.com/registration/",
    "timesjobs": "https://www.timesjobs.com/candidate/register.html",
    "internshala": "https://internshala.com/registration/student",
    "unstop": "https://unstop.com/auth/signup",
    "instahyre": "https://www.instahyre.com/candidate/signup/",
    "cutshort": "https://cutshort.io/signup",
    "wellfound": "https://wellfound.com/signup",
    "facebook-jobs": "https://www.facebook.com/r.php",
    "placementindia": "https://www.placementindia.com/job-seekers/register.php",
    "hirist": "https://www.hirist.tech/signup",
    "iimjobs": "https://www.iimjobs.com/register",
    "freshersworld": "https://www.freshersworld.com/register",
    "freshersnow": "https://www.freshersnow.com/",
    "geeksforgeeks-jobs": "https://www.geeksforgeeks.org/",
    "uplers": "https://www.uplers.com/",
    "naukri-campus": "https://www.naukri.com/campus/",
    "careerjet-india": "https://www.careerjet.co.in/",
    "jooble-india": "https://in.jooble.org/",
    "jora-india": "https://in.jora.com/",
    "talent": "https://in.talent.com/",
}

# Empty: full unattended signup is offered for every SIGNUP_URLS key (captcha/OTP still pause honestly).
ASSISTED_ONLY_SIGNUP: frozenset[str] = frozenset()


def _home_url(site_key: str) -> str:
    from backend.app.services import job_discovery

    return job_discovery.MANUAL_JOB_SOURCE_MAP.get(site_key, ("", ""))[1]


def _instructions_map(db: Session) -> dict[str, dict]:
    from backend.app.services import job_discovery, job_source_instructions

    job_discovery.ensure_builtin_sources(db)
    out: dict[str, dict] = {}
    for source in db.scalars(select(JobSource)).all():
        out[source.key] = job_source_instructions.public_instructions(source)
    return out


def _site_urls_map(db: Session) -> dict[str, dict[str, str]]:
    """Website + career page for staff/agent login UIs (never exposed to candidates/institutes)."""
    from backend.app.services import job_discovery

    job_discovery.ensure_builtin_sources(db)
    out: dict[str, dict[str, str]] = {}
    for source in db.scalars(select(JobSource)).all():
        kind = job_discovery.source_kind(source)
        if kind == "company_career":
            site = job_discovery.website_url(source)
            career = job_discovery.career_page_url(source)
        else:
            site = job_discovery.clean_http_url(source.authorized_url or "") or _home_url(source.key)
            career = ""
        out[source.key] = {"website_url": site or "", "career_page_url": career or ""}
    return out


def _view(
    site_key: str,
    site_name: str,
    row: JobSiteLogin | None,
    *,
    include_username: bool,
    include_site_urls: bool,
    custom: bool,
    instructions: dict | None = None,
    site_urls: dict[str, str] | None = None,
) -> dict:
    from backend.app.services import job_source_instructions

    home = "" if custom else _home_url(site_key)
    test_status = (row.test_status or "untested") if row is not None else ""
    tip = None if custom else instructions
    registration_required = (
        False if custom else job_source_instructions.registration_required_from_instructions(tip)
    )
    # Board auto-signup is only offered for portals with a known signup page.
    auto_signup_supported = (not custom) and registration_required and site_key in SIGNUP_URLS and site_key not in ASSISTED_ONLY_SIGNUP
    # No-registration sources skip account vault: apply path opens the job link, builds resume, answers questions, submits.
    ready_to_apply = (not registration_required) or (test_status == "connected")
    data = {
        "site_key": site_key,
        "site_name": site_name,
        "custom": custom,
        "added": row is not None,
        "updated_at": row.updated_at if row is not None else None,
        # Searching reads public listings, so every approved source is ready to search without a login.
        "ready_for_search": not custom,
        "signup_url": "" if custom else SIGNUP_URLS.get(site_key, home),
        "signup_exact": site_key in SIGNUP_URLS,
        "added_by": (row.added_by or "candidate") if row is not None else "",
        "test_status": test_status,
        "test_error": (row.test_error or "") if row is not None else "",
        "tested_at": row.tested_at if row is not None else None,
        "ready_to_apply": ready_to_apply,
        "apply_instructions": tip,
        "registration_required": registration_required,
        "registration_category": "required" if registration_required else "not_required",
        "auto_signup_supported": auto_signup_supported,
        "auto_signup_assisted_only": (not custom) and site_key in ASSISTED_ONLY_SIGNUP,
    }
    if include_username:
        data["username"] = row.username if row is not None else ""
    # Staff/agent only — omit keys entirely for candidate/institute responses.
    if include_site_urls and not custom:
        urls = site_urls or {}
        data["website_url"] = str(urls.get("website_url") or home or "")
        data["career_page_url"] = str(urls.get("career_page_url") or "")
    return data


def _list(
    db: Session,
    user_id: uuid.UUID,
    *,
    include_username: bool,
    include_site_urls: bool = False,
) -> list[dict]:
    from backend.app.services import job_source_instructions

    rows = _rows(db, user_id)
    approved = _approved_sites(db)
    approved_keys = {key for key, _name in approved}
    all_keys = _all_source_keys(db)
    guide = _instructions_map(db)
    urls_map = _site_urls_map(db) if include_site_urls else {}
    consumed: set[str] = set()
    items = []
    for key, name in approved:
        row = rows.get(key)
        legacy = REVERSE_ALIASES.get(key)
        if row is None and legacy and legacy in rows:
            row = rows[legacy]
            consumed.add(legacy)
        if row is not None:
            consumed.add(key)
        tip = guide.get(key) or job_source_instructions.default_for_key(key)
        items.append(_view(
            key, name, row,
            include_username=include_username,
            include_site_urls=include_site_urls,
            custom=False,
            instructions=tip,
            site_urls=urls_map.get(key),
        ))
    for key, row in sorted(rows.items(), key=lambda pair: pair[1].created_at):
        if key in approved_keys or key in consumed:
            continue
        custom = key not in all_keys
        tip = None if custom else (guide.get(key) or job_source_instructions.default_for_key(key))
        items.append(_view(
            key, row.site_name, row,
            include_username=include_username,
            include_site_urls=include_site_urls,
            custom=custom,
            instructions=tip,
            site_urls=urls_map.get(key),
        ))
    return items


def get_plain_credentials(db: Session, user_id: uuid.UUID, site_key: str) -> dict[str, str] | None:
    """Decrypt stored board login for server-side apply sessions."""
    from backend.app.services.platform_settings_service import decrypt_secret

    key = ALIASES.get((site_key or "").strip().lower(), (site_key or "").strip().lower())
    row = _rows(db, user_id).get(key) or _rows(db, user_id).get(REVERSE_ALIASES.get(key, ""))
    if row is None or not row.password_ciphertext:
        return None
    try:
        password = decrypt_secret(row.password_ciphertext)
    except Exception:
        return None
    return {"username": row.username or "", "password": password or "", "site_key": row.site_key}


def list_for_candidate(db: Session, user: User) -> list[dict]:
    return _list(db, user.id, include_username=True, include_site_urls=False)


def list_for_agent(db: Session, agent: User, candidate_id: uuid.UUID) -> list[dict]:
    assert_candidate_assignment(db, agent.id, candidate_id)
    items = _list(db, candidate_id, include_username=False, include_site_urls=True)
    from backend.app.services import job_signup_service

    return job_signup_service.attach_jobs_to_logins(db, candidate_id, items)


def save(db: Session, user: User, *, site_key: str, site_name: str, username: str, password: str) -> list[dict]:
    _save(db, user.id, site_key=site_key, site_name=site_name, username=username, password=password, added_by="candidate")
    return list_for_candidate(db, user)


def save_for_agent(
    db: Session, agent: User, candidate_id: uuid.UUID, *, site_key: str, username: str, password: str,
) -> list[dict]:
    """The agent created the account for the candidate and stores its login. Only approved sources are accepted."""
    assert_candidate_assignment(db, agent.id, candidate_id)
    key = ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    if key not in dict(_approved_sites(db)):
        raise AppError("VALIDATION_ERROR", "Choose one of the approved job sources.", 422)
    _save(db, candidate_id, site_key=key, site_name="", username=username, password=password, added_by="agent")
    return _list(db, candidate_id, include_username=False, include_site_urls=True)


def _row_for_agent(db: Session, agent: User, candidate_id: uuid.UUID, site_key: str) -> JobSiteLogin:
    assert_candidate_assignment(db, agent.id, candidate_id)
    key = ALIASES.get(site_key.strip().lower(), site_key.strip().lower())
    row = _rows(db, candidate_id).get(key) or _rows(db, candidate_id).get(REVERSE_ALIASES.get(key, ""))
    if row is None:
        raise AppError("NOT_FOUND", "Add this site's login first.", 404)
    return row


def test_login(db: Session, agent: User, candidate_id: uuid.UUID, site_key: str) -> list[dict]:
    """Sign in once with the stored login. Connected means the site accepted it, so the site is ready to apply on."""
    from backend.app.services import job_login_test_service
    from backend.app.services.platform_settings_service import decrypt_secret

    row = _row_for_agent(db, agent, candidate_id, site_key)
    url = job_login_test_service.login_url_for(row.site_key, _home_url(row.site_key))
    status, message = job_login_test_service.sign_in(url, row.username, decrypt_secret(row.password_ciphertext))
    row.test_status, row.test_error, row.tested_at = status, "" if status == "connected" else message[:255], datetime.now(timezone.utc)
    db.commit()
    return _list(db, candidate_id, include_username=False, include_site_urls=True)


def set_connected(db: Session, agent: User, candidate_id: uuid.UUID, site_key: str, connected: bool) -> list[dict]:
    """The agent signed in by hand (a captcha or code blocked the automatic test) and confirms the result."""
    row = _row_for_agent(db, agent, candidate_id, site_key)
    row.test_status = "connected" if connected else "failed"
    row.test_error = "" if connected else "Marked as not working by the agent."
    row.tested_at = datetime.now(timezone.utc)
    db.commit()
    return _list(db, candidate_id, include_username=False, include_site_urls=True)


def _save(
    db: Session, user_id: uuid.UUID, *, site_key: str, site_name: str, username: str, password: str, added_by: str,
) -> None:
    key = site_key.strip().lower()
    key = ALIASES.get(key, key)
    name = site_name.strip()
    login = username.strip()
    if not login:
        raise AppError("VALIDATION_ERROR", "Enter the user name or email you sign in with.", 422)
    approved = dict(_approved_sites(db))
    if key == "custom" or key not in approved:
        if not name:
            raise AppError("VALIDATION_ERROR", "Enter the name of the site.", 422)
        key = _slug(name)
        if not key:
            raise AppError("VALIDATION_ERROR", "Enter a valid site name.", 422)
        if key in approved:
            name = approved[key]
        elif not key.startswith("custom-"):
            key = f"custom-{key}"[:48]
    else:
        name = approved[key]
    rows = _rows(db, user_id)
    row = rows.get(key)
    if row is None:
        if not password:
            raise AppError("VALIDATION_ERROR", "Enter the password.", 422)
        if sum(1 for k in rows if k not in approved) >= MAX_CUSTOM and key not in approved:
            raise AppError("LIMIT_REACHED", f"You can add up to {MAX_CUSTOM} other sites.", 409)
        row = JobSiteLogin(user_id=user_id, site_key=key, site_name=name, username=login, password_ciphertext="")
        db.add(row)
    changed = row.username != login or bool(password) or not row.password_ciphertext
    row.username = login
    row.site_name = name
    # An empty password on an existing login keeps the stored one, so the user name can be changed on its own.
    if password:
        row.password_ciphertext = encrypt_secret(password)
    if changed:
        # A different login has not been tested yet, so the site is ready to search but not yet ready to apply on.
        row.added_by = added_by
        row.test_status, row.test_error, row.tested_at = "untested", "", None
    db.commit()


def remove(db: Session, user: User, site_key: str) -> list[dict]:
    row = db.scalar(select(JobSiteLogin).where(JobSiteLogin.user_id == user.id, JobSiteLogin.site_key == site_key))
    if row is None:
        raise AppError("NOT_FOUND", "That login is not saved.", 404)
    db.delete(row)
    db.commit()
    return list_for_candidate(db, user)
