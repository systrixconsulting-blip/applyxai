"""Candidate support chat with the admin team."""

import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import User
from backend.app.schemas.live_interview import SupportMessageIn
from backend.app.services import chat_attachment_service, support_service
from backend.app.services.payments import PaymentProvider, get_payment_provider

router = APIRouter(prefix="/support", tags=["support"])


@router.get("/thread", summary="This candidate's conversation with support")
def my_thread(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thread = support_service.ensure_thread(db, user.id)
    payload = {
        "thread": support_service.thread_out(db, thread, user),
        "messages": support_service.messages_for(db, thread),
        "agents": support_service.agent_names(db, user.id),
    }
    db.commit()  # persist any secret wipes applied while reading
    return ok(payload)


@router.post("/messages", summary="Send a support message")
def post_message(body: SupportMessageIn, user: User = Depends(get_current_user), db: Session = Depends(get_db),
                 limiter: RateLimiter = Depends(get_rate_limiter)):
    limiter.hit("60/hour", "support-message", str(user.id))
    result = support_service.post_user_message(db, user, body.body, secret=body.secret)
    db.commit()
    return ok(result)


@router.post("/messages/upload", summary="Upload a chat attachment")
async def upload_message(
    file: UploadFile = File(...),
    caption: str = Form(""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("30/hour", "support-upload", str(user.id))
    data = await file.read()
    result = support_service.post_user_attachment(
        db, user, filename=file.filename or "file", content_type=file.content_type or "",
        data=data, caption=caption,
    )
    db.commit()
    return ok(result)


@router.get("/attachments/{message_id}", summary="Download a support chat attachment")
def download_attachment(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg, rel = support_service.find_support_attachment(db, user, message_id)
    path = chat_attachment_service.absolute_path(rel)
    filename = str((msg.meta or {}).get("filename") or path.name)
    return FileResponse(
        path, filename=filename,
        media_type=str((msg.meta or {}).get("mime") or "application/octet-stream"),
    )


class AnswerIn(BaseModel):
    key: str = Field(min_length=1, max_length=64)
    answer: str = Field(max_length=2000)


class AnswerRequestIn(BaseModel):
    answers: list[AnswerIn] = Field(min_length=1, max_length=20)


@router.post("/answer-requests/{message_id}", summary="Answer the questions your agent asked in the chat")
def answer_request(message_id: uuid.UUID, body: AnswerRequestIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db), limiter: RateLimiter = Depends(get_rate_limiter)):
    from backend.app.services import application_preparation_service as preparations

    limiter.hit("60/hour", "support-answer-request", str(user.id))
    preparations.answer_in_chat(db, user, message_id, [a.model_dump() for a in body.answers])
    db.commit()
    thread = support_service.ensure_thread(db, user.id)
    return ok({"messages": support_service.messages_for(db, thread)})


@router.post("/live-interview-request", summary="Start a live interview (included in plan — no purchase)")
def request_token(user: User = Depends(get_current_user), db: Session = Depends(get_db),
                  provider: PaymentProvider = Depends(get_payment_provider),
                  limiter: RateLimiter = Depends(get_rate_limiter)):
    limiter.hit("10/hour", "live-interview-request", str(user.id))
    result = support_service.request_live_interview(db, user, provider)
    db.commit()
    return ok(result)
