"""Telegram discovery — Bot API only, channel allowlist. No user-account reading."""

from __future__ import annotations

import os
import re

from backend.app.core.config import settings
from backend.app.core.errors import AppError

JOB_LINK_RE = re.compile(r"(https?://[^\s\"'<>]+)", re.I)
APPLY_MAIL_RE = re.compile(r"[\w\.\-]+@[\w\.\-]+\.[a-z]{2,}", re.I)


def allowlist_from_env() -> list[str]:
    raw = (getattr(settings, "TELEGRAM_CHANNEL_ALLOWLIST", "") or "").strip()
    if not raw:
        return []
    return [item.strip().lstrip("@").lower() for item in raw.split(",") if item.strip()]


def is_allowlisted(channel: str) -> bool:
    allow = set(allowlist_from_env())
    if not allow:
        return False
    return channel.strip().lstrip("@").lower() in allow


def assert_allowlisted(channel: str) -> None:
    if not is_allowlisted(channel):
        raise AppError("TELEGRAM_NOT_ALLOWLISTED", "Telegram channel is not in the allowlist.", 409)


def extract_job_links(text: str) -> list[str]:
    return JOB_LINK_RE.findall(text or "")[:20]


def extract_apply_emails(text: str) -> list[str]:
    return list(dict.fromkeys(m.lower() for m in APPLY_MAIL_RE.findall(text or "")[:10]))


def new_bot_session() -> dict:
    token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    return {"configured": bool(token), "allowlist": allowlist_from_env(), "token_present": bool(token)}


async def fetch_channel_updates(channel: str, *, get_updates_fn=None) -> list[dict]:
    assert_allowlisted(channel)
    token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    if not token:
        raise AppError("CONFIG_ERROR", "TELEGRAM_BOT_TOKEN is not configured.", 503)
    if get_updates_fn is None:
        # default: no network call here; worker wiring supplies get_updates_fn
        return []
    return await get_updates_fn(token, channel)
