"""Load staging secrets from files. Error text never includes secret values."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

class SecretRejected(Exception):
    """Raised when a staging secret is missing or unsafe to use."""


_DEV_VALUES = frozenset(
    {
        "applyxai",
        "dev-secret-key-at-least-32-chars-long",
        "dev-jwt-secret-at-least-32-chars-long",
    }
)
_PASSWORD_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_./:+@=-"
)


def _reject() -> None:
    raise SecretRejected("refusing insecure staging secret")


def read_secret(path: Path) -> str:
    if not path.is_file():
        raise SecretRejected("staging secret file is missing")
    data = path.read_bytes()
    if b"\x00" in data or b"\r" in data:
        _reject()
    if data.endswith(b"\n"):
        data = data[:-1]
    if b"\n" in data:
        _reject()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        _reject()
    if text == "" or text.startswith("REPLACE_") or text in _DEV_VALUES:
        _reject()
    return text


def assert_password_charset(value: str) -> None:
    if any(character not in _PASSWORD_CHARS for character in value):
        _reject()


def database_url(user: str, password: str, database: str, host: str = "postgres") -> str:
    return (
        "postgresql+psycopg://"
        f"{quote(user, safe='')}:{quote(password, safe='')}@{host}:5432/{quote(database, safe='')}"
    )


def redis_url(password: str, database: int, host: str = "redis") -> str:
    return f"redis://:{quote(password, safe='')}@{host}:6379/{database}"


def load_application_env(
    secret_dir: Path,
    *,
    user: str = "applyxai_staging",
    database: str = "applyxai_staging",
) -> dict[str, str]:
    database_password = read_secret(secret_dir / "postgres_password")
    redis_password = read_secret(secret_dir / "redis_password")
    secret_key = read_secret(secret_dir / "secret_key")
    jwt_secret = read_secret(secret_dir / "jwt_secret")
    payment_key = read_secret(secret_dir / "payment_key_id")
    payment_secret = read_secret(secret_dir / "payment_secret")
    payment_webhook = read_secret(secret_dir / "payment_webhook_secret")
    assert_password_charset(database_password)
    assert_password_charset(redis_password)
    for value in (secret_key, jwt_secret, payment_key, payment_secret, payment_webhook):
        assert_password_charset(value)
    if len(secret_key) < 32 or len(jwt_secret) < 32:
        _reject()
    if database_password == redis_password:
        raise SecretRejected("database and redis secrets must be different")
    env = {
        "DATABASE_URL": database_url(user, database_password, database),
        "REDIS_URL": redis_url(redis_password, 0),
        "RATE_LIMIT_STORAGE_URL": redis_url(redis_password, 1),
        "SECRET_KEY": secret_key,
        "JWT_SECRET": jwt_secret,
        "PAYMENT_KEY_ID": payment_key,
        "PAYMENT_SECRET": payment_secret,
        "PAYMENT_WEBHOOK_SECRET": payment_webhook,
    }
    previous = secret_dir / "fernet_previous_secrets"
    if previous.is_file():
        env["FERNET_PREVIOUS_SECRETS"] = read_secret(previous)
    webhook = secret_dir / "alert_webhook_url"
    if webhook.is_file():
        env["ALERT_WEBHOOK_URL"] = read_secret(webhook)
    smtp_password = secret_dir / "smtp_password"
    if smtp_password.is_file():
        smtp_value = read_secret(smtp_password)
        assert_password_charset(smtp_value)
        env["SMTP_PASSWORD"] = smtp_value
    return env
