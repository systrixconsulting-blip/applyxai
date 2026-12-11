"""ApplyX Connect MVP — staff/internal channels + candidate private threads."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import User
from backend.app.models.connect import ConnectChannel, ConnectChannelMember, ConnectMessage


def _require_connect() -> None:
    if not settings.ENABLE_APPLYX_CONNECT:
        raise AppError("NOT_AVAILABLE", "ApplyX Connect is not enabled.", 404)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (name or "channel").lower()).strip("-")[:48] or "channel"
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _user_label(user: User | None) -> str | None:
    if user is None:
        return None
    name = f"{(user.first_name or '').strip()} {(user.last_name or '').strip()}".strip()
    return name or (user.email or None)


def channel_out(ch: ConnectChannel, *, member_count: int = 0, created_by: User | None = None) -> dict:
    return {
        "id": str(ch.id),
        "slug": ch.slug,
        "name": ch.name,
        "kind": ch.kind,
        "candidate_user_id": str(ch.candidate_user_id) if ch.candidate_user_id else None,
        "created_by_user_id": str(ch.created_by_user_id) if ch.created_by_user_id else None,
        "created_by": _user_label(created_by),
        "is_archived": bool(ch.is_archived),
        "member_count": member_count,
        "created_at": ch.created_at.isoformat() if ch.created_at else None,
    }


def message_out(msg: ConnectMessage, *, author: User | None = None) -> dict:
    label = _user_label(author)
    if label is None and msg.is_ai:
        label = "AI"
    return {
        "id": str(msg.id),
        "channel_id": str(msg.channel_id),
        "author_user_id": str(msg.author_user_id) if msg.author_user_id else None,
        "author": label,
        "body": msg.body,
        "is_ai": bool(msg.is_ai),
        "is_internal_note": bool(msg.is_internal_note),
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def _member_ids(db: Session, channel_id: uuid.UUID) -> set[uuid.UUID]:
    return set(db.scalars(select(ConnectChannelMember.user_id).where(ConnectChannelMember.channel_id == channel_id)))


def _assert_member(db: Session, channel: ConnectChannel, user: User) -> None:
    if user.id not in _member_ids(db, channel.id) and not getattr(user, "is_admin", False):
        # Admins can read all; staff must be members.
        if channel.kind == "internal" and getattr(user, "is_admin", False):
            return
        raise AppError("FORBIDDEN", "You are not a member of this channel.", 403)


def create_channel(
    db: Session,
    actor: User,
    *,
    name: str,
    kind: str = "internal",
    candidate_user_id: uuid.UUID | None = None,
    member_user_ids: list[uuid.UUID] | None = None,
) -> dict:
    _require_connect()
    kind = (kind or "internal").strip().lower()
    if kind not in {"internal", "candidate_private"}:
        raise AppError("VALIDATION", "kind must be internal or candidate_private.", 422)
    title = (name or "").strip()[:120] or "Channel"
    ch = ConnectChannel(
        slug=_slugify(title),
        name=title,
        kind=kind,
        candidate_user_id=candidate_user_id,
        created_by_user_id=actor.id,
    )
    db.add(ch)
    db.flush()
    members = {actor.id}
    if member_user_ids:
        members.update(member_user_ids)
    if candidate_user_id:
        members.add(candidate_user_id)
    for uid in members:
        db.add(
            ConnectChannelMember(
                channel_id=ch.id,
                user_id=uid,
                role="owner" if uid == actor.id else "member",
            )
        )
    db.flush()
    return channel_out(ch, member_count=len(members), created_by=actor)


def list_channels(db: Session, user: User) -> list[dict]:
    _require_connect()
    if getattr(user, "is_admin", False):
        rows = list(db.scalars(select(ConnectChannel).where(ConnectChannel.is_archived.is_(False)).order_by(ConnectChannel.created_at.desc())))
    else:
        channel_ids = list(
            db.scalars(select(ConnectChannelMember.channel_id).where(ConnectChannelMember.user_id == user.id))
        )
        if not channel_ids:
            return []
        rows = list(
            db.scalars(
                select(ConnectChannel)
                .where(ConnectChannel.id.in_(channel_ids), ConnectChannel.is_archived.is_(False))
                .order_by(ConnectChannel.created_at.desc())
            )
        )
    creator_ids = {ch.created_by_user_id for ch in rows if ch.created_by_user_id}
    creators = {
        u.id: u
        for u in (list(db.scalars(select(User).where(User.id.in_(creator_ids)))) if creator_ids else [])
    }
    out = []
    for ch in rows:
        count = len(_member_ids(db, ch.id))
        out.append(channel_out(ch, member_count=count, created_by=creators.get(ch.created_by_user_id)))
    return out


def post_message(
    db: Session,
    user: User,
    channel_id: uuid.UUID,
    *,
    body: str,
    is_internal_note: bool = False,
    is_ai: bool = False,
) -> dict:
    _require_connect()
    ch = db.get(ConnectChannel, channel_id)
    if ch is None or ch.is_archived:
        raise AppError("NOT_FOUND", "Channel not found.", 404)
    _assert_member(db, ch, user)
    text = (body or "").strip()
    if not text:
        raise AppError("VALIDATION", "Message body is required.", 422)
    if is_internal_note and ch.kind == "candidate_private" and not getattr(user, "is_admin", False):
        # Staff-only notes on candidate threads — allow any channel member who is not the candidate.
        if ch.candidate_user_id == user.id:
            raise AppError("FORBIDDEN", "Candidates cannot post internal notes.", 403)
    msg = ConnectMessage(
        channel_id=ch.id,
        author_user_id=user.id,
        body=text[:8000],
        is_ai=is_ai,
        is_internal_note=bool(is_internal_note),
    )
    db.add(msg)
    db.flush()
    return message_out(msg, author=user)


def archive_channel(db: Session, actor: User, channel_id: uuid.UUID) -> dict:
    """Soft-archive a channel (admin only). Listed channels exclude archived rows."""
    _require_connect()
    if not getattr(actor, "is_admin", False):
        raise AppError("FORBIDDEN", "Only admins can archive channels.", 403)
    ch = db.get(ConnectChannel, channel_id)
    if ch is None:
        raise AppError("NOT_FOUND", "Channel not found.", 404)
    ch.is_archived = True
    db.flush()
    return channel_out(ch, member_count=len(_member_ids(db, ch.id)), created_by=actor)


def list_messages(db: Session, user: User, channel_id: uuid.UUID, *, limit: int = 100) -> list[dict]:
    _require_connect()
    ch = db.get(ConnectChannel, channel_id)
    if ch is None:
        raise AppError("NOT_FOUND", "Channel not found.", 404)
    _assert_member(db, ch, user)
    q = (
        select(ConnectMessage)
        .where(ConnectMessage.channel_id == channel_id)
        .order_by(ConnectMessage.created_at.asc())
        .limit(limit)
    )
    rows = list(db.scalars(q))
    # Hide internal notes from the candidate on private threads.
    if ch.kind == "candidate_private" and ch.candidate_user_id == user.id:
        rows = [r for r in rows if not r.is_internal_note]
    author_ids = {r.author_user_id for r in rows if r.author_user_id}
    authors = {
        u.id: u
        for u in (list(db.scalars(select(User).where(User.id.in_(author_ids)))) if author_ids else [])
    }
    return [message_out(r, author=authors.get(r.author_user_id)) for r in rows]
