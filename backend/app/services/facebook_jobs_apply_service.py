"""Best-effort Facebook Jobs apply. Pauses when login/checkpoint is required."""

from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.application_execution import ApplicationExecutionRequest
from backend.app.services import playwright_runtime as runtime
from backend.app.services.browser_apply_service import ApplyResult, _fill_inputs, _package_fields, _resume_path, _upload_resume

logger = logging.getLogger("applyxai.facebook_jobs_apply")

_APPLY = re.compile(r"Apply|Easy Apply|Submit", re.I)
_CHALLENGE = re.compile(r"(log in|checkpoint|captcha|security|confirm your identity)", re.I)
_SUCCESS = re.compile(r"(application (sent|submitted)|thanks for applying|we received your application)", re.I)


def apply(db: Session, request: ApplicationExecutionRequest, *, apply_url: str) -> ApplyResult:
    from backend.app.core.errors import AppError
    from backend.app.core.external_actions import assert_destination_submit_allowed

    try:
        assert_destination_submit_allowed()
    except AppError as exc:
        return ApplyResult(outcome="failure", detail=exc.message)
    fields = _package_fields(db, request)
    resume_path = _resume_path(db, fields["resume_id"])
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
        if _CHALLENGE.search(body) and page.locator('input[type="password"]:visible').count():
            return ApplyResult(
                outcome="paused",
                intervention_type="identity",
                detail="Facebook login or checkpoint required before apply.",
                browser_version=info.get("browser", ""),
            )
        try:
            page.get_by_role("button", name=_APPLY).first.click(timeout=5000)
            page.wait_for_timeout(1200)
        except Exception:  # noqa: BLE001
            try:
                page.get_by_role("link", name=_APPLY).first.click(timeout=4000)
                page.wait_for_timeout(1200)
            except Exception:  # noqa: BLE001
                return ApplyResult(
                    outcome="paused",
                    intervention_type="additional_questions",
                    detail="Facebook Jobs apply control was not found; agent should finish by hand.",
                    browser_version=info.get("browser", ""),
                )
        _fill_inputs(page, fields)
        _upload_resume(page, resume_path)
        try:
            page.get_by_role("button", name=re.compile(r"Submit|Apply|Send", re.I)).first.click(timeout=5000)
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
                confirmation_ref=f"facebook:{request.id.hex[:12]}",
                detail="Facebook Jobs application submitted.",
                browser_version=info.get("browser", ""),
            )
        return ApplyResult(
            outcome="paused",
            intervention_type="additional_questions",
            detail="Facebook Jobs apply needs agent confirmation.",
            browser_version=info.get("browser", ""),
        )
    except Exception as exc:  # noqa: BLE001
        logger.info("Facebook Jobs apply failed: %s", type(exc).__name__)
        return ApplyResult(outcome="failure", detail="Facebook Jobs apply did not complete.", browser_version=info.get("browser", ""))
    finally:
        try:
            runtime.close_context(str(request.id))
        except Exception:  # noqa: BLE001
            pass
