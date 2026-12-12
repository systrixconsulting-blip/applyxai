"""Public campus contact form submissions, scoped per institute."""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from backend.app.models.institute import Institute


class InstituteContactRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Message left on a campus public contact page."""

    __tablename__ = "institute_contact_requests"

    institute_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institutes.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), default="")
    email: Mapped[str] = mapped_column(String(320), default="", index=True)
    phone: Mapped[str] = mapped_column(String(40), default="")
    subject: Mapped[str] = mapped_column(String(160), default="")
    message: Mapped[str] = mapped_column(Text, default="")
    # new | read | archived
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    hostname: Mapped[str] = mapped_column(String(253), default="")
    source_ip: Mapped[str] = mapped_column(String(64), default="")

    institute: Mapped[Institute] = relationship()
