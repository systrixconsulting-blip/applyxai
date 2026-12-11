"""Admin Telegram user-account client — QR login, list joined channels/groups, sync JobSources.

Uses Telethon (MTProto). Requires TELEGRAM_API_ID + TELEGRAM_API_HASH from https://my.telegram.org.
Bot API remains available separately; this path is for account-joined dialog discovery.
"""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import JobSource

logger = logging.getLogger("applyxai.telegram_user")

# Public Telegram Desktop client credentials (open-source tdesktop). Used only when
# TELEGRAM_API_ID / TELEGRAM_API_HASH are unset so admins can scan QR without registering an app.
_FALLBACK_API_ID = 2040
_FALLBACK_API_HASH = "b18441a1ff607e10a989891a5462e627"

_lock = threading.RLock()
_loop: asyncio.AbstractEventLoop | None = None
_thread: threading.Thread | None = None
_client: Any = None
_qr_login: Any = None
_state: dict[str, Any] = {
    "status": "disconnected",  # disconnected | qr | connecting | connected | error
    "qr_data_url": "",
    "qr_url": "",
    "error": "",
    "user": None,
    "connected_at": None,
    "last_sync_at": None,
    "last_sync": None,
}


def _session_path() -> Path:
    raw = (getattr(settings, "TELEGRAM_USER_SESSION_PATH", "") or "").strip()
    if raw:
        return Path(raw)
    return Path(settings.STORAGE_DIR) / "telegram_user" / "admin"


def _credentials_path() -> Path:
    return Path(settings.STORAGE_DIR) / "telegram_user" / "api_credentials.json"


def _load_stored_credentials() -> tuple[int, str]:
    path = _credentials_path()
    if not path.is_file():
        return 0, ""
    try:
        import json

        data = json.loads(path.read_text(encoding="utf-8"))
        api_id = int(data.get("api_id") or 0)
        api_hash = str(data.get("api_hash") or "").strip()
        return api_id, api_hash
    except (OSError, ValueError, TypeError):
        return 0, ""


def resolve_api_credentials() -> tuple[int, str]:
    """Env → admin-saved file → Telegram Desktop public fallback (QR without app setup)."""
    env_id = int(getattr(settings, "TELEGRAM_API_ID", 0) or 0)
    env_hash = (getattr(settings, "TELEGRAM_API_HASH", "") or "").strip()
    if env_id > 0 and env_hash:
        return env_id, env_hash
    stored_id, stored_hash = _load_stored_credentials()
    if stored_id > 0 and stored_hash:
        return stored_id, stored_hash
    return _FALLBACK_API_ID, _FALLBACK_API_HASH


def save_api_credentials(api_id: int, api_hash: str) -> dict:
    api_id = int(api_id or 0)
    api_hash = (api_hash or "").strip()
    if api_id <= 0 or not api_hash:
        raise AppError("VALIDATION_ERROR", "Both api_id and api_hash are required.", 422)
    path = _credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    import json

    path.write_text(json.dumps({"api_id": api_id, "api_hash": api_hash}), encoding="utf-8")
    with _lock:
        _state["error"] = ""
    return public_status()


def api_configured() -> bool:
    api_id, api_hash = resolve_api_credentials()
    return api_id > 0 and bool(api_hash)


def _ensure_loop() -> asyncio.AbstractEventLoop:
    global _loop, _thread
    with _lock:
        if _loop is not None and _loop.is_running():
            return _loop
        _loop = asyncio.new_event_loop()

        def _run() -> None:
            asyncio.set_event_loop(_loop)
            assert _loop is not None
            _loop.run_forever()

        _thread = threading.Thread(target=_run, name="telegram-user-loop", daemon=True)
        _thread.start()
        return _loop


def _run(coro, timeout: float = 90.0):
    loop = _ensure_loop()
    fut = asyncio.run_coroutine_threadsafe(coro, loop)
    return fut.result(timeout=timeout)


def _qr_data_url(url: str) -> str:
    try:
        import qrcode
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "qrcode package is required for Telegram QR login.", 503) from exc
    img = qrcode.make(url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def public_status() -> dict:
    with _lock:
        return {
            "api_configured": api_configured(),
            "status": _state["status"],
            "qr_data_url": _state.get("qr_data_url") or "",
            "qr_url": _state.get("qr_url") or "",
            "error": _state.get("error") or "",
            "user": _state.get("user"),
            "connected_at": _state.get("connected_at"),
            "last_sync_at": _state.get("last_sync_at"),
            "last_sync": _state.get("last_sync"),
            "auto_enable_synced": bool(getattr(settings, "TELEGRAM_AUTO_ENABLE_SYNCED_CHANNELS", False)),
        }


async def _build_client():
    api_id, api_hash = resolve_api_credentials()
    if api_id <= 0 or not api_hash:
        raise AppError(
            "CONFIG_ERROR",
            "Enter Telegram API ID and API Hash from https://my.telegram.org to show the QR scanner.",
            503,
        )
    try:
        from telethon import TelegramClient
    except ImportError as exc:
        raise AppError("DEPENDENCY_MISSING", "telethon is not installed. pip install telethon", 503) from exc
    path = _session_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(str(path), api_id, api_hash)
    await client.connect()
    return client


async def _read_user(client) -> dict | None:
    if not await client.is_user_authorized():
        return None
    me = await client.get_me()
    if me is None:
        return None
    username = getattr(me, "username", None) or ""
    return {
        "id": int(me.id),
        "username": username,
        "first_name": getattr(me, "first_name", None) or "",
        "last_name": getattr(me, "last_name", None) or "",
        "phone": getattr(me, "phone", None) or "",
    }


async def _set_connected(client) -> dict:
    global _client, _qr_login
    _client = client
    _qr_login = None
    user = await _read_user(client)
    with _lock:
        _state["status"] = "connected"
        _state["qr_data_url"] = ""
        _state["qr_url"] = ""
        _state["error"] = ""
        _state["user"] = user
        _state["connected_at"] = datetime.now(timezone.utc).isoformat()
    return public_status()


async def _wait_qr_login(qr_login) -> None:
    global _qr_login
    try:
        await qr_login.wait(timeout=180)
        if _client is not None:
            await _set_connected(_client)
    except Exception as exc:  # noqa: BLE001
        logger.info("telegram QR wait ended: %s", exc)
        with _lock:
            if _state["status"] == "qr":
                _state["status"] = "disconnected"
                _state["error"] = str(exc)[:300]
                _state["qr_data_url"] = ""
                _state["qr_url"] = ""
        _qr_login = None


async def _start_qr_async() -> dict:
    global _client, _qr_login
    if _client is not None:
        try:
            await _client.disconnect()
        except Exception:
            pass
        _client = None
    client = await _build_client()
    if await client.is_user_authorized():
        return await _set_connected(client)
    with _lock:
        _state["status"] = "qr"
        _state["error"] = ""
    qr_login = await client.qr_login()
    _client = client
    _qr_login = qr_login
    url = getattr(qr_login, "url", "") or ""
    with _lock:
        _state["qr_url"] = url
        _state["qr_data_url"] = _qr_data_url(url) if url else ""
        _state["status"] = "qr"
    # Wait in background on the same loop
    asyncio.create_task(_wait_qr_login(qr_login))
    return public_status()


def start_qr_login() -> dict:
    """Begin QR login. Admin scans with Telegram → Linked Devices / Settings → Devices."""
    return _run(_start_qr_async(), timeout=60)


async def _refresh_status_async() -> dict:
    global _client
    with _lock:
        waiting_qr = _state["status"] == "qr" or _qr_login is not None
    # While QR is waiting for a phone scan, never overwrite status to disconnected —
    # polling GETs were wiping "qr" and the UI stayed on Loading.
    if waiting_qr:
        if _client is not None and await _client.is_user_authorized():
            return await _set_connected(_client)
        return public_status()
    if _client is None:
        # Try restore session from disk
        try:
            client = await _build_client()
        except AppError:
            return public_status()
        if await client.is_user_authorized():
            return await _set_connected(client)
        await client.disconnect()
        with _lock:
            _state["status"] = "disconnected"
            _state["user"] = None
        return public_status()
    if await _client.is_user_authorized():
        user = await _read_user(_client)
        with _lock:
            _state["status"] = "connected"
            _state["user"] = user
            _state["error"] = ""
        return public_status()
    with _lock:
        _state["status"] = "disconnected"
        _state["user"] = None
    return public_status()


def refresh_status() -> dict:
    try:
        return _run(_refresh_status_async(), timeout=45)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        with _lock:
            _state["status"] = "error"
            _state["error"] = str(exc)[:300]
        return public_status()


async def _disconnect_async() -> dict:
    global _client, _qr_login
    _qr_login = None
    if _client is not None:
        try:
            await _client.log_out()
        except Exception:
            try:
                await _client.disconnect()
            except Exception:
                pass
        _client = None
    # Remove session files
    path = _session_path()
    for suffix in ("", ".session", ".session-journal"):
        candidate = Path(str(path) + suffix) if suffix.startswith(".") else path
        # Telethon uses path.session
        pass
    session_file = Path(str(path) + ".session")
    if session_file.is_file():
        try:
            session_file.unlink()
        except OSError:
            pass
    with _lock:
        _state.update(
            {
                "status": "disconnected",
                "qr_data_url": "",
                "qr_url": "",
                "error": "",
                "user": None,
                "connected_at": None,
            }
        )
    return public_status()


def disconnect() -> dict:
    return _run(_disconnect_async(), timeout=45)


async def _list_dialogs_async() -> list[dict]:
    global _client
    if _client is None or not await _client.is_user_authorized():
        # try restore
        await _refresh_status_async()
    if _client is None or not await _client.is_user_authorized():
        raise AppError("TELEGRAM_NOT_CONNECTED", "Connect a Telegram account via QR first.", 409)
    items: list[dict] = []
    async for dialog in _client.iter_dialogs():
        entity = dialog.entity
        is_channel = bool(getattr(dialog, "is_channel", False))
        is_group = bool(getattr(dialog, "is_group", False))
        if not (is_channel or is_group):
            continue
        # Skip personal chats
        username = getattr(entity, "username", None) or ""
        title = dialog.name or username or str(getattr(entity, "id", ""))
        chat_id = str(getattr(entity, "id", "") or "")
        kind = "channel" if is_channel and not is_group else "group"
        if is_channel and getattr(entity, "megagroup", False):
            kind = "supergroup"
        items.append(
            {
                "chat_id": chat_id,
                "title": title[:200],
                "username": username,
                "kind": kind,
                "participants_count": getattr(entity, "participants_count", None),
            }
        )
    return items


def list_joined_dialogs() -> list[dict]:
    return _run(_list_dialogs_async(), timeout=120)


def sync_dialogs_to_sources(db: Session) -> dict:
    """Create/update JobSources for every joined channel/group. New joins appear on later syncs.

    Admin Sync always saves channels/groups as approved + enabled job sources so they
    show up under Admin → Job sources (Telegram filter) immediately.
    """
    from backend.app.services import job_discovery

    dialogs = list_joined_dialogs()
    created = 0
    updated = 0
    skipped = 0
    enabled_count = 0
    for d in dialogs:
        username = (d.get("username") or "").strip()
        chat_id = str(d.get("chat_id") or "").strip()
        title = (d.get("title") or "").strip() or username or chat_id
        if not username and not chat_id:
            skipped += 1
            continue
        key = job_discovery.telegram_source_key(username or f"id{chat_id}")
        existing = db.scalar(select(JobSource).where(JobSource.key == key))
        if existing is None and chat_id:
            # Also match by stored chat_id
            for row in db.scalars(select(JobSource).where(JobSource.access_method == "telegram_channel")).all():
                if str((row.settings or {}).get("chat_id") or "") == chat_id:
                    existing = row
                    break
        if existing is None:
            row = job_discovery.register_telegram_channel(
                db,
                channel=username or "",
                chat_id=chat_id,
                name=title[:120],
                crawl_tier="normal",
            )
            row.authorization_status = "approved"
            row.permission_status = "operator_recorded"
            row.permission_basis = "Synced from admin Telegram account membership"
            row.terms_reference = "telegram-user-sync"
            row.robots_decision = "allow"
            row.approved_at = datetime.now(timezone.utc)
            row.review_due_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
            settings_row = dict(row.settings or {})
            settings_row["synced_from_user_account"] = True
            settings_row["dialog_kind"] = d.get("kind") or ""
            settings_row["chat_id"] = chat_id
            if username:
                settings_row["channel"] = username.lower()
            row.settings = settings_row
            row.enabled = True
            job_discovery.schedule_next_crawl(row)
            enabled_count += 1
            created += 1
        else:
            settings_row = dict(existing.settings or {})
            changed = False
            if chat_id and settings_row.get("chat_id") != chat_id:
                settings_row["chat_id"] = chat_id
                changed = True
            if username and settings_row.get("channel") != username.lower():
                settings_row["channel"] = username.lower()
                changed = True
            if title and existing.name != title[:120]:
                existing.name = title[:120]
                changed = True
            settings_row["synced_from_user_account"] = True
            settings_row["dialog_kind"] = d.get("kind") or settings_row.get("dialog_kind") or ""
            if existing.authorization_status != "approved":
                existing.authorization_status = "approved"
                existing.permission_status = "operator_recorded"
                existing.permission_basis = "Synced from admin Telegram account membership"
                existing.terms_reference = "telegram-user-sync"
                existing.approved_at = datetime.now(timezone.utc)
                existing.review_due_at = datetime(2030, 1, 1, tzinfo=timezone.utc)
                changed = True
            if not existing.enabled:
                existing.enabled = True
                job_discovery.schedule_next_crawl(existing)
                enabled_count += 1
                changed = True
            existing.settings = settings_row
            if changed:
                updated += 1
            else:
                skipped += 1
    summary = {
        "dialogs": len(dialogs),
        "created": created,
        "updated": updated,
        "unchanged": skipped,
        "enabled": enabled_count,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
    with _lock:
        _state["last_sync_at"] = summary["synced_at"]
        _state["last_sync"] = summary
    db.flush()
    return summary


async def _fetch_recent_messages_async(chat_id: str = "", username: str = "", *, limit: int = 30) -> list[dict]:
    global _client
    if _client is None or not await _client.is_user_authorized():
        await _refresh_status_async()
    if _client is None or not await _client.is_user_authorized():
        return []
    entity: Any
    if username:
        entity = username.lstrip("@")
    elif chat_id:
        try:
            raw = int(str(chat_id).strip())
            # Synced dialogs often store the bare channel id; Telethon expects -100… for channels.
            if 0 < raw < 10**12:
                entity = int(f"-100{raw}")
            else:
                entity = raw
        except ValueError:
            entity = chat_id
    else:
        return []
    out: list[dict] = []
    async for message in _client.iter_messages(entity, limit=limit):
        text = (message.message or message.text or "") if message else ""
        if not text:
            continue
        peer = getattr(message, "peer_id", None)
        peer_channel = str(getattr(peer, "channel_id", "") or "") if peer is not None else ""
        out.append(
            {
                "message_id": int(message.id),
                "chat_id": chat_id or peer_channel,
                "date": message.date,
                "text": text[:20000],
            }
        )
    return out


def fetch_recent_messages_for_source(source: JobSource, *, limit: int = 30) -> list[dict]:
    settings_row = source.settings or {}
    return _run(
        _fetch_recent_messages_async(
            chat_id=str(settings_row.get("chat_id") or ""),
            username=str(settings_row.get("channel") or ""),
            limit=limit,
        ),
        timeout=90,
    )


def is_user_connected() -> bool:
    return public_status().get("status") == "connected"
