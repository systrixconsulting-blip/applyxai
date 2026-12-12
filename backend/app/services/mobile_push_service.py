"""Register FCM tokens and enqueue push payloads for Career Connect."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.mobile_device import MobileDevice

logger = logging.getLogger("applyxai.mobile_push")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def register_device(db: Session, user: "User", *, fcm_token: str, platform: str = "android") -> dict:
    from backend.app.models import User

    token = (fcm_token or "").strip()
    if len(token) < 20:
        raise AppError("VALIDATION_ERROR", "Invalid device token.", 422)
    plat = (platform or "android").strip().lower()[:32] or "android"
    row = db.scalar(select(MobileDevice).where(MobileDevice.fcm_token == token))
    if row is None:
        row = MobileDevice(user_id=user.id, fcm_token=token, platform=plat, app_id="career-connect")
        db.add(row)
    else:
        row.user_id = user.id
        row.platform = plat
        row.app_id = "career-connect"
    row.last_seen_at = _now()
    db.flush()
    return {"id": str(row.id), "platform": row.platform, "app_id": row.app_id}


def unregister_device(db: Session, user: "User", fcm_token: str) -> None:
    token = (fcm_token or "").strip()
    row = db.scalar(
        select(MobileDevice).where(MobileDevice.user_id == user.id, MobileDevice.fcm_token == token)
    )
    if row is not None:
        db.delete(row)


def notify_user(db: Session, user_id: uuid.UUID, *, title: str, body: str, data: dict | None = None) -> int:
    """Persist a notification and log push fan-out. Live FCM send is best-effort when credentials exist."""
    from backend.app.services.notification_service import notify

    # In-app notification links must be web paths; mobile deep links stay in FCM data only.
    link = (data or {}).get("link") or "/app/support"
    if not str(link).startswith("/"):
        link = "/app/support"
    notify(db, user_id, "push", title, body[:240], link)

    devices = list(db.scalars(select(MobileDevice).where(MobileDevice.user_id == user_id)).all())
    if not devices:
        return 0
    payload = {"title": title, "body": body, "data": data or {}}
    sent = 0
    for device in devices:
        try:
            if _try_fcm_send(device.fcm_token, payload):
                sent += 1
        except Exception:
            logger.exception("FCM send failed for device %s", device.id)
    return sent


def _try_fcm_send(token: str, payload: dict) -> bool:
    """Send via firebase-admin when configured; otherwise log only (local/dev)."""
    from backend.app.core.config import get_settings

    settings = get_settings()
    creds = getattr(settings, "FCM_CREDENTIALS_JSON", None) or ""
    if not str(creds).strip():
        logger.info("push.queued token=%s… title=%s", token[:12], payload.get("title"))
        return False
    try:
        import firebase_admin
        from firebase_admin import credentials, messaging
    except ImportError:
        logger.warning("firebase-admin not installed; push logged only")
        return False
    if not firebase_admin._apps:
        credentials.Certificate  # noqa: B018 — imported for side-effect clarity
        # Path or JSON string support left for ops; skip live send if unreadable.
        logger.info("push.fcm_skipped_no_app token=%s…", token[:12])
        return False
    message = messaging.Message(
        notification=messaging.Notification(title=payload["title"], body=payload["body"]),
        data={k: str(v) for k, v in (payload.get("data") or {}).items()},
        token=token,
    )
    messaging.send(message)
    return True
