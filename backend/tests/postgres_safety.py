"""Strict safety guard for disposable PostgreSQL tests (`TEST_POSTGRES_URL`)."""

from __future__ import annotations

import os
from urllib.parse import unquote

from sqlalchemy.engine import make_url

FORBIDDEN_PORTS = {5432, 5434}
EXPECTED_LOCAL_HOST = "127.0.0.1"
EXPECTED_LOCAL_PORT = 5435
ALLOWED_TEST_DATABASES = {"applyxainew_test", "applyxai_test"}
ALLOWED_TEST_USERS = {"applyxainew_test", "applyxai_test"}
FORBIDDEN_DB_TOKENS = ("prod", "production", "staging", "applyxaipro", "postgres", "applyxainew_dev")
FORBIDDEN_USERS = {"postgres", "applyxaipro", "applyxai_staging", "applyxai_dev", "applyxainew_dev", "root", "admin"}


def validate_test_postgres_url(raw_url: str) -> str:
    """Validate that TEST_POSTGRES_URL targets ONLY the dedicated disposable test DB."""
    url_str = (raw_url or "").strip()
    if not url_str:
        raise ValueError("TEST_POSTGRES_URL is empty")

    parsed = make_url(url_str)
    backend = parsed.get_backend_name()
    if backend != "postgresql":
        raise ValueError(f"TEST_POSTGRES_URL must use postgresql backend, got {backend!r}")

    host = (parsed.host or "").strip().lower()
    if host != EXPECTED_LOCAL_HOST:
        raise ValueError(
            f"Refusing TEST_POSTGRES_URL on non-loopback/unexpected host {host!r}; expected {EXPECTED_LOCAL_HOST!r}"
        )

    port = parsed.port
    if port in FORBIDDEN_PORTS:
        raise ValueError(f"Refusing forbidden PostgreSQL port {port} (reserved/Applyxaipro port)")
    allow_ci_port = os.environ.get("ALLOW_CI_TEST_POSTGRES_PORT", "").strip().lower() in {"1", "true", "yes"}
    if port != EXPECTED_LOCAL_PORT and not allow_ci_port:
        raise ValueError(
            f"Refusing TEST_POSTGRES_URL port {port!r}; expected dedicated isolated port {EXPECTED_LOCAL_PORT}"
        )

    database = (parsed.database or "").strip()
    db_lower = database.lower()
    if not database or any(tok in db_lower for tok in FORBIDDEN_DB_TOKENS) or db_lower not in ALLOWED_TEST_DATABASES:
        raise ValueError(
            f"Refusing TEST_POSTGRES_URL database {database!r}; must match dedicated test database {sorted(ALLOWED_TEST_DATABASES)}"
        )

    username = (parsed.username or "").strip()
    if not username or username.lower() in FORBIDDEN_USERS or username.lower() not in ALLOWED_TEST_USERS:
        raise ValueError(
            f"Refusing TEST_POSTGRES_URL user {username!r}; must use dedicated least-privilege test role {sorted(ALLOWED_TEST_USERS)}"
        )

    password = unquote(parsed.password or "")
    if not password or password.startswith("REPLACE_"):
        raise ValueError("Refusing TEST_POSTGRES_URL with missing or placeholder password")

    return url_str
