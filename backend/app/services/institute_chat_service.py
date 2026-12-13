"""Candidate ↔ training institute chat channel."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import Institute, User
from backend.app.models.institute import InstituteAssignment, InstituteMember
from backend.app.models.institute_chat import InstituteSupportMessage, InstituteSupportThread
from backend.app.services import chat_attachment_service, chat_secret_service, institute_service


def _now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_thread(db: Session, candidate_id: uuid.UUID, institute_id: uuid.UUID) -> InstituteSupportThread:
    thread = db.scalar(
        select(InstituteSupportThread).where(
            InstituteSupportThread.candidate_user_id == candidate_id,
            InstituteSupportThread.institute_id == institute_id,
        )
    )
    if thread is None:
        thread = InstituteSupportThread(
            candidate_user_id=candidate_id,
            institute_id=institute_id,
            last_message_at=_now(),
        )
        db.add(thread)
        db.flush()
    return thread


def thread_for_candidate(db: Session, user: User) -> tuple[Institute, InstituteSupportThread] | None:
    campus = institute_service.roster_institute_for_user(db, user.id)
    if campus is None:
        return None
    return campus, ensure_thread(db, user.id, campus.id)


def _assert_student_on_roster(db: Session, institute: Institute, candidate_id: uuid.UUID) -> None:
    if not institute_service.student_on_institute_roster(db, institute.id, candidate_id):
        raise AppError("FORBIDDEN", "That student is not on your campus roster.", 403)


def _add_message(
    db: Session,
    thread: InstituteSupportThread,
    *,
    sender: str,
    kind: str,
    body: str,
    meta: dict | None = None,
) -> InstituteSupportMessage:
    msg = InstituteSupportMessage(
        thread_id=thread.id, sender=sender, kind=kind, body=body, meta=meta or {},
    )
    thread.last_message_at = _now()
    db.add(msg)
    db.flush()
    return msg


def message_out(msg: InstituteSupportMessage) -> dict:
    secret = chat_secret_service.apply_secret_policy(msg, persist=True)
    return {
        "id": str(msg.id),
        "sender": msg.sender,
        "kind": secret["kind"],
        "body": secret["body"],
        "meta": secret["meta"],
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def messages_for(db: Session, thread: InstituteSupportThread) -> list[dict]:
    rows = db.scalars(
        select(InstituteSupportMessage)
        .where(InstituteSupportMessage.thread_id == thread.id)
        .order_by(InstituteSupportMessage.created_at)
    ).all()
    return [message_out(m) for m in rows]


def thread_out(db: Session, thread: InstituteSupportThread, institute: Institute | None = None) -> dict:
    if institute is None:
        institute = db.get(Institute, thread.institute_id)
    return {
        "id": str(thread.id),
        "institute_id": str(thread.institute_id),
        "institute_name": institute.name if institute else "",
        "candidate_user_id": str(thread.candidate_user_id),
        "last_message_at": thread.last_message_at.isoformat() if thread.last_message_at else None,
    }


def candidate_thread_payload(db: Session, user: User) -> dict | None:
    pair = thread_for_candidate(db, user)
    if pair is None:
        return None
    institute, thread = pair
    return {
        "thread": thread_out(db, thread, institute),
        "messages": messages_for(db, thread),
        "institute": {"id": str(institute.id), "name": institute.name},
    }


def post_candidate_message(db: Session, user: User, body: str, *, secret: bool = False) -> dict:
    pair = thread_for_candidate(db, user)
    if pair is None:
        raise AppError("NOT_INSTITUTE_MANAGED", "You are not assigned to a training institute.", 404)
    institute, thread = pair
    text = body.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "Write a message first.", 422)
    kind = "secret" if secret else "text"
    meta = chat_secret_service.secret_meta() if secret else {}
    msg = _add_message(db, thread, sender="user", kind=kind, body=text, meta=meta or None)
    from backend.app.services.notification_service import notify

    name = f"{user.first_name} {user.last_name}".strip() or user.email
    preview = text[:140] if not secret else "New secure message"
    for member in db.scalars(
        select(InstituteMember).where(
            InstituteMember.institute_id == institute.id,
            InstituteMember.status == "active",
        ).limit(40)
    ).all():
        notify(
            db, member.user_id, "support_message",
            f"{name} messaged the institute", preview,
            f"/institute/messages?channel=students&student={user.id}",
        )
    return {"thread": thread_out(db, thread, institute), "message": message_out(msg)}


def post_institute_message(
    db: Session, *, institute: Institute, member_user: User, candidate_id: uuid.UUID, body: str, secret: bool = False,
) -> dict:
    _assert_student_on_roster(db, institute, candidate_id)
    text = body.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "Write a message first.", 422)
    thread = ensure_thread(db, candidate_id, institute.id)
    kind = "secret" if secret else "text"
    staff_name = f"{member_user.first_name} {member_user.last_name}".strip() or member_user.email
    meta = chat_secret_service.secret_meta({
        "staff_user_id": str(member_user.id),
        "staff_name": staff_name,
    }) if secret else {
        "staff_user_id": str(member_user.id),
        "staff_name": staff_name,
    }
    msg = _add_message(db, thread, sender="institute", kind=kind, body=text, meta=meta)

    from backend.app.services.notification_service import notify
    from backend.app.services import mobile_push_service

    preview = text[:140] if not secret else "New secure message"
    link = "/app/messages?channel=campus"
    notify(
        db, candidate_id, "support_message",
        f"Message from {institute.name}", preview, link,
    )
    mobile_push_service.notify_user(
        db,
        candidate_id,
        title=f"Message from {institute.name}",
        body=preview,
        data={
            "link": link,
            "deeplink": "careerconnect://chat/institute",
            "event": "institute_chat",
        },
    )
    return {"thread": thread_out(db, thread, institute), "message": message_out(msg)}


def post_attachment(
    db: Session,
    *,
    thread: InstituteSupportThread,
    sender: str,
    filename: str,
    content_type: str,
    data: bytes,
    caption: str = "",
    extra_meta: dict | None = None,
) -> dict:
    stored = chat_attachment_service.save_attachment(
        channel="institute", thread_id=thread.id, filename=filename, content_type=content_type, data=data,
    )
    meta = {**stored, **(extra_meta or {})}
    body = (caption or "").strip() or stored["filename"]
    msg = _add_message(db, thread, sender=sender, kind="attachment", body=body, meta=meta)
    return message_out(msg)


def find_attachment_for_user(db: Session, user: User, message_id: uuid.UUID) -> tuple[InstituteSupportMessage, str]:
    msg = db.get(InstituteSupportMessage, message_id)
    if msg is None or msg.kind != "attachment":
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    thread = db.get(InstituteSupportThread, msg.thread_id)
    if thread is None:
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    # Candidate or institute member of that campus.
    if thread.candidate_user_id != user.id:
        from backend.app.services.institute_service import membership_for
        try:
            institute, _member = membership_for(db, user)
        except AppError:
            raise AppError("FORBIDDEN", "You cannot download that file.", 403)
        if institute.id != thread.institute_id:
            raise AppError("FORBIDDEN", "You cannot download that file.", 403)
    rel = str((msg.meta or {}).get("storage_path") or "")
    if not rel:
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    return msg, rel


def _candidate_card(db: Session, user_id: uuid.UUID, assignment: InstituteAssignment | None = None) -> dict:
    candidate = db.get(User, user_id)
    name = ""
    email = ""
    if candidate is not None:
        name = f"{candidate.first_name} {candidate.last_name}".strip()
        email = candidate.email or ""
    if assignment is not None:
        email = email or assignment.candidate_email or ""
        if not name:
            name = assignment.candidate_email or ""
    return {
        "id": str(user_id),
        "email": email,
        "name": name,
        "assignment_id": str(assignment.id) if assignment else None,
        "assignment_status": assignment.status.value if assignment and hasattr(assignment.status, "value") else (
            str(assignment.status) if assignment else None
        ),
    }


def inbox_for_institute(db: Session, institute: Institute) -> list[dict]:
    """Threads plus roster students so staff can start chats without waiting for the student."""
    threads = db.scalars(
        select(InstituteSupportThread)
        .where(InstituteSupportThread.institute_id == institute.id)
        .order_by(InstituteSupportThread.last_message_at.desc().nullslast())
        .limit(100)
    ).all()
    by_user: dict[str, dict] = {}
    for thread in threads:
        assignment = institute_service.roster_assignment_for_student(
            db, institute.id, thread.candidate_user_id,
        )
        last = db.scalar(
            select(InstituteSupportMessage)
            .where(InstituteSupportMessage.thread_id == thread.id)
            .order_by(InstituteSupportMessage.created_at.desc())
            .limit(1)
        )
        key = str(thread.candidate_user_id)
        by_user[key] = {
            "thread": thread_out(db, thread, institute),
            "candidate": _candidate_card(db, thread.candidate_user_id, assignment),
            "last_message": message_out(last) if last else None,
        }

    roster = db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.status.in_(institute_service.CHAT_ROSTER_STATUSES),
            InstituteAssignment.student_user_id.is_not(None),
        ).order_by(InstituteAssignment.created_at.desc()).limit(200)
    ).all()
    for assignment in roster:
        uid = assignment.student_user_id
        if uid is None:
            continue
        key = str(uid)
        if key in by_user:
            # Keep richer assignment metadata on existing threads
            by_user[key]["candidate"] = _candidate_card(db, uid, assignment)
            continue
        by_user[key] = {
            "thread": {
                "id": None,
                "institute_id": str(institute.id),
                "institute_name": institute.name,
                "candidate_user_id": key,
                "last_message_at": None,
            },
            "candidate": _candidate_card(db, uid, assignment),
            "last_message": None,
        }

    items = list(by_user.values())
    items.sort(
        key=lambda row: row.get("thread", {}).get("last_message_at") or "",
        reverse=True,
    )
    return items
