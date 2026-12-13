"""Candidate and institute APIs for campus chat (Career Connect)."""

import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_institute_member
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import User
from backend.app.schemas.live_interview import SupportMessageIn
from backend.app.services import chat_attachment_service, institute_chat_service, institute_ops_chat_service

router = APIRouter(prefix="/institute-chat", tags=["institute-chat"])
institute_router = APIRouter(prefix="/institute/chat", tags=["institute-chat"])


@router.get("/thread", summary="Candidate thread with their training institute")
def candidate_thread(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = institute_chat_service.candidate_thread_payload(db, user)
    if data is None:
        return ok({"thread": None, "messages": [], "institute": None})
    db.commit()
    return ok(data)


@router.post("/messages", summary="Candidate sends a message to their institute")
def candidate_send(
    body: SupportMessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("60/hour", "institute-chat-user", str(user.id))
    result = institute_chat_service.post_candidate_message(db, user, body.body, secret=body.secret)
    db.commit()
    return ok(result)


@router.post("/messages/upload", summary="Candidate uploads a chat attachment to institute")
async def candidate_upload(
    file: UploadFile = File(...),
    caption: str = Form(""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("30/hour", "institute-chat-upload", str(user.id))
    pair = institute_chat_service.thread_for_candidate(db, user)
    if pair is None:
        raise AppError("NOT_INSTITUTE_MANAGED", "You are not assigned to a training institute.", 404)
    institute, thread = pair
    data = await file.read()
    msg = institute_chat_service.post_attachment(
        db, thread=thread, sender="user",
        filename=file.filename or "file", content_type=file.content_type or "",
        data=data, caption=caption,
    )
    db.commit()
    return ok({"thread": institute_chat_service.thread_out(db, thread, institute), "message": msg})


@router.get("/attachments/{message_id}", summary="Download an institute-chat attachment")
def candidate_download(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg, rel = institute_chat_service.find_attachment_for_user(db, user, message_id)
    path = chat_attachment_service.absolute_path(rel)
    filename = str((msg.meta or {}).get("filename") or path.name)
    return FileResponse(path, filename=filename, media_type=str((msg.meta or {}).get("mime") or "application/octet-stream"))


@institute_router.get("/unread-count", summary="Unread / awaiting-reply student chats for institute FAB")
def institute_unread(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    items = institute_chat_service.inbox_for_institute(db, institute)
    count = sum(1 for row in items if row.get("awaiting_reply"))
    if count == 0:
        # Fallback: threads whose last message is from the student.
        count = sum(
            1
            for row in items
            if (row.get("last_message") or {}).get("sender") in ("user", "student", "candidate")
        )
    return ok({"count": int(count)})


@institute_router.get("/inbox", summary="Institute inbox of student chats")
def institute_inbox(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok({"items": institute_chat_service.inbox_for_institute(db, institute)})


@institute_router.get("/students/{candidate_id}", summary="Institute chat with one student")
def institute_student_thread(
    candidate_id: uuid.UUID,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    from backend.app.services import institute_service

    if not institute_service.student_on_institute_roster(db, institute.id, candidate_id):
        raise AppError("FORBIDDEN", "That student is not on your campus roster.", 403)
    thread = institute_chat_service.ensure_thread(db, candidate_id, institute.id)
    db.commit()
    return ok({
        "thread": institute_chat_service.thread_out(db, thread, institute),
        "messages": institute_chat_service.messages_for(db, thread),
    })


@institute_router.post("/students/{candidate_id}", summary="Institute sends a message to a student")
def institute_send(
    candidate_id: uuid.UUID,
    body: SupportMessageIn,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, institute, _member = ctx
    limiter.hit("120/hour", "institute-chat-staff", str(user.id))
    result = institute_chat_service.post_institute_message(
        db, institute=institute, member_user=user, candidate_id=candidate_id,
        body=body.body, secret=body.secret,
    )
    db.commit()
    return ok(result)


@institute_router.get("/ops/{channel}", summary="Institute chat with ApplyXAI admin or internal agent")
def institute_ops_thread(
    channel: str,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    data = institute_ops_chat_service.thread_payload(db, institute, channel)
    db.commit()
    return ok(data)


@institute_router.post("/ops/{channel}", summary="Institute sends a message on an ops channel")
def institute_ops_send(
    channel: str,
    body: SupportMessageIn,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, institute, _member = ctx
    limiter.hit("120/hour", "institute-ops-chat", str(user.id))
    result = institute_ops_chat_service.post_institute_message(
        db, institute=institute, member_user=user, channel=channel, body=body.body,
    )
    db.commit()
    return ok(result)
