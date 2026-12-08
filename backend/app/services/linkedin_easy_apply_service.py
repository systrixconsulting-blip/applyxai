"""Server-side LinkedIn Easy Apply via Playwright (ported from desktop Easy Apply flow).

Captcha / login / challenge walls pause honestly. Requires stored job-site login when the page asks to sign in.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.application_execution import ApplicationExecutionRequest
from backend.app.services import playwright_runtime as runtime
from backend.app.services.browser_apply_service import ApplyResult, _package_fields, _resume_path, _upload_resume

logger = logging.getLogger("applyxai.linkedin_easy_apply")

_EASY = re.compile(r"Easy Apply|Continue applying", re.I)
_SUCCESS = re.compile(r"(application sent|submitted your application|your application was sent)", re.I)
_CHALLENGE = re.compile(r"(captcha|checkpoint|unusual activity|verify|security check|challenge)", re.I)


def _try_login(page, username: str, password: str) -> bool:
    if not username or not password:
        return False
    try:
        if page.locator('input[name="session_key"]:visible, input#username:visible').count() == 0:
            return False
        page.fill('input[name="session_key"], input#username', username, timeout=4000)
        page.fill('input[name="session_password"], input#password', password, timeout=4000)
        page.get_by_role("button", name=re.compile(r"Sign in", re.I)).first.click(timeout=4000)
        page.wait_for_timeout(2500)
        return True
    except Exception:  # noqa: BLE001
        return False


def apply(db: Session, request: ApplicationExecutionRequest, *, apply_url: str) -> ApplyResult:
    from backend.app.core.errors import AppError
    from backend.app.core.external_actions import assert_destination_submit_allowed
    from backend.app.services import job_login_service

    try:
        assert_destination_submit_allowed()
    except AppError as exc:
        return ApplyResult(outcome="failure", detail=exc.message)
    fields = _package_fields(db, request)
    resume_path = _resume_path(db, fields["resume_id"])
    creds = job_login_service.get_plain_credentials(db, request.candidate_user_id, "linkedin") if hasattr(job_login_service, "get_plain_credentials") else None
    username = (creds or {}).get("username") or fields.get("email") or ""
    password = (creds or {}).get("password") or ""

    runtime.launch()
    info = runtime.versions()
    runtime.open_context(str(request.id))
    try:
        context = runtime.context_for(str(request.id))
        page = context.new_page()
        page.goto(apply_url, wait_until="domcontentloaded", timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        page.wait_for_timeout(1500)
        body = ""
        try:
            body = page.inner_text("body", timeout=3000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        if _CHALLENGE.search(body):
            return ApplyResult(outcome="paused", intervention_type="captcha", detail="LinkedIn challenged the session.", browser_version=info.get("browser", ""))
        if page.locator('input[type="password"]:visible').count() and "sign in" in body.lower():
            if not _try_login(page, username, password):
                return ApplyResult(outcome="paused", intervention_type="identity", detail="LinkedIn login required.", browser_version=info.get("browser", ""))
        # Click Easy Apply
        btn = page.get_by_role("button", name=_EASY).first
        try:
            if btn.count() and btn.is_visible():
                btn.click(timeout=6000)
                page.wait_for_timeout(1200)
        except Exception:  # noqa: BLE001
            return ApplyResult(outcome="failure", detail="Easy Apply button was not found.", browser_version=info.get("browser", ""))

        # Multi-step modal: next / review / submit (max 8 steps)
        for _ in range(8):
            try:
                body = page.inner_text("body", timeout=2500)[:6000]
            except Exception:  # noqa: BLE001
                body = ""
            if _CHALLENGE.search(body):
                return ApplyResult(outcome="paused", intervention_type="captcha", detail="LinkedIn challenge during Easy Apply.", browser_version=info.get("browser", ""))
            _upload_resume(page, resume_path)
            # Prefer Submit / Send application
            submit = page.get_by_role("button", name=re.compile(r"Submit application|Send application|Submit", re.I)).first
            try:
                if submit.count() and submit.is_visible():
                    submit.click(timeout=5000)
                    page.wait_for_timeout(2500)
                    break
            except Exception:  # noqa: BLE001
                pass
            nxt = page.get_by_role("button", name=re.compile(r"Next|Continue|Review", re.I)).first
            try:
                if nxt.count() and nxt.is_visible():
                    nxt.click(timeout=5000)
                    page.wait_for_timeout(1000)
                    continue
            except Exception:  # noqa: BLE001
                break
            break

        try:
            body = page.inner_text("body", timeout=3000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        page.close()
        if _SUCCESS.search(body):
            return ApplyResult(
                outcome="submitted",
                confirmation_ref=f"linkedin:{request.id.hex[:12]}",
                detail="LinkedIn Easy Apply submitted.",
                browser_version=info.get("browser", ""),
            )
        if _CHALLENGE.search(body):
            return ApplyResult(outcome="paused", intervention_type="captcha", detail="LinkedIn challenge after submit.", browser_version=info.get("browser", ""))
        return ApplyResult(
            outcome="uncertain",
            detail="LinkedIn Easy Apply finished without a clear confirmation.",
            confirmation_ref=(urlsplit(apply_url).path or "")[:240],
            browser_version=info.get("browser", ""),
        )
    except Exception as exc:  # noqa: BLE001
        logger.info("LinkedIn Easy Apply failed: %s", type(exc).__name__)
        return ApplyResult(outcome="failure", detail="LinkedIn Easy Apply did not complete.", browser_version=info.get("browser", ""))
    finally:
        try:
            runtime.close_context(str(request.id))
        except Exception:  # noqa: BLE001
            pass
