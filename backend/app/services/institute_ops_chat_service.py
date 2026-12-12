"""Institute ↔ ApplyXAI admin / internal agent chat."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import Institute, User
from backend.app.models.institute_chat import InstituteOpsMessage, InstituteOpsThread
from backend.app.models.monetization import StaffMember

OPS_CHANNELS = frozenset({"admin", "agent"})


def _now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_channel(channel: str) -> str:
    value = (channel or "").strip().lower()
    if value not in OPS_CHANNELS:
        raise AppError("VALIDATION_ERROR", "Channel must be admin or agent.", 422)
    return value


def ensure_thread(db: Session, institute_id: uuid.UUID, channel: str) -> InstituteOpsThread:
    channel = normalize_channel(channel)
    thread = db.scalar(
        select(InstituteOpsThread).where(
            InstituteOpsThread.institute_id == institute_id,
            InstituteOpsThread.channel == channel,
        )
    )
    if thread is None:
        thread = InstituteOpsThread(institute_id=institute_id, channel=channel, last_message_at=_now())
        db.add(thread)
        db.flush()
    return thread


def _add_message(
    db: Session,
    thread: InstituteOpsThread,
    *,
    sender: str,
    body: str,
    meta: dict | None = None,
) -> InstituteOpsMessage:
    text = body.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "Write a message first.", 422)
    msg = InstituteOpsMessage(
        thread_id=thread.id,
        sender=sender,
        kind="text",
        body=text,
        meta=meta or {},
    )
    thread.last_message_at = _now()
    db.add(msg)
    db.flush()
    return msg


def message_out(msg: InstituteOpsMessage) -> dict:
    return {
        "id": str(msg.id),
        "sender": msg.sender,
        "kind": msg.kind,
        "body": msg.body,
        "meta": msg.meta or {},
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def messages_for(db: Session, thread: InstituteOpsThread) -> list[dict]:
    rows = db.scalars(
        select(InstituteOpsMessage)
        .where(InstituteOpsMessage.thread_id == thread.id)
        .order_by(InstituteOpsMessage.created_at)
    ).all()
    return [message_out(m) for m in rows]


def thread_out(db: Session, thread: InstituteOpsThread, institute: Institute | None = None) -> dict:
    if institute is None:
        institute = db.get(Institute, thread.institute_id)
    return {
        "id": str(thread.id),
        "institute_id": str(thread.institute_id),
        "institute_name": institute.name if institute else "",
        "channel": thread.channel,
        "last_message_at": thread.last_message_at.isoformat() if thread.last_message_at else None,
    }


def thread_payload(db: Session, institute: Institute, channel: str) -> dict:
    thread = ensure_thread(db, institute.id, channel)
    return {
        "thread": thread_out(db, thread, institute),
        "messages": messages_for(db, thread),
    }


def _staff_meta(user: User) -> dict:
    return {
        "staff_user_id": str(user.id),
        "staff_name": f"{user.first_name} {user.last_name}".strip() or user.email,
    }


def post_institute_message(
    db: Session, *, institute: Institute, member_user: User, channel: str, body: str,
) -> dict:
    thread = ensure_thread(db, institute.id, channel)
    msg = _add_message(
        db, thread, sender="institute", body=body,
        meta=_staff_meta(member_user),
    )
    from backend.app.services.notification_service import notify

    preview = body.strip()[:140]
    title = f"{institute.name} messaged ApplyXAI"
    if channel == "admin":
        for admin in db.scalars(select(User).where(User.is_admin.is_(True)).limit(20)).all():
            notify(db, admin.id, "support_message", title, preview, f"/admin/support?tab=institutes&institute={institute.id}")
    else:
        for staff in db.scalars(select(StaffMember).limit(40)).all():
            notify(db, staff.user_id, "support_message", title, preview, f"/internal/messages?tab=institutes&institute={institute.id}")
    return {"thread": thread_out(db, thread, institute), "message": message_out(msg)}


def post_platform_message(
    db: Session,
    *,
    institute_id: uuid.UUID,
    channel: str,
    sender: str,
    actor: User,
    body: str,
) -> dict:
    if sender not in {"admin", "agent"}:
        raise AppError("VALIDATION_ERROR", "Invalid sender.", 422)
    channel = normalize_channel(channel)
    if channel == "admin" and sender != "admin":
        raise AppError("FORBIDDEN", "Only admins reply on the admin channel.", 403)
    if channel == "agent" and sender != "agent":
        raise AppError("FORBIDDEN", "Only internal agents reply on the agent channel.", 403)
    institute = db.get(Institute, institute_id)
    if institute is None:
        raise AppError("NOT_FOUND", "Institute not found.", 404)
    thread = ensure_thread(db, institute.id, channel)
    msg = _add_message(db, thread, sender=sender, body=body, meta=_staff_meta(actor))
    from backend.app.services.notification_service import notify
    from backend.app.models import InstituteMember

    preview = body.strip()[:140]
    label = "ApplyXAI admin" if sender == "admin" else "Internal agent"
    for member in db.scalars(
        select(InstituteMember).where(InstituteMember.institute_id == institute.id).limit(20)
    ).all():
        notify(
            db, member.user_id, "support_message",
            f"{label} messaged {institute.name}",
            preview,
            f"/institute/messages?channel={channel}",
        )
    return {"thread": thread_out(db, thread, institute), "message": message_out(msg)}


def inbox_for_channel(db: Session, channel: str, *, limit: int = 100) -> list[dict]:
    channel = normalize_channel(channel)
    threads = db.scalars(
        select(InstituteOpsThread)
        .where(InstituteOpsThread.channel == channel)
        .order_by(InstituteOpsThread.last_message_at.desc())
        .limit(limit)
    ).all()
    items = []
    for thread in threads:
        institute = db.get(Institute, thread.institute_id)
        last = db.scalar(
            select(InstituteOpsMessage)
            .where(InstituteOpsMessage.thread_id == thread.id)
            .order_by(InstituteOpsMessage.created_at.desc())
            .limit(1)
        )
        items.append({
            "thread": thread_out(db, thread, institute),
            "institute": {
                "id": str(thread.institute_id),
                "name": institute.name if institute else "",
                "email": institute.email if institute else "",
            },
            "last_message": message_out(last) if last else None,
            "awaiting_reply": bool(last and last.sender == "institute"),
        })
    return items
