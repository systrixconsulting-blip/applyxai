"""SSRF checks for admin-configured AI base URLs."""

from __future__ import annotations

from urllib.parse import urlparse

from backend.app.core.errors import AppError
from backend.app.services.outbound_fetch import SourceFailure, inspect_url, resolve_addresses


def assert_ai_base_url_safe(base_url: str, *, provider: str = "openai") -> str:
    """Reject private/metadata AI base URLs. Gemini chat ignores custom base_url at runtime."""
    cleaned = (base_url or "").strip().rstrip("/")
    if provider == "gemini":
        return cleaned or "https://generativelanguage.googleapis.com"
    if not cleaned:
        raise AppError("VALIDATION_ERROR", "AI base URL is required.", 422)
    try:
        parsed = urlparse(cleaned if "://" in cleaned else f"https://{cleaned}")
        probe = cleaned if parsed.path else f"{cleaned}/"
        _scheme, host, port, _path = inspect_url(probe)
        resolve_addresses(host)
    except SourceFailure as exc:
        raise AppError(
            "AI_BASE_URL_BLOCKED",
            f"AI base URL is not allowed ({exc}). Use a public https endpoint.",
            422,
        ) from exc
    if port not in (80, 443):
        raise AppError("AI_BASE_URL_BLOCKED", "AI base URL must use port 80 or 443.", 422)
    return cleaned
