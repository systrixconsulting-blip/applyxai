"""Campus chat: candidate ↔ institute, and institute ↔ admin / internal agent."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class InstituteSupportThread(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_support_threads"
    __table_args__ = (
        UniqueConstraint("candidate_user_id", "institute_id", name="uq_institute_support_candidate_institute"),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    last_message_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class InstituteSupportMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_support_messages"

    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_support_threads.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(16), default="user")  # user, institute, system
    kind: Mapped[str] = mapped_column(String(32), default="text")  # text, secret, attachment
    body: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    __table_args__ = (Index("ix_institute_support_messages_thread_created", "thread_id", "created_at"),)


class InstituteOpsThread(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One thread per campus channel: admin | agent."""

    __tablename__ = "institute_ops_threads"
    __table_args__ = (
        UniqueConstraint("institute_id", "channel", name="uq_institute_ops_institute_channel"),
    )

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(16))  # admin, agent
    last_message_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


class InstituteOpsMessage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_ops_messages"

    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_ops_threads.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(16), default="institute")  # institute, admin, agent, system
    kind: Mapped[str] = mapped_column(String(32), default="text")
    body: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict | None] = mapped_column(JSONType, nullable=True)

    __table_args__ = (Index("ix_institute_ops_messages_thread_created", "thread_id", "created_at"),)
