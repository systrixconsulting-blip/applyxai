"""Telegram job-channel discovery — Bot API only. No user-account reading."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import JobSource, TelegramChannelPost

logger = logging.getLogger("applyxai.telegram")

JOB_LINK_RE = re.compile(r"(https?://[^\s\"'<>]+)", re.I)
APPLY_MAIL_RE = re.compile(r"[\w\.\-]+@[\w\.\-]+\.[a-z]{2,}", re.I)
TITLE_HINT_RE = re.compile(
    r"(?i)^\s*(?:hiring|job|opening|vacancy|role|position)\s*[:\-–]?\s*(.+)$",
)


def allowlist_from_env() -> list[str]:
    raw = (getattr(settings, "TELEGRAM_CHANNEL_ALLOWLIST", "") or "").strip()
    if not raw:
        return []
    return [item.strip().lstrip("@").lower() for item in raw.split(",") if item.strip()]


def normalize_channel(channel: str) -> str:
    return (channel or "").strip().lstrip("@").lower()


def is_allowlisted(channel: str) -> bool:
    allow = set(allowlist_from_env())
    if not allow:
        return False
    return normalize_channel(channel) in allow


def assert_allowlisted(channel: str) -> None:
    if not is_allowlisted(channel):
        raise AppError("TELEGRAM_NOT_ALLOWLISTED", "Telegram channel is not in the allowlist.", 409)


def extract_job_links(text: str) -> list[str]:
    return JOB_LINK_RE.findall(text or "")[:20]


def extract_apply_emails(text: str) -> list[str]:
    return list(dict.fromkeys(m.lower() for m in APPLY_MAIL_RE.findall(text or "")[:10]))


def telegram_discovery_enabled() -> bool:
    return bool(settings.JOB_DISCOVERY_ENABLED) and bool(
        getattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", False)
    )


def new_bot_session() -> dict:
    token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    return {
        "configured": bool(token),
        "allowlist": allowlist_from_env(),
        "token_present": bool(token),
        "telegram_job_discovery_enabled": bool(getattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", False)),
        "discovery_master_enabled": bool(settings.JOB_DISCOVERY_ENABLED),
    }


def _bot_api(method: str, payload: dict | None = None) -> dict:
    token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    if not token:
        raise AppError("CONFIG_ERROR", "TELEGRAM_BOT_TOKEN is not configured.", 503)
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise AppError("TELEGRAM_API_ERROR", f"Telegram API HTTP {exc.code}: {detail}", 502) from exc
    except Exception as exc:  # noqa: BLE001
        raise AppError("TELEGRAM_API_ERROR", f"Telegram API request failed: {exc}", 502) from exc
    if not body.get("ok"):
        raise AppError("TELEGRAM_API_ERROR", str(body.get("description") or "Telegram API error")[:300], 502)
    return body.get("result")


async def fetch_channel_updates(channel: str, *, get_updates_fn=None) -> list[dict]:
    assert_allowlisted(channel)
    token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    if not token:
        raise AppError("CONFIG_ERROR", "TELEGRAM_BOT_TOKEN is not configured.", 503)
    if get_updates_fn is None:
        return []
    return await get_updates_fn(token, channel)


def find_source_for_channel_post(db: Session, *, chat_id: str, username: str = "") -> JobSource | None:
    chat_id = str(chat_id or "").strip()
    username = normalize_channel(username)
    rows = list(
        db.scalars(
            select(JobSource).where(JobSource.access_method == "telegram_channel")
        ).all()
    )
    for row in rows:
        settings_row = row.settings or {}
        if chat_id and str(settings_row.get("chat_id") or "").strip() == chat_id:
            return row
        if username and normalize_channel(str(settings_row.get("channel") or "")) == username:
            return row
    return None


def _message_text(message: dict) -> str:
    parts = [
        str(message.get("text") or ""),
        str(message.get("caption") or ""),
    ]
    return "\n".join(p for p in parts if p).strip()


def _posted_at(message: dict) -> datetime | None:
    raw = message.get("date")
    if raw is None:
        return None
    try:
        return datetime.fromtimestamp(int(raw), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


def store_channel_post(db: Session, message: dict) -> TelegramChannelPost | None:
    """Persist a Bot API channel_post for a registered JobSource. Unknown channels ignored."""
    if not isinstance(message, dict):
        return None
    chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
    chat_id = str(chat.get("id") or "").strip()
    username = normalize_channel(str(chat.get("username") or ""))
    message_id = message.get("message_id")
    if not chat_id or message_id is None:
        return None
    source = find_source_for_channel_post(db, chat_id=chat_id, username=username)
    if source is None:
        return None
    if not source.enabled and source.authorization_status != "approved":
        # Still store for approved-but-disabled so test sync can work after enable.
        if source.authorization_status not in {"approved", "pending"}:
            return None
    existing = db.scalar(
        select(TelegramChannelPost).where(
            TelegramChannelPost.chat_id == chat_id,
            TelegramChannelPost.telegram_message_id == int(message_id),
        )
    )
    if existing is not None:
        return existing
    # Persist chat_id onto source settings when first seen
    settings_row = dict(source.settings or {})
    if chat_id and not settings_row.get("chat_id"):
        settings_row["chat_id"] = chat_id
        source.settings = settings_row
    row = TelegramChannelPost(
        job_source_id=source.id,
        telegram_message_id=int(message_id),
        chat_id=chat_id,
        posted_at=_posted_at(message),
        text=_message_text(message)[:20000],
        raw_json=message,
        ingest_status="pending",
    )
    db.add(row)
    db.flush()
    return row


def process_bot_update(db: Session, update: dict) -> TelegramChannelPost | None:
    if not isinstance(update, dict):
        return None
    message = update.get("channel_post") or update.get("edited_channel_post")
    if not isinstance(message, dict):
        return None
    return store_channel_post(db, message)


def drain_bot_updates(db: Session, *, limit: int = 100, offset: int | None = None) -> dict:
    """Long-poll getUpdates and stage channel_posts. No-op when telegram discovery flag is off."""
    if not telegram_discovery_enabled():
        return {"ok": True, "skipped": True, "reason": "telegram_discovery_disabled", "stored": 0}
    token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
    if not token:
        return {"ok": False, "skipped": True, "reason": "no_token", "stored": 0}
    payload: dict = {"timeout": 0, "limit": max(1, min(int(limit), 100)), "allowed_updates": ["channel_post", "edited_channel_post"]}
    if offset is not None:
        payload["offset"] = int(offset)
    try:
        updates = _bot_api("getUpdates", payload)
    except AppError as exc:
        logger.warning("telegram getUpdates failed: %s", exc.message)
        return {"ok": False, "error": exc.message, "stored": 0}
    if not isinstance(updates, list):
        return {"ok": True, "stored": 0, "updates": 0}
    stored = 0
    max_update_id = None
    for update in updates:
        if not isinstance(update, dict):
            continue
        uid = update.get("update_id")
        if isinstance(uid, int):
            max_update_id = uid if max_update_id is None else max(max_update_id, uid)
        if process_bot_update(db, update) is not None:
            stored += 1
    # Acknowledge updates so they are not re-delivered
    if max_update_id is not None:
        try:
            _bot_api("getUpdates", {"offset": max_update_id + 1, "timeout": 0, "limit": 1})
        except AppError:
            pass
    db.flush()
    return {"ok": True, "stored": stored, "updates": len(updates), "next_offset": (max_update_id + 1) if max_update_id is not None else None}


def _guess_title(text: str) -> str:
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = TITLE_HINT_RE.match(line)
        if m:
            return m.group(1).strip()[:500]
        if len(line) >= 8:
            return line[:500]
    return "Telegram job posting"


def _guess_company(text: str) -> str:
    for line in (text or "").splitlines():
        lower = line.lower()
        if "company:" in lower or "org:" in lower or "employer:" in lower:
            return line.split(":", 1)[-1].strip()[:255]
    return "Telegram hiring"


def post_to_listing(post: TelegramChannelPost, source: JobSource) -> dict | None:
    """Map a staged post to a discovery listing dict, or None if not a job signal."""
    text = post.text or ""
    links = extract_job_links(text)
    emails = extract_apply_emails(text)
    if not links and not emails:
        return None
    channel = normalize_channel(str((source.settings or {}).get("channel") or source.key))
    msg_id = int(post.telegram_message_id)
    external_id = f"tg-{msg_id}"[:64]
    job_url = ""
    for link in links:
        if link.lower().startswith(("http://", "https://")):
            job_url = link
            break
    if not job_url:
        # Synthetic permalink so catalogue rows stay addressable without a career URL.
        handle = channel or "channel"
        job_url = f"https://t.me/{handle}/{msg_id}"
    contacts = [{"type": "email", "value": e} for e in emails]
    return {
        "external_id": external_id,
        "title": _guess_title(text),
        "company": _guess_company(text),
        "description": text[:20000],
        "job_url": job_url,
        "application_url": job_url,
        "location": "",
        "published_contacts": contacts,
        "posted_at": post.posted_at.isoformat() if post.posted_at else None,
        "available": True,
    }


def pending_listings_for_source(db: Session, source: JobSource, *, limit: int = 100) -> list[tuple[TelegramChannelPost, dict]]:
    rows = list(
        db.scalars(
            select(TelegramChannelPost)
            .where(
                TelegramChannelPost.job_source_id == source.id,
                TelegramChannelPost.ingest_status == "pending",
            )
            .order_by(TelegramChannelPost.telegram_message_id.asc())
            .limit(limit)
        ).all()
    )
    out: list[tuple[TelegramChannelPost, dict]] = []
    for post in rows:
        listing = post_to_listing(post, source)
        if listing is None:
            post.ingest_status = "rejected"
            post.processed_at = datetime.now(timezone.utc)
            continue
        out.append((post, listing))
    db.flush()
    return out


def mark_post_outcome(post: TelegramChannelPost, outcome: str) -> None:
    now = datetime.now(timezone.utc)
    post.processed_at = now
    if outcome in {"discovered", "updated"}:
        post.ingest_status = "ingested"
    elif outcome == "duplicate":
        post.ingest_status = "duplicate"
    else:
        post.ingest_status = "rejected"


def recent_posts(db: Session, source_id: uuid.UUID, *, limit: int = 20) -> list[dict]:
    rows = list(
        db.scalars(
            select(TelegramChannelPost)
            .where(TelegramChannelPost.job_source_id == source_id)
            .order_by(TelegramChannelPost.created_at.desc())
            .limit(limit)
        ).all()
    )
    return [
        {
            "id": str(r.id),
            "telegram_message_id": r.telegram_message_id,
            "chat_id": r.chat_id,
            "posted_at": r.posted_at,
            "text": (r.text or "")[:500],
            "ingest_status": r.ingest_status,
            "processed_at": r.processed_at,
        }
        for r in rows
    ]


def seed_allowlist_sources(db: Session) -> int:
    """One-shot helper: create pending telegram JobSources from TELEGRAM_CHANNEL_ALLOWLIST."""
    from backend.app.services import job_discovery

    created = 0
    for channel in allowlist_from_env():
        key = job_discovery.telegram_source_key(channel)
        existing = db.scalar(select(JobSource).where(JobSource.key == key))
        if existing is not None:
            continue
        job_discovery.register_telegram_channel(db, channel=channel, name=f"Telegram @{channel}", crawl_tier="normal")
        created += 1
    return created
