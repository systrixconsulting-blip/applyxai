"""Server-side Naukri apply via Playwright (ported from desktop automation/sources/naukri.py concepts)."""

from __future__ import annotations

import logging
import re
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.application_execution import ApplicationExecutionRequest
from backend.app.services import playwright_runtime as runtime
from backend.app.services.browser_apply_service import ApplyResult, _package_fields, _resume_path, _upload_resume

logger = logging.getLogger("applyxai.naukri_apply")

_APPLY = re.compile(r"Apply|I am interested", re.I)
_SUCCESS = re.compile(r"(application sent|applied successfully|you have applied|successfully applied)", re.I)
_CHALLENGE = re.compile(r"(captcha|otp|verify|security check|login)", re.I)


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
    creds = None
    if hasattr(job_login_service, "get_plain_credentials"):
        creds = job_login_service.get_plain_credentials(db, request.candidate_user_id, "naukri")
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
        if page.locator('input[type="password"]:visible').count() and username and password:
            try:
                page.fill('input[type="text"]:visible, input[type="email"]:visible', username, timeout=4000)
                page.fill('input[type="password"]:visible', password, timeout=4000)
                page.get_by_role("button", name=re.compile(r"Login|Sign in", re.I)).first.click(timeout=4000)
                page.wait_for_timeout(2000)
            except Exception:  # noqa: BLE001
                return ApplyResult(outcome="paused", intervention_type="identity", detail="Naukri login required.", browser_version=info.get("browser", ""))
        elif _CHALLENGE.search(body) and page.locator('input[type="password"]:visible').count():
            return ApplyResult(outcome="paused", intervention_type="identity", detail="Naukri login required.", browser_version=info.get("browser", ""))

        btn = page.get_by_role("button", name=_APPLY).first
        try:
            if btn.count() and btn.is_visible():
                btn.click(timeout=6000)
                page.wait_for_timeout(1500)
        except Exception:  # noqa: BLE001
            # Fallback: link named Apply
            try:
                page.get_by_role("link", name=_APPLY).first.click(timeout=4000)
                page.wait_for_timeout(1500)
            except Exception:  # noqa: BLE001
                return ApplyResult(outcome="failure", detail="Naukri Apply control was not found.", browser_version=info.get("browser", ""))

        _upload_resume(page, resume_path)
        try:
            page.get_by_role("button", name=re.compile(r"Submit|Apply|Save", re.I)).first.click(timeout=5000)
            page.wait_for_timeout(2500)
        except Exception:  # noqa: BLE001
            pass

        try:
            body = page.inner_text("body", timeout=3000)[:8000]
        except Exception:  # noqa: BLE001
            body = ""
        page.close()
        if _SUCCESS.search(body):
            return ApplyResult(
                outcome="submitted",
                confirmation_ref=f"naukri:{request.id.hex[:12]}",
                detail="Naukri application submitted.",
                browser_version=info.get("browser", ""),
            )
        if _CHALLENGE.search(body):
            return ApplyResult(outcome="paused", intervention_type="otp", detail="Naukri asked for verification.", browser_version=info.get("browser", ""))
        return ApplyResult(
            outcome="uncertain",
            detail="Naukri apply finished without a clear confirmation.",
            confirmation_ref=(urlsplit(apply_url).path or "")[:240],
            browser_version=info.get("browser", ""),
        )
    except Exception as exc:  # noqa: BLE001
        logger.info("Naukri apply failed: %s", type(exc).__name__)
        return ApplyResult(outcome="failure", detail="Naukri apply did not complete.", browser_version=info.get("browser", ""))
    finally:
        try:
            runtime.close_context(str(request.id))
        except Exception:  # noqa: BLE001
            pass
