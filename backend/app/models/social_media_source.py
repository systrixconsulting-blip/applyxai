"""Admin catalogue of social media groups/channels used as job sources."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, UTCDateTime


class SocialMediaSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Facebook / Instagram / Telegram / LinkedIn groups & channels pending admin approval."""

    __tablename__ = "social_media_sources"
    __table_args__ = (UniqueConstraint("url_key", name="uq_social_media_sources_url_key"),)

    platform: Mapped[str] = mapped_column(String(32), index=True, default="")
    source_kind: Mapped[str] = mapped_column(String(32), default="group")  # group | channel | page
    name: Mapped[str] = mapped_column(String(255), default="")
    url: Mapped[str] = mapped_column(String(1024), default="")
    url_key: Mapped[str] = mapped_column(String(512), default="", index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)  # pending|approved|rejected
    notes: Mapped[str] = mapped_column(Text, default="")
    attestation: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    rejection_reason: Mapped[str] = mapped_column(String(500), default="")
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
