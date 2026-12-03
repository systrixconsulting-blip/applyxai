"""Production startup checks. Development and tests do not call the runtime probe."""

from __future__ import annotations

from sqlalchemy import text

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal


def configuration_health() -> dict:
    """Booleans and names only. No secrets, URLs with passwords, or ciphertext."""
    return {
        "env": settings.APP_ENV,
        "database_postgresql": not settings.is_sqlite,
        "database_echo": settings.DATABASE_ECHO,
        "redis_configured": bool(settings.REDIS_URL) and not settings.REDIS_URL.startswith("memory"),
        "cookie_secure": settings.cookie_secure,
        "cors_explicit": "*" not in settings.cors_origins and bool(settings.cors_origins),
        "encryption_ready": len(settings.SECRET_KEY or settings.JWT_SECRET) >= 32,
        "previous_keys_configured": bool((settings.FERNET_PREVIOUS_SECRETS or "").strip()),
        "clamav_configured": bool((settings.CLAMAV_HOST or "").strip()),
        "malware_scanning_operational": False,
        "job_discovery_enabled": settings.JOB_DISCOVERY_ENABLED,
        "browser_workers_enabled": settings.BROWSER_WORKERS_ENABLED,
        "tenant_enforcement": settings.TENANT_ENFORCEMENT,
        "playwright_runtime_enabled": settings.PLAYWRIGHT_RUNTIME_ENABLED,
        "playwright_screenshots_enabled": settings.PLAYWRIGHT_SCREENSHOTS_ENABLED,
        "destination_integrations_enabled": settings.DESTINATION_INTEGRATIONS_ENABLED,
        "live_submission_enabled": False,
    }


def assert_production_runtime() -> None:
    if settings.APP_ENV != "production":
        return
    problems = []
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        problems.append("database is unreachable")
    if not configuration_health()["redis_configured"]:
        problems.append("redis is not configured")
    if not configuration_health()["encryption_ready"]:
        problems.append("encryption key is missing")
    if problems:
        raise RuntimeError("Production startup refused: " + "; ".join(problems))
