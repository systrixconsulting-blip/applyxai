"""ApplyX Connect API — ENABLE_APPLYX_CONNECT."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_admin
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services import connect_service

router = APIRouter(prefix="/connect", tags=["connect"])


class ChannelCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = "internal"
    candidate_user_id: uuid.UUID | None = None
    member_user_ids: list[uuid.UUID] = Field(default_factory=list)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=8000)
    is_internal_note: bool = False


@router.get("/channels")
def list_channels(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": connect_service.list_channels(db, user)})


@router.post("/channels")
def create_channel(body: ChannelCreateIn, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    ch = connect_service.create_channel(
        db,
        user,
        name=body.name,
        kind=body.kind,
        candidate_user_id=body.candidate_user_id,
        member_user_ids=body.member_user_ids,
    )
    db.commit()
    return ok(ch)


@router.post("/channels/{channel_id}/archive")
def archive_channel(channel_id: uuid.UUID, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    ch = connect_service.archive_channel(db, user, channel_id)
    db.commit()
    return ok(ch)


@router.get("/channels/{channel_id}/messages")
def list_messages(channel_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": connect_service.list_messages(db, user, channel_id)})


@router.post("/channels/{channel_id}/messages")
def post_message(
    channel_id: uuid.UUID,
    body: MessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg = connect_service.post_message(
        db, user, channel_id, body=body.body, is_internal_note=body.is_internal_note
    )
    db.commit()
    return ok(msg)
