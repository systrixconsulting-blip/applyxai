"""ApplyX Connect — internal collaboration MVP (channels + messages)."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ConnectChannel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "connect_channels"
    __table_args__ = (UniqueConstraint("slug", name="uq_connect_channels_slug"),)

    slug: Mapped[str] = mapped_column(String(64), default="")
    name: Mapped[str] = mapped_column(String(120), default="")
    kind: Mapped[str] = mapped_column(String(32), default="internal")  # internal | candidate_private
    candidate_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)


class ConnectChannelMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "connect_channel_members"
    __table_args__ = (UniqueConstraint("channel_id", "user_id", name="uq_connect_channel_member"),)

    channel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("connect_channels.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(32), default="member")  # owner | member
    is_ai: Mapped[bool] = mapped_column(Boolean, default=False)


class ConnectMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "connect_messages"

    channel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("connect_channels.id", ondelete="CASCADE"), index=True)
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    body: Mapped[str] = mapped_column(Text, default="")
    is_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    is_internal_note: Mapped[bool] = mapped_column(Boolean, default=False)
