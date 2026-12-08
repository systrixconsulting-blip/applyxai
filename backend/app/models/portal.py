"""Global employer portals, company trust, account tasks, mail log, admin platform accounts."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class EmployerPortal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "employer_portals"
    __table_args__ = (
        UniqueConstraint("host", "ats_type", "ats_tenant", name="uq_employer_portal_host_ats"),
    )

    host: Mapped[str] = mapped_column(String(255), index=True)
    company_key: Mapped[str] = mapped_column(String(255), default="", server_default="", index=True)
    company_name: Mapped[str] = mapped_column(String(255), default="", server_default="")
    ats_type: Mapped[str] = mapped_column(String(64), default="custom", server_default="custom", index=True)
    ats_tenant: Mapped[str] = mapped_column(String(255), default="", server_default="")
    career_url: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    account_policy: Mapped[str] = mapped_column(String(32), default="unknown", server_default="unknown")
    status: Mapped[str] = mapped_column(String(32), default="discovered", server_default="discovered", index=True)
    permission_status: Mapped[str] = mapped_column(String(32), default="pending_review", server_default="pending_review")
    permission_basis: Mapped[str] = mapped_column(String(500), default="", server_default="")
    terms_reference: Mapped[str] = mapped_column(String(500), default="", server_default="")
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    review_due_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    suspension_reason: Mapped[str] = mapped_column(String(255), default="", server_default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    destination_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("application_destinations.id", ondelete="SET NULL"))
    job_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("job_sources.id", ondelete="SET NULL"))
    needs_email_verification: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    captcha_seen: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    known_fields: Mapped[list] = mapped_column(JSONType, default=list)
    success_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    fail_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    discovered_via: Mapped[str] = mapped_column(String(64), default="", server_default="")
    first_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class CompanyTrust(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "company_trusts"

    company_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), default="", server_default="")
    company_domain: Mapped[str] = mapped_column(String(255), default="", server_default="")
    verdict: Mapped[str] = mapped_column(String(16), default="review", server_default="review", index=True)
    trust_score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    domain_age_days: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    uses_free_mail: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    registry_match: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    red_flags: Mapped[list] = mapped_column(JSONType, default=list)
    positive_signals: Mapped[list] = mapped_column(JSONType, default=list)
    evidence_json: Mapped[dict] = mapped_column(JSONType, default=dict)
    summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class JobVerification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Strict check of one job posting and its company: genuine (green), doubt (yellow) or scam (red)."""

    __tablename__ = "job_verifications"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, index=True)
    verdict: Mapped[str] = mapped_column(String(16), default="doubt", server_default="doubt", index=True)
    score: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    red_flags: Mapped[list] = mapped_column(JSONType, default=list)
    positive_signals: Mapped[list] = mapped_column(JSONType, default=list)
    summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    fingerprint: Mapped[str] = mapped_column(String(64), default="", server_default="")
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    # The agent's call on a doubtful job: "" (none yet), "approved" or "rejected".
    decision: Mapped[str] = mapped_column(String(16), default="", server_default="")
    decision_note: Mapped[str] = mapped_column(String(500), default="", server_default="")
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # The AI company review that went into this verdict (see CompanyAiReview); empty until one exists.
    ai_review_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ai_summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    ai_confidence: Mapped[int | None] = mapped_column(Integer)
    ai_company_type: Mapped[str] = mapped_column(String(32), default="", server_default="")


class CompanyAiReview(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """What the platform AI concluded about one employer. One review per company, reused for every job it posts."""

    __tablename__ = "company_ai_reviews"

    company_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), default="", server_default="")
    verdict: Mapped[str] = mapped_column(String(16), default="doubt", server_default="doubt")
    confidence: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    legitimacy: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    recognised: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    company_type: Mapped[str] = mapped_column(String(32), default="unknown", server_default="unknown")
    official_domains: Mapped[list] = mapped_column(JSONType, default=list)
    reasons: Mapped[list] = mapped_column(JSONType, default=list)
    red_flags: Mapped[list] = mapped_column(JSONType, default=list)
    summary: Mapped[str] = mapped_column(Text, default="", server_default="")
    model: Mapped[str] = mapped_column(String(64), default="", server_default="")
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class PortalAccountTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "portal_account_tasks"
    __table_args__ = (
        UniqueConstraint("candidate_user_id", "portal_id", name="uq_portal_account_task_candidate_portal"),
    )

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    portal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employer_portals.id", ondelete="CASCADE"), index=True)
    job_ids: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(32), default="needed", server_default="needed", index=True)
    assigned_agent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    username: Mapped[str] = mapped_column(String(255), default="", server_default="")
    password_ciphertext: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_via: Mapped[str] = mapped_column(String(32), default="manual", server_default="manual")
    consent_version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    blocked_reason: Mapped[str] = mapped_column(String(255), default="", server_default="")
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class ApplicationEmailLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "application_email_logs"

    candidate_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), index=True)
    to_email: Mapped[str] = mapped_column(String(255), default="")
    subject: Mapped[str] = mapped_column(String(500), default="")
    body_hash: Mapped[str] = mapped_column(String(64), default="", server_default="")
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    attachment_name: Mapped[str] = mapped_column(String(255), default="", server_default="")
    resume_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"))
    message_id: Mapped[str] = mapped_column(String(255), default="", server_default="")
    status: Mapped[str] = mapped_column(String(32), default="queued", server_default="queued", index=True)
    error_message: Mapped[str] = mapped_column(Text, default="", server_default="")


class AdminPlatformAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "admin_platform_accounts"
    __table_args__ = (
        UniqueConstraint("platform", name="uq_admin_platform_account"),
    )

    platform: Mapped[str] = mapped_column(String(32), index=True)
    username: Mapped[str] = mapped_column(String(255), default="")
    username_ciphertext: Mapped[str] = mapped_column(Text, default="")
    password_ciphertext: Mapped[str] = mapped_column(Text, default="")
    session_ciphertext: Mapped[str] = mapped_column(Text, default="")
    mfa_ciphertext: Mapped[str] = mapped_column(Text, default="")
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
