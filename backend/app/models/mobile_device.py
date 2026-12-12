"""FCM device tokens for Career Connect push notifications."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class MobileDevice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "mobile_devices"
    __table_args__ = (UniqueConstraint("fcm_token", name="uq_mobile_devices_fcm_token"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    fcm_token: Mapped[str] = mapped_column(String(512))
    platform: Mapped[str] = mapped_column(String(32), default="android")
    app_id: Mapped[str] = mapped_column(String(64), default="career-connect", server_default="career-connect")
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
