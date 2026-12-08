"""Playwright apply against an approved employer destination (Greenhouse-first).

Opens the job's apply URL, fills fields from the preparation package, uploads the customized resume when a file
input exists, and submits. Captcha / OTP / login walls pause for a person. Nothing stores verification codes.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import Job, Resume, User, UserProfile
from backend.app.models.application_execution import ApplicationDestination, ApplicationExecutionRequest
from backend.app.models.application_preparation import ApplicationPreparation
from backend.app.services.destination_adapters import BLOCKED_HOSTS, MOCK_HOST
from backend.app.services import playwright_runtime as runtime

logger = logging.getLogger("applyxai.browser_apply")

_CHALLENGE = re.compile(
    r"(captcha|verify (that )?you('| a)re (a )?human|one[- ]time (password|code)|\botp\b|"
    r"verification code|security check|two[- ]step|2-step)", re.I,
)
_SUCCESS = re.compile(
    r"(thank you for (your )?appl|application (has been |was )?(received|submitted|sent)|"
    r"we('ve| have) received your (application|resume)|successfully submitted)", re.I,
)
_REJECTED = re.compile(r"(unable to submit|submission failed|error submitting|please try again)", re.I)


@dataclass
class ApplyResult:
    outcome: str  # submitted | paused | failure | uncertain
    intervention_type: str = ""
    confirmation_ref: str = ""
    detail: str = ""
    runtime_name: str = "playwright"
    browser_version: str = ""
    synthetic: bool = False


def _package_fields(db: Session, request: ApplicationExecutionRequest) -> dict:
    preparation = db.get(ApplicationPreparation, request.preparation_id)
    user = db.get(User, request.candidate_user_id)
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == request.candidate_user_id)) if user is not None else None
    # Prefer the preparation answers, then the master profile.
    answers = {item.get("key"): str(item.get("answer") or "") for item in (preparation.answers or [])} if preparation else {}
    first = (user.first_name if user else "") or ""
    last = (user.last_name if user else "") or ""
    full_name = f"{first} {last}".strip()
    email = (user.email if user else "") or ""
    phone = (profile.phone if profile is not None else "") or ""
    phone = answers.get("phone") or answers.get("mobile") or phone
    return {
        "full_name": full_name,
        "first_name": first,
        "last_name": last,
        "email": email,
        "phone": phone,
        "notice_period": answers.get("notice_period") or answers.get("notice_period_days") or "",
        "work_authorization": answers.get("work_authorization") or answers.get("authorized_to_work") or "",
        "availability": answers.get("availability") or answers.get("start_date") or "",
        "answers": answers,
        "resume_id": request.resume_id,
    }


def _resume_path(db: Session, resume_id) -> Path | None:
    if resume_id is None:
        return None
    resume = db.get(Resume, resume_id)
    if resume is None:
        return None
    from backend.app.services import resume_service

    path = resume_service.absolute_path(resume)
    return path if path.is_file() else None


def _fill_inputs(page, fields: dict) -> None:
    mapping = [
        (("name=\"name\"", "id=\"name\"", "autocomplete=\"name\"", "Full name", "Name"), fields["full_name"]),
        (("first_name", "first-name", "First name", "firstname"), fields["first_name"]),
        (("last_name", "last-name", "Last name", "lastname"), fields["last_name"]),
        (("type=\"email\"", "name=\"email\"", "id=\"email\"", "Email"), fields["email"]),
        (("type=\"tel\"", "name=\"phone\"", "id=\"phone\"", "Phone", "Mobile"), fields["phone"]),
    ]
    for selectors, value in mapping:
        if not value:
            continue
        for sel in selectors:
            loc = None
            if sel.startswith("type=") or sel.startswith("name=") or sel.startswith("id=") or sel.startswith("autocomplete="):
                loc = page.locator(f"input[{sel}]").first
            else:
                try:
                    loc = page.get_by_label(sel, exact=False).first
                except Exception:  # noqa: BLE001
                    continue
            try:
                if loc and loc.count() and loc.is_visible():
                    loc.fill(value)
                    break
            except Exception:  # noqa: BLE001
                continue


def _upload_resume(page, path: Path | None) -> None:
    if path is None:
        return
    file_input = page.locator('input[type="file"]').first
    try:
        if file_input.count():
            file_input.set_input_files(str(path))
    except Exception:  # noqa: BLE001
        logger.info("Resume upload field was not usable")


def _click_apply(page) -> None:
    for name in ("Submit application", "Submit Application", "Submit", "Apply", "Send application"):
        btn = page.get_by_role("button", name=re.compile(rf"^\s*{re.escape(name)}\s*$", re.I)).first
        try:
            if btn.count() and btn.is_visible():
                btn.click(timeout=5000)
                return
        except Exception:  # noqa: BLE001
            continue
    page.locator('button[type="submit"], input[type="submit"]').first.click(timeout=5000)


def _open_apply_form(page) -> None:
    if page.locator('input[type="email"], input[name*="email" i], input[type="file"]').count():
        return
    for name in ("Apply", "Apply for this job", "Submit application", "Start application"):
        link = page.get_by_role("link", name=re.compile(rf"{name}", re.I)).first
        try:
            if link.count() and link.is_visible():
                link.click(timeout=5000)
                page.wait_for_timeout(1500)
                return
        except Exception:  # noqa: BLE001
            continue
    btn = page.get_by_role("button", name=re.compile(r"Apply", re.I)).first
    try:
        if btn.count() and btn.is_visible():
            btn.click(timeout=5000)
            page.wait_for_timeout(1500)
    except Exception:  # noqa: BLE001
        pass


def apply(db: Session, request: ApplicationExecutionRequest) -> ApplyResult:
    from backend.app.core.external_actions import assert_destination_submit_allowed

    try:
        assert_destination_submit_allowed()
    except AppError as exc:
        return ApplyResult(outcome="failure", detail=exc.message)
    destination = db.get(ApplicationDestination, request.destination_id)
    job = db.get(Job, request.job_id)
    if destination is None or job is None:
        return ApplyResult(outcome="failure", detail="Job or destination is missing.")
    if destination.host in BLOCKED_HOSTS or destination.host == MOCK_HOST:
        return ApplyResult(outcome="failure", detail="This destination cannot be opened by the live worker.")
    url = (job.application_url or job.job_url or "").strip()
    if not url:
        return ApplyResult(outcome="failure", detail="This job has no apply URL.")
    host = (urlsplit(url).hostname or "").lower()
    dest_host = (destination.host or "").lower()
    # Apply URL must land on the approved destination host (or a subdomain of it).
    if host not in {"127.0.0.1", "localhost"}:
        if host != dest_host and not host.endswith("." + dest_host):
            from backend.app.services.destination_adapters import host_allowed_for_live_apply

            if not (host_allowed_for_live_apply(host) and host_allowed_for_live_apply(dest_host)):
                return ApplyResult(outcome="failure", detail="Apply URL host does not match the approved destination.")
    # Route board-specific engines before the generic ATS filler.
    from backend.app.services.destination_adapters import FACEBOOK_HOSTS, LINKEDIN_HOSTS, NAUKRI_HOSTS

    board_host = host or dest_host
    if any(board_host == h or board_host.endswith("." + h.replace("www.", "")) for h in LINKEDIN_HOSTS):
        from backend.app.services import linkedin_easy_apply_service
        return linkedin_easy_apply_service.apply(db, request, apply_url=url)
    if any(board_host == h or board_host.endswith("." + h.replace("www.", "")) for h in NAUKRI_HOSTS):
        from backend.app.services import naukri_apply_service
        return naukri_apply_service.apply(db, request, apply_url=url)
    if any(board_host == h or board_host.endswith("." + h.replace("www.", "")) for h in FACEBOOK_HOSTS):
        from backend.app.services import facebook_jobs_apply_service
        return facebook_jobs_apply_service.apply(db, request, apply_url=url)
    # Local fixture pages stay on loopback; real ATS hosts go through the allowlist.
    runtime.assert_loopback(url)

    fields = _package_fields(db, request)
    resume_path = _resume_path(db, fields["resume_id"])
    runtime.launch()
    info = runtime.versions()
    runtime.open_context(str(request.id))
    try:
        context = runtime.context_for(str(request.id))
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        page.wait_for_timeout(1200)
        body = ""
        try:
            body = page.inner_text("body", timeout=3000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        if _CHALLENGE.search(body):
            return ApplyResult(
                outcome="paused", intervention_type="captcha", detail="The site asked for a captcha or code.",
                browser_version=info.get("browser", ""),
            )
        _open_apply_form(page)
        page.wait_for_timeout(800)
        try:
            body = page.inner_text("body", timeout=3000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        if _CHALLENGE.search(body) or page.locator('input[type="password"]:visible').count():
            kind = "otp" if re.search(r"\botp\b|verification code", body, re.I) else (
                "identity" if page.locator('input[type="password"]:visible').count() else "captcha"
            )
            return ApplyResult(
                outcome="paused", intervention_type=kind, detail="The apply form needs a person to continue.",
                browser_version=info.get("browser", ""),
            )
        _fill_inputs(page, fields)
        _upload_resume(page, resume_path)
        try:
            _click_apply(page)
        except Exception as exc:  # noqa: BLE001
            logger.info("Submit click failed: %s", type(exc).__name__)
            return ApplyResult(outcome="failure", detail="The submit control was not found.", browser_version=info.get("browser", ""))
        page.wait_for_timeout(3500)
        try:
            body = page.inner_text("body", timeout=4000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        final_url = page.url
        page.close()
        if _CHALLENGE.search(body):
            return ApplyResult(
                outcome="paused", intervention_type="captcha", detail="A challenge appeared after submit.",
                browser_version=info.get("browser", ""),
            )
        if _REJECTED.search(body):
            return ApplyResult(outcome="failure", detail="The site reported a submission error.", browser_version=info.get("browser", ""))
        if _SUCCESS.search(body) or "confirmation" in final_url.lower() or "thanks" in final_url.lower():
            ref = final_url[:240] or f"browser:{request.id.hex[:12]}"
            return ApplyResult(
                outcome="submitted", confirmation_ref=ref, detail="Application submitted.",
                browser_version=info.get("browser", ""),
            )
        return ApplyResult(
            outcome="uncertain", detail="The page did not show a clear confirmation.",
            confirmation_ref=final_url[:240], browser_version=info.get("browser", ""),
        )
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.info("Browser apply failed for %s: %s", request.id, type(exc).__name__)
        return ApplyResult(outcome="failure", detail="The apply page did not respond in time.", browser_version=info.get("browser", ""))
    finally:
        try:
            runtime.close_context(str(request.id))
        except Exception:  # noqa: BLE001
            pass
