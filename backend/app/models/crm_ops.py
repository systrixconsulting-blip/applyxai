"""OD-18 / OD-17 operational tables: outreach suppression, staged CRM links, domain outbox."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class InstituteOutreachSuppression(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Cross-channel do-not-contact for institute outreach (email + WhatsApp)."""

    __tablename__ = "institute_outreach_suppressions"

    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("institute_leads.id", ondelete="CASCADE"), nullable=True, index=True
    )
    email_normalized: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    phone_normalized: Mapped[str] = mapped_column(String(32), default="", server_default="", index=True)
    # email | whatsapp | all — "all" blocks every outreach channel for the contact.
    channels: Mapped[str] = mapped_column(String(32), default="all", server_default="all")
    reason: Mapped[str] = mapped_column(String(255), default="", server_default="")
    source: Mapped[str] = mapped_column(String(64), default="admin", server_default="admin")
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", index=True)


class CrmEntityLink(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Staged lead↔company (etc.) identity map — never auto-merges; confirm + rollback only."""

    __tablename__ = "crm_entity_links"

    left_entity_type: Mapped[str] = mapped_column(String(64), index=True)
    left_entity_id: Mapped[str] = mapped_column(String(64), index=True)
    right_entity_type: Mapped[str] = mapped_column(String(64), index=True)
    right_entity_id: Mapped[str] = mapped_column(String(64), index=True)
    # proposed | confirmed | rejected | rolled_back
    status: Mapped[str] = mapped_column(String(32), default="proposed", server_default="proposed", index=True)
    policy_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    meta: Mapped[dict] = mapped_column(JSONType, default=dict)


class DomainOutbox(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Transactional outbox for durable post-commit work (OD-17) — fulfilment, etc."""

    __tablename__ = "domain_outbox"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_domain_outbox_idempotency"),)

    topic: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[dict] = mapped_column(JSONType, default=dict)
    # pending | processing | succeeded | failed
    status: Mapped[str] = mapped_column(String(32), default="pending", server_default="pending", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), default="")
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    available_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_error: Mapped[str] = mapped_column(String(500), default="", server_default="")
