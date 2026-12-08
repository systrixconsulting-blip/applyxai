"""Automated job-board account creation jobs for a candidate."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class JobSiteSignupJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "job_site_signup_jobs"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    site_key: Mapped[str] = mapped_column(String(48), index=True)
    # queued | running | waiting_email_otp | waiting_sms_otp | succeeded | needs_agent | failed
    status: Mapped[str] = mapped_column(String(32), default="queued", server_default="queued", index=True)
    step: Mapped[str] = mapped_column(String(64), default="", server_default="")
    error_summary: Mapped[str] = mapped_column(String(500), default="", server_default="")
    # Temporary encrypted password while the job runs; wiped on terminal states after vault save.
    password_ciphertext: Mapped[str] = mapped_column(Text, default="", server_default="")
    username: Mapped[str] = mapped_column(String(255), default="", server_default="")
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    otp_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    chat_message_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    detail: Mapped[str] = mapped_column(Text, default="", server_default="")  # notes only — never OTP
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
