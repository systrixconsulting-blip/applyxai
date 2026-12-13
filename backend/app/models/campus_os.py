"""Campus OS Learning / Growth / Commerce entities (institute-scoped)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin


class InstituteLocation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_locations"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    address_line: Mapped[str] = mapped_column(String(255), default="")
    city: Mapped[str] = mapped_column(String(100), default="")
    state: Mapped[str] = mapped_column(String(100), default="")
    postal_code: Mapped[str] = mapped_column(String(16), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    hostname: Mapped[str] = mapped_column(String(253), default="")
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)


class InstituteTrainer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_trainers"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_locations.id", ondelete="SET NULL"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    trainer_code: Mapped[str] = mapped_column(String(64), default="", index=True)
    first_name: Mapped[str] = mapped_column(String(80), default="")
    middle_name: Mapped[str] = mapped_column(String(80), default="")
    last_name: Mapped[str] = mapped_column(String(80), default="")
    name: Mapped[str] = mapped_column(String(120), default="")
    title: Mapped[str] = mapped_column(String(120), default="")
    bio: Mapped[str] = mapped_column(Text, default="")
    photo_url: Mapped[str] = mapped_column(String(500), default="")
    email: Mapped[str] = mapped_column(String(320), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    # Nested tabs: address, professional, education, skills, certifications, capabilities,
    # availability, assignments, employment, compensation, documents, portal
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteCourse(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_courses"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_locations.id", ondelete="SET NULL"), index=True)
    slug: Mapped[str] = mapped_column(String(120), default="", index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    duration_label: Mapped[str] = mapped_column(String(80), default="")
    fee_cents: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    cover_url: Mapped[str] = mapped_column(String(500), default="")
    video_url: Mapped[str] = mapped_column(String(500), default="")
    brochure_pdf_url: Mapped[str] = mapped_column(String(500), default="")
    # [{id, kind: image|video|pdf, url, name}]
    attachments: Mapped[list] = mapped_column(JSONType, default=list)
    course_code: Mapped[str] = mapped_column(String(64), default="", index=True)
    category: Mapped[str] = mapped_column(String(120), default="")
    subcategory: Mapped[str] = mapped_column(String(120), default="")
    course_type: Mapped[str] = mapped_column(String(64), default="")
    level: Mapped[str] = mapped_column(String(64), default="")
    visibility: Mapped[str] = mapped_column(String(16), default="public")
    # Nested tabs: delivery, eligibility, curriculum, fees, trainers, certification, career, applyxai, admin
    details: Mapped[dict] = mapped_column(JSONType, default=dict)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    trainer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_trainers.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)


class InstituteBatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_batches"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_courses.id", ondelete="CASCADE"), index=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_locations.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    starts_on: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ends_on: Mapped[datetime | None] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(16), default="upcoming", index=True)


class InstituteBatchEnrollment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_batch_enrollments"
    __table_args__ = (UniqueConstraint("batch_id", "user_id", name="uq_batch_enrollment_user"),)

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_batches.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_courses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)


class InstituteAttendance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_attendance"
    __table_args__ = (UniqueConstraint("batch_id", "user_id", "session_date", name="uq_attendance_day"),)

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_batches.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_date: Mapped[str] = mapped_column(String(10), default="")  # YYYY-MM-DD
    present: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str] = mapped_column(String(255), default="")


class InstituteLiveClass(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_live_classes"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_courses.id", ondelete="SET NULL"), index=True)
    batch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_batches.id", ondelete="SET NULL"), index=True)
    trainer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_trainers.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), default="")
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    join_url: Mapped[str] = mapped_column(String(500), default="")
    zoom_meeting_id: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="scheduled", index=True)
    invitee_user_ids: Mapped[list] = mapped_column(JSONType, default=list)
    agenda: Mapped[str] = mapped_column(Text, default="")
    meeting_mode: Mapped[str] = mapped_column(String(16), default="online")  # online|offline|hybrid


class InstituteAssessment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_assessments"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_courses.id", ondelete="SET NULL"), index=True)
    batch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_batches.id", ondelete="SET NULL"), index=True)
    trainer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_trainers.id", ondelete="SET NULL"), index=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_locations.id", ondelete="SET NULL"), index=True)
    assessment_code: Mapped[str] = mapped_column(String(64), default="", index=True)
    assessment_type: Mapped[str] = mapped_column(String(64), default="")
    category: Mapped[str] = mapped_column(String(120), default="")
    difficulty: Mapped[str] = mapped_column(String(32), default="")
    language: Mapped[str] = mapped_column(String(40), default="English")
    title: Mapped[str] = mapped_column(String(200), default="")
    instructions: Mapped[str] = mapped_column(Text, default="")
    pass_percent: Mapped[int] = mapped_column(Integer, default=50)
    time_limit_minutes: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=1)
    total_marks: Mapped[int] = mapped_column(Integer, default=0)
    shuffle_questions: Mapped[bool] = mapped_column(Boolean, default=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteAssessmentQuestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_assessment_questions"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_assessments.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    question_type: Mapped[str] = mapped_column(String(40), default="mcq")
    prompt: Mapped[str] = mapped_column(Text, default="")
    choices: Mapped[list] = mapped_column(JSONType, default=list)  # [{id, text}]
    correct_choice_ids: Mapped[list] = mapped_column(JSONType, default=list)
    points: Mapped[int] = mapped_column(Integer, default=1)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteAssessmentAttempt(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_assessment_attempts"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    assessment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_assessments.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    answers: Mapped[dict] = mapped_column(JSONType, default=dict)
    score_percent: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    submitted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String(16), default="in_progress", index=True)


class InstituteCertificateTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_certificate_templates"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="Default")
    title_line: Mapped[str] = mapped_column(String(200), default="Certificate of Completion")
    subtitle: Mapped[str] = mapped_column(String(255), default="")
    signatory_name: Mapped[str] = mapped_column(String(120), default="")
    signatory_title: Mapped[str] = mapped_column(String(120), default="")
    secondary_signatory_name: Mapped[str] = mapped_column(String(120), default="")
    secondary_signatory_title: Mapped[str] = mapped_column(String(120), default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    logo_url: Mapped[str] = mapped_column(String(500), default="")
    seal_url: Mapped[str] = mapped_column(String(500), default="")
    accent_color: Mapped[str] = mapped_column(String(16), default="#284878")
    footer_text: Mapped[str] = mapped_column(String(255), default="")
    show_qr: Mapped[bool] = mapped_column(Boolean, default=True)
    show_verify_url: Mapped[bool] = mapped_column(Boolean, default=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteCertificate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_certificates"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    template_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_certificate_templates.id", ondelete="SET NULL"))
    course_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_courses.id", ondelete="SET NULL"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    public_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    certificate_number: Mapped[str] = mapped_column(String(64), default="")
    student_name: Mapped[str] = mapped_column(String(120), default="")
    course_title: Mapped[str] = mapped_column(String(200), default="")
    grade: Mapped[str] = mapped_column(String(40), default="")
    score_percent: Mapped[int] = mapped_column(Integer, default=0)
    completion_date: Mapped[str] = mapped_column(String(20), default="")
    validity: Mapped[str] = mapped_column(String(80), default="")
    batch_name: Mapped[str] = mapped_column(String(120), default="")
    trainer_name: Mapped[str] = mapped_column(String(120), default="")
    duration_text: Mapped[str] = mapped_column(String(80), default="")
    skills_text: Mapped[str] = mapped_column(String(500), default="")
    remarks: Mapped[str] = mapped_column(Text, default="")
    issued_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoke_reason: Mapped[str] = mapped_column(String(255), default="")
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), default="issued", index=True)
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteBlogPost(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_blog_posts"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    slug: Mapped[str] = mapped_column(String(160), default="", index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    excerpt: Mapped[str] = mapped_column(Text, default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    cover_url: Mapped[str] = mapped_column(String(500), default="")
    author_name: Mapped[str] = mapped_column(String(120), default="")
    category: Mapped[str] = mapped_column(String(80), default="")
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)  # draft|scheduled|published|archived
    seo_title: Mapped[str] = mapped_column(String(200), default="")
    seo_description: Mapped[str] = mapped_column(String(320), default="")
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # tags, gallery [{url,alt}], featured, allow_comments
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteLegalPage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_legal_pages"
    __table_args__ = (UniqueConstraint("institute_id", "page_key", name="uq_institute_legal_page"),)

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    page_key: Mapped[str] = mapped_column(String(32), default="")  # privacy|terms|refund
    title: Mapped[str] = mapped_column(String(200), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    version: Mapped[str] = mapped_column(String(32), default="1.0")
    effective_on: Mapped[str] = mapped_column(String(32), default="")  # YYYY-MM-DD
    last_reviewed_on: Mapped[str] = mapped_column(String(32), default="")
    legal_entity_name: Mapped[str] = mapped_column(String(200), default="")
    jurisdiction: Mapped[str] = mapped_column(String(120), default="")
    contact_email: Mapped[str] = mapped_column(String(200), default="")
    contact_phone: Mapped[str] = mapped_column(String(40), default="")
    seo_title: Mapped[str] = mapped_column(String(200), default="")
    seo_description: Mapped[str] = mapped_column(String(320), default="")
    details: Mapped[dict] = mapped_column(JSONType, default=dict)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)


class InstituteSocialAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_social_accounts"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    network: Mapped[str] = mapped_column(String(32), default="")  # linkedin|facebook|instagram|x
    account_name: Mapped[str] = mapped_column(String(200), default="")
    external_id: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(16), default="connected", index=True)
    token_ciphertext: Mapped[str] = mapped_column(Text, default="")
    refresh_ciphertext: Mapped[str] = mapped_column(Text, default="")
    token_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_error: Mapped[str] = mapped_column(String(500), default="")
    connected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class InstituteSocialPost(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_social_posts"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text, default="")
    variants: Mapped[dict] = mapped_column(JSONType, default=dict)
    media_urls: Mapped[list] = mapped_column(JSONType, default=list)
    scheduled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    # draft|pending_approval|approved|scheduled|publishing|published|partial|failed
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)


class InstituteSocialDelivery(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_social_deliveries"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    post_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_social_posts.id", ondelete="CASCADE"), index=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institute_social_accounts.id", ondelete="CASCADE"), index=True)
    network: Mapped[str] = mapped_column(String(32), default="")
    variant_text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="queued", index=True)
    external_post_id: Mapped[str] = mapped_column(String(128), default="")
    error: Mapped[str] = mapped_column(String(500), default="")
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class InstituteEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_events"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_locations.id", ondelete="SET NULL"))
    event_code: Mapped[str] = mapped_column(String(64), default="", index=True)
    event_type: Mapped[str] = mapped_column(String(64), default="")
    category: Mapped[str] = mapped_column(String(120), default="")
    slug: Mapped[str] = mapped_column(String(160), default="", index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    body_html: Mapped[str] = mapped_column(Text, default="")
    cover_url: Mapped[str] = mapped_column(String(500), default="")
    meeting_url: Mapped[str] = mapped_column(String(500), default="")
    venue: Mapped[str] = mapped_column(String(255), default="")
    starts_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    ends_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    capacity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteReferralCode(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_referral_codes"
    __table_args__ = (UniqueConstraint("institute_id", "code", name="uq_institute_referral_code"),)

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(40), default="")
    label: Mapped[str] = mapped_column(String(120), default="")
    partner_name: Mapped[str] = mapped_column(String(120), default="")
    uses: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class InstituteFeePlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_fee_plans"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_courses.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    total_cents: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    installment_count: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)


class InstituteStudentFee(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_student_fees"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    fee_plan_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_fee_plans.id", ondelete="SET NULL"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("institute_courses.id", ondelete="SET NULL"))
    label: Mapped[str] = mapped_column(String(160), default="")
    amount_cents: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    due_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    refunded_cents: Mapped[int] = mapped_column(Integer, default=0)
    refund_note: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(16), default="due", index=True)  # due|paid|overdue|refunded|partial_refund
    provider_payment_id: Mapped[str] = mapped_column(String(128), default="")


class InstituteDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_documents"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    doc_type: Mapped[str] = mapped_column(String(40), default="")
    file_url: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)  # active|archived|expired
    issued_on: Mapped[str] = mapped_column(String(10), default="")  # YYYY-MM-DD
    expires_on: Mapped[str] = mapped_column(String(10), default="")
    visibility: Mapped[str] = mapped_column(String(32), default="staff")  # staff|student|parent|all
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # tags, notes, file_name, file_kind, shared_with_parent
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteParentLink(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_parent_links"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    student_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    guardian_name: Mapped[str] = mapped_column(String(120), default="")
    guardian_email: Mapped[str] = mapped_column(String(320), default="")
    guardian_phone: Mapped[str] = mapped_column(String(40), default="")
    relationship: Mapped[str] = mapped_column(String(40), default="guardian")  # father|mother|guardian|other
    access_token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    # address, city, state, postal_code, alt_phone, notes, is_primary_contact, notify_email, notify_sms
    details: Mapped[dict] = mapped_column(JSONType, default=dict)


class InstituteMediaAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_media_assets"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="image", index=True)  # image|video
    url: Mapped[str] = mapped_column(String(500), default="")
    title: Mapped[str] = mapped_column(String(160), default="")
    alt: Mapped[str] = mapped_column(String(200), default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class InstituteRole(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_roles"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    permissions: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)


class InstituteAuditEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_audit_events"

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="CASCADE"), index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(80), default="", index=True)
    target: Mapped[str] = mapped_column(String(160), default="")
    meta: Mapped[dict] = mapped_column(JSONType, default=dict)
