"""Interviews and offers an internal agent tracks for an assigned candidate after applications go out."""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin

INTERVIEW_STATUSES = ("scheduled", "completed", "cancelled", "no_show")
INTERVIEW_MODES = ("phone", "video", "onsite", "assessment")
OFFER_STATUSES = ("offered", "negotiating", "accepted", "declined", "withdrawn")


class CandidateInterview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "candidate_interviews"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"), index=True)
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    job_title: Mapped[str] = mapped_column(String(300), default="")
    company: Mapped[str] = mapped_column(String(255), default="")
    round_name: Mapped[str] = mapped_column(String(120), default="")
    mode: Mapped[str] = mapped_column(String(24), default="video")
    status: Mapped[str] = mapped_column(String(24), default="scheduled", index=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    interviewer: Mapped[str] = mapped_column(String(255), default="")
    location_or_link: Mapped[str] = mapped_column(String(1024), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class CandidateOffer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "candidate_offers"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"), index=True)
    staff_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    job_title: Mapped[str] = mapped_column(String(300), default="")
    company: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(24), default="offered", index=True)
    compensation: Mapped[str] = mapped_column(String(160), default="")
    offered_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    joining_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
