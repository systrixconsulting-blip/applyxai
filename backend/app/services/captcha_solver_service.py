"""Optional 2Captcha / CapSolver assist. One attempt; never stores puzzle secrets in logs."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from backend.app.core.config import settings
from backend.app.core.errors import AppError

logger = logging.getLogger("applyxai.captcha")

PROVIDERS = frozenset({"twocaptcha", "capsolver"})


def effective_config(db=None) -> dict[str, Any]:
    from backend.app.services import platform_settings_service as ps

    admin = ps.get_captcha_admin(db) if db is not None else {
        "enabled": bool(settings.CAPTCHA_SOLVER_ENABLED),
        "provider": (settings.CAPTCHA_PROVIDER or "twocaptcha").strip().lower(),
        "api_key_configured": bool((settings.CAPTCHA_API_KEY or "").strip()),
        "source": "environment" if (settings.CAPTCHA_API_KEY or "").strip() else "none",
    }
    enabled = bool(admin.get("enabled")) or bool(settings.CAPTCHA_SOLVER_ENABLED)
    provider = str(admin.get("provider") or settings.CAPTCHA_PROVIDER or "twocaptcha").strip().lower()
    if provider not in PROVIDERS:
        provider = "twocaptcha"
    key = ""
    if db is not None:
        key = ps.get_effective_captcha_api_key(db)
    if not key:
        key = (settings.CAPTCHA_API_KEY or "").strip()
    return {
        "enabled": enabled and bool(key),
        "provider": provider,
        "api_key": key,
        "api_key_configured": bool(key),
        "source": admin.get("source", "none"),
    }


def try_solve_recaptcha_v2(
    db,
    *,
    site_key: str,
    page_url: str,
    timeout_seconds: int = 120,
) -> str | None:
    """Return captcha token or None. Does not raise for provider failures."""
    cfg = effective_config(db)
    if not cfg["enabled"]:
        return None
    site_key = (site_key or "").strip()
    page_url = (page_url or "").strip()
    if not site_key or not page_url:
        return None
    try:
        if cfg["provider"] == "capsolver":
            return _capsolver_recaptcha_v2(cfg["api_key"], site_key, page_url, timeout_seconds)
        return _twocaptcha_recaptcha_v2(cfg["api_key"], site_key, page_url, timeout_seconds)
    except Exception as exc:
        logger.info("captcha solve failed provider=%s err=%s", cfg["provider"], type(exc).__name__)
        return None


def assert_solver_ready(db=None) -> dict[str, Any]:
    cfg = effective_config(db)
    if not cfg["api_key_configured"]:
        raise AppError("CAPTCHA_NOT_CONFIGURED", "Add a 2Captcha or CapSolver API key in Admin → Settings → Integrations.", 409)
    if not cfg["enabled"]:
        raise AppError("CAPTCHA_DISABLED", "Enable the captcha solver in Admin → Settings → Integrations.", 409)
    return {k: v for k, v in cfg.items() if k != "api_key"}


def _twocaptcha_recaptcha_v2(api_key: str, site_key: str, page_url: str, timeout_seconds: int) -> str | None:
    with httpx.Client(timeout=30.0) as client:
        create = client.post(
            "https://2captcha.com/in.php",
            data={
                "key": api_key,
                "method": "userrecaptcha",
                "googlekey": site_key,
                "pageurl": page_url,
                "json": 1,
            },
        )
        create.raise_for_status()
        body = create.json()
        if body.get("status") != 1:
            return None
        request_id = body.get("request")
        deadline = time.time() + max(30, timeout_seconds)
        while time.time() < deadline:
            time.sleep(5)
            poll = client.get(
                "https://2captcha.com/res.php",
                params={"key": api_key, "action": "get", "id": request_id, "json": 1},
            )
            poll.raise_for_status()
            result = poll.json()
            if result.get("status") == 1:
                token = str(result.get("request") or "").strip()
                return token or None
            if str(result.get("request") or "") != "CAPCHA_NOT_READY":
                return None
    return None


def _capsolver_recaptcha_v2(api_key: str, site_key: str, page_url: str, timeout_seconds: int) -> str | None:
    with httpx.Client(timeout=30.0) as client:
        create = client.post(
            "https://api.capsolver.com/createTask",
            json={
                "clientKey": api_key,
                "task": {
                    "type": "ReCaptchaV2TaskProxyLess",
                    "websiteURL": page_url,
                    "websiteKey": site_key,
                },
            },
        )
        create.raise_for_status()
        body = create.json()
        if body.get("errorId"):
            return None
        task_id = body.get("taskId")
        deadline = time.time() + max(30, timeout_seconds)
        while time.time() < deadline:
            time.sleep(3)
            poll = client.post(
                "https://api.capsolver.com/getTaskResult",
                json={"clientKey": api_key, "taskId": task_id},
            )
            poll.raise_for_status()
            result = poll.json()
            if result.get("status") == "ready":
                solution = result.get("solution") or {}
                token = str(solution.get("gRecaptchaResponse") or "").strip()
                return token or None
            if result.get("errorId"):
                return None
    return None
