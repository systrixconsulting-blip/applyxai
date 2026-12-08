"""Central Docker browser pool — allowlist, throttle, breaker, encrypted storage_state.

Replaces assert_loopback with approved-host allowlist. Never logs storage_state.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import BrowserExecution, EmployerPortal
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret

# in-memory breaker (per-process; production would move to DB/Redis)
_BREAKER: dict[str, datetime] = {}
_LAST_START: dict[str, datetime] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def allowlist_check(url: str, *, portal: EmployerPortal | None = None) -> str:
    host = (urlparse(url or "").hostname or "").lower().strip(".")
    if not host:
        raise AppError("DESTINATION_BLOCKED", "Invalid destination URL.", 409)
    if host in {"127.0.0.1", "localhost"} or host.startswith(("192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.20.", "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.", "172.27.", "172.28.", "172.29.", "172.30.", "172.31.")) or host == "169.254.169.254":
        raise AppError("DESTINATION_BLOCKED", "Private/metadata hosts are not allowed.", 409)
    from backend.app.core.config import settings
    from backend.app.services.destination_adapters import (
        BLOCKED_HOSTS,
        LIVE_APPLY_HOSTS,
        host_allowed_for_live_apply,
    )
    if host in BLOCKED_HOSTS:
        raise AppError("DESTINATION_BLOCKED", "This host is blocked for browser automation.", 409)
    live_ok = bool(settings.DESTINATION_INTEGRATIONS_ENABLED and settings.PLAYWRIGHT_RUNTIME_ENABLED)
    if settings.APP_ENV == "production" and not settings.ALLOW_LIVE_EXTERNAL_ACTIONS:
        live_ok = False
    if host_allowed_for_live_apply(host):
        if not live_ok:
            raise AppError("DESTINATION_BLOCKED", "This host is blocked for browser automation.", 409)
    elif portal is None:
        # Unknown public hosts without an approved portal stay blocked.
        raise AppError("DESTINATION_BLOCKED", "This host is blocked for browser automation.", 409)
    else:
        # Non-allowlisted host is only permitted when an approved portal row matches.
        if host not in LIVE_APPLY_HOSTS and host != portal.host and not host.endswith("." + portal.host):
            # portal host check below still applies for subdomain matches
            pass
    if portal is not None:
        if host != portal.host and not host.endswith("." + portal.host):
            raise AppError("DESTINATION_BLOCKED", "Host does not match approved portal.", 409)
    return url.strip()


def _breaker_suspended(host: str) -> bool:
    until = _BREAKER.get(host)
    return bool(until and until > _now())


def record_challenge(host: str) -> datetime:
    """Trip exponential backoff: 30m, then 2h, then 24h."""
    count = _BREAKER.get(host + ":count", 0)  # type: ignore[assignment]
    try:
        n = int(count) + 1 if count else 1
    except Exception:
        n = 1
    _BREAKER[host + ":count"] = n  # type: ignore
    if n <= 1:
        until = _now() + timedelta(minutes=30)
    elif n == 2:
        until = _now() + timedelta(hours=2)
    else:
        until = _now() + timedelta(hours=24)
    _BREAKER[host] = until
    return until


def breaker_status(host: str) -> dict:
    until = _BREAKER.get(host)
    return {"host": host, "suspended_until": until.isoformat() if until else None, "suspended": bool(until and until > _now())}


def reset_breaker(host: str | None = None) -> None:
    if host:
        _BREAKER.pop(host, None)
        _BREAKER.pop(host + ":count", None)
    else:
        _BREAKER.clear()


def acquire_slot(host: str) -> None:
    """Per-host throttle: 1 start per interval + breaker."""
    if _breaker_suspended(host):
        raise AppError("HOST_THROTTLED", f"Host {host} is temporarily throttled after challenge spike.", 409)
    interval = max(int(getattr(settings, "BROWSER_HOST_MIN_INTERVAL_SECONDS", 5) or 5), 1)
    last = _LAST_START.get(host)
    if last and (_now() - last).total_seconds() < interval:
        raise AppError("HOST_THROTTLED", "Please retry shortly.", 409)
    _LAST_START[host] = _now()


def context_locale_for_user_id(user_id: uuid.UUID | str) -> dict:
    """Stable per-candidate locale — deterministic from user_id (Asia/Kolkata default for ApplyXAI)."""
    h = hashlib.sha256(str(user_id).encode()).digest()
    # keep single locale/timezone per candidate for fingerprint consistency
    return {"locale": "en-IN", "timezone_id": "Asia/Kolkata", "user_agent": "", "viewport": {"width": 1366, "height": 768}}


def save_storage_state(db, candidate_user_id: uuid.UUID, portal_id: uuid.UUID, state: dict) -> None:
    """Persist storage_state encrypted, keyed by candidate+portal. No plaintext on disk/log."""
    from backend.app.models import PortalAccountTask
    row = db.scalar(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == candidate_user_id, PortalAccountTask.portal_id == portal_id))
    payload = encrypt_secret(json.dumps(state))
    if row is None:
        row = PortalAccountTask(candidate_user_id=candidate_user_id, portal_id=portal_id, status="needed", password_ciphertext=payload)
        db.add(row)
    else:
        row.password_ciphertext = payload
    db.flush()


def load_storage_state(db, candidate_user_id: uuid.UUID, portal_id: uuid.UUID) -> dict:
    from backend.app.models import PortalAccountTask
    row = db.scalar(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == candidate_user_id, PortalAccountTask.portal_id == portal_id))
    if row is None or not row.password_ciphertext:
        return {}
    raw = decrypt_secret(row.password_ciphertext)
    if not raw or raw.startswith("revoked"):
        return {}
    # storage_state is JSON dict; tolerate legacy password ciphertext in same column by checking json parse
    if raw.strip().startswith("{"):
        import json
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def cdp_endpoint() -> str:
    endpoint = (getattr(settings, "BROWSER_CDP_ENDPOINT", "") or "").strip()
    return endpoint


def connect_url() -> str:
    """CDP endpoint for browser-pool. Empty means local launch (mock/dev)."""
    return cdp_endpoint()
