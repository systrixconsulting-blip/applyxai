"""Ephemeral OTP/password chat bodies: visible for 5 minutes, then wiped to *********."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

SECRET_TTL = timedelta(minutes=5)
MASKED_BODY = "*********"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def secret_meta(extra: dict | None = None) -> dict:
    until = (_now() + SECRET_TTL).isoformat()
    meta: dict[str, Any] = {"secret": True, "reveal_until": until, "wiped": False}
    if extra:
        meta.update(extra)
    return meta


def _parse_until(meta: dict) -> datetime | None:
    raw = meta.get("reveal_until")
    if not raw:
        return None
    try:
        value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value


def apply_secret_policy(msg, *, persist: bool = True) -> dict:
    """Return message_out-shaped fields with masking; optionally wipe DB row when expired."""
    meta = dict(msg.meta or {})
    kind = msg.kind
    body = msg.body or ""
    is_secret = kind == "secret" or bool(meta.get("secret"))
    if not is_secret:
        return {"body": body, "kind": kind, "meta": meta, "changed": False}

    if meta.get("wiped"):
        return {"body": MASKED_BODY, "kind": "secret", "meta": meta, "changed": False}

    until = _parse_until(meta)
    if until is None:
        until = (msg.created_at or _now()) + SECRET_TTL
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        meta["reveal_until"] = until.isoformat()

    if _now() >= until:
        meta["wiped"] = True
        meta["secret"] = True
        meta.pop("plaintext_hint", None)
        if persist:
            msg.body = MASKED_BODY
            msg.kind = "secret"
            msg.meta = meta
        return {"body": MASKED_BODY, "kind": "secret", "meta": meta, "changed": True}

    meta["secret"] = True
    meta["reveal_until"] = until.isoformat()
    return {"body": body, "kind": "secret", "meta": meta, "changed": False}


def wipe_expired_messages(db, model, *, limit: int = 200) -> int:
    """Best-effort background wipe for unread expired secrets."""
    from sqlalchemy import select

    rows = db.scalars(select(model).where(model.kind == "secret").limit(limit)).all()
    changed = 0
    for msg in rows:
        result = apply_secret_policy(msg, persist=True)
        if result["changed"]:
            changed += 1
    return changed
