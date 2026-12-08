"""Fail-closed gates for unauthorized external side effects (apply, signup, live browser)."""

from __future__ import annotations

from backend.app.core.config import settings
from backend.app.core.errors import AppError


def live_external_actions_permitted() -> bool:
    """True only when break-glass is set (tests/dev may set flags without this)."""
    if settings.APP_ENV == "test":
        return bool(settings.DESTINATION_INTEGRATIONS_ENABLED or settings.PLAYWRIGHT_RUNTIME_ENABLED)
    return bool(settings.ALLOW_LIVE_EXTERNAL_ACTIONS)


def assert_destination_submit_allowed() -> None:
    if not settings.DESTINATION_INTEGRATIONS_ENABLED:
        raise AppError(
            "EXTERNAL_ACTION_DISABLED",
            "Destination integrations are disabled. Live application submission is not available.",
            409,
        )
    if not settings.PLAYWRIGHT_RUNTIME_ENABLED:
        raise AppError(
            "EXTERNAL_ACTION_DISABLED",
            "Playwright runtime is disabled. Live application submission is not available.",
            409,
        )
    if settings.APP_ENV == "production" and not settings.ALLOW_LIVE_EXTERNAL_ACTIONS:
        raise AppError(
            "EXTERNAL_ACTION_DISABLED",
            "Live external actions are not authorized for this environment.",
            409,
        )


def assert_signup_automation_allowed() -> None:
    if not settings.JOB_SIGNUP_AUTOMATION_ENABLED:
        raise AppError(
            "EXTERNAL_ACTION_DISABLED",
            "Job-site signup automation is disabled.",
            409,
        )
    if settings.APP_ENV == "production" and not settings.ALLOW_LIVE_EXTERNAL_ACTIONS:
        raise AppError(
            "EXTERNAL_ACTION_DISABLED",
            "Live external actions are not authorized for this environment.",
            409,
        )


def assert_discovery_schedule_allowed() -> bool:
    """Scheduled discovery may run only when enabled. Returns False to no-op (does not raise)."""
    return bool(settings.JOB_DISCOVERY_ENABLED)
