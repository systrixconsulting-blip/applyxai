"""Internal Telegram Bot API webhook for job-channel posts."""

from __future__ import annotations

import hmac
import json

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session

from backend.app.api.deps import require_platform_host
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.services import telegram_service

router = APIRouter(prefix="/internal/telegram", tags=["internal"], dependencies=[Depends(require_platform_host)])


def _verify_secret(secret: str) -> None:
    expected = (getattr(settings, "TELEGRAM_WEBHOOK_SECRET", "") or "").strip()
    if not expected:
        # When unset, still accept on platform host (local/dev). Production should set the secret.
        return
    if not secret or not hmac.compare_digest(secret, expected):
        raise AppError("FORBIDDEN", "Invalid Telegram webhook secret.", 403)


@router.post("/channel-updates")
async def channel_updates(
    request: Request,
    db: Session = Depends(get_db),
    secret: str = Header(default="", alias="X-Telegram-Bot-Api-Secret-Token"),
):
    _verify_secret(secret)
    if not telegram_service.telegram_discovery_enabled():
        return ok({"accepted": 0, "skipped": True, "reason": "telegram_discovery_disabled"})
    raw = await request.body()
    try:
        payload = json.loads(raw.decode() or "{}")
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    # Bot webhook sends a single Update object
    stored = telegram_service.process_bot_update(db, payload)
    db.commit()
    return ok({"accepted": 1 if stored is not None else 0, "post_id": str(stored.id) if stored else None})
