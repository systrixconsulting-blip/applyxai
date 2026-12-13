"""Copy campus data from vadithya449@gmail.com institute onto innttdata@gmail.com institute.

Requires the destination institute to already exist (does not create accounts or change passwords).
Preserves dest domain / mailbox / branding identity while copying CMS + campus catalogue rows.
"""

from __future__ import annotations

import uuid
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.core.security import hash_password
from backend.app.models.campus_os import (
    InstituteAssessment,
    InstituteAssessmentQuestion,
    InstituteAttendance,
    InstituteBatch,
    InstituteBatchEnrollment,
    InstituteBlogPost,
    InstituteCertificate,
    InstituteCertificateTemplate,
    InstituteCourse,
    InstituteDocument,
    InstituteEvent,
    InstituteFeePlan,
    InstituteLegalPage,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteParentLink,
    InstituteReferralCode,
    InstituteRole,
    InstituteSocialAccount,
    InstituteSocialPost,
    InstituteStudentFee,
    InstituteTrainer,
)
from backend.app.models.domain import InstituteDomain
from backend.app.models.enums import AssignmentStatus, DomainType, InstituteMemberRole, InstituteStatus, SubscriptionStatus
from backend.app.models.institute import Institute, InstituteAssignment, InstituteMember
from backend.app.models.institute_contact import InstituteContactRequest
from backend.app.models.subscription import Subscription
from backend.app.models.user import User, UserProfile

SOURCE_EMAIL = "vadithya449@gmail.com"
DEST_EMAIL = "innttdata@gmail.com"

# Keep destination identity / infra when overlaying CMS settings from source.
PRESERVE_SETTING_KEYS = {
    "custom_domain",
    "custom_subdomain",
    "smtp_enabled",
    "smtp_host",
    "smtp_port",
    "smtp_username",
    "smtp_from_address",
    "smtp_password",
    "smtp_password_configured",
    "white_label_enabled",
    "brand_name",
    "logo_url",
    "favicon_url",
    "hide_platform_name",
    "support_email",
    "frontend_theme",
    "frontend_accent",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clone_columns(src, dst, *, skip: set[str]) -> None:
    for col in src.__table__.columns:
        if col.name in skip:
            continue
        setattr(dst, col.name, deepcopy(getattr(src, col.name)))


def _resolve_institute(db: Session, email: str) -> tuple[Institute, User]:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user is None:
        raise SystemExit(f"User not found: {email}")
    members = list(db.scalars(select(InstituteMember).where(InstituteMember.user_id == user.id)).all())
    if not members:
        raise SystemExit(f"No institute membership for {email}")
    admin = next((m for m in members if m.role == InstituteMemberRole.ADMIN), members[0])
    institute = db.get(Institute, admin.institute_id)
    if institute is None:
        raise SystemExit(f"Institute missing for {email}")
    return institute, user


def _ensure_subscription(db: Session, source: Institute, dest: Institute, dest_user: User) -> None:
    active = list(
        db.scalars(
            select(Subscription).where(
                Subscription.institute_id == source.id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        ).all()
    )
    if not active:
        return
    existing = list(
        db.scalars(
            select(Subscription).where(
                Subscription.institute_id == dest.id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        ).all()
    )
    have_plans = {row.plan_id for row in existing}
    for src in active:
        if src.plan_id in have_plans:
            continue
        db.add(
            Subscription(
                user_id=dest_user.id,
                institute_id=dest.id,
                plan_id=src.plan_id,
                status=SubscriptionStatus.ACTIVE,
                provider="admin",
                provider_customer_id="",
                provider_subscription_id=None,
                current_period_start=_now(),
                current_period_end=_now() + timedelta(days=365),
                cancel_at_period_end=False,
                pending_plan_code="",
            )
        )
        have_plans.add(src.plan_id)


def _copy_settings(source: Institute, dest: Institute) -> None:
    preserved = {k: (dest.settings or {}).get(k) for k in PRESERVE_SETTING_KEYS}
    settings = deepcopy(dict(source.settings or {}))
    for key, value in preserved.items():
        settings[key] = value
    dest.settings = settings
    dest.status = InstituteStatus.ACTIVE


def _clear_campus(db: Session, institute_id: uuid.UUID) -> None:
    models = [
        InstituteAttendance,
        InstituteAssessmentQuestion,
        InstituteAssessment,
        InstituteCertificate,
        InstituteStudentFee,
        InstituteBatchEnrollment,
        InstituteLiveClass,
        InstituteParentLink,
        InstituteDocument,
        InstituteSocialPost,
        InstituteSocialAccount,
        InstituteEvent,
        InstituteReferralCode,
        InstituteFeePlan,
        InstituteBatch,
        InstituteCourse,
        InstituteTrainer,
        InstituteCertificateTemplate,
        InstituteBlogPost,
        InstituteLegalPage,
        InstituteMediaAsset,
        InstituteLocation,
        InstituteRole,
        InstituteContactRequest,
        InstituteAssignment,
    ]
    for model in models:
        rows = list(db.scalars(select(model).where(model.institute_id == institute_id)).all())
        for row in rows:
            db.delete(row)
    db.flush()


def _map_copy(db: Session, model, source_id: uuid.UUID, dest_id: uuid.UUID, *, remap: dict[str, dict], extra_skip: set[str] | None = None):
    skip = {"id", "institute_id", "created_at", "updated_at"} | (extra_skip or set())
    id_map: dict[uuid.UUID, uuid.UUID] = {}
    rows = list(db.scalars(select(model).where(model.institute_id == source_id).order_by(model.created_at.asc())).all())
    for src in rows:
        dst = model(institute_id=dest_id)
        _clone_columns(src, dst, skip=skip)
        for field, mapping in remap.items():
            old = getattr(dst, field, None)
            if old in mapping:
                setattr(dst, field, mapping[old])
            elif old is not None and field in remap:
                setattr(dst, field, mapping.get(old))
        db.add(dst)
        db.flush()
        id_map[src.id] = dst.id
    return id_map


def _ensure_students(db: Session, source_id: uuid.UUID, dest: Institute) -> dict[uuid.UUID, uuid.UUID]:
    user_map: dict[uuid.UUID, uuid.UUID] = {}
    tag = dest.id.hex[:8]
    assignments = list(
        db.scalars(
            select(InstituteAssignment).where(InstituteAssignment.institute_id == source_id).order_by(InstituteAssignment.created_at.asc())
        ).all()
    )
    for idx, src in enumerate(assignments, start=1):
        src_uid = src.student_user_id
        src_user = db.get(User, src_uid) if src_uid else None
        email = f"student{idx:02d}.copy.{tag}@applyxai.test"
        dest_user = db.scalar(select(User).where(User.email == email))
        if dest_user is None:
            dest_user = User(
                email=email,
                password_hash=hash_password("Student@123"),
                first_name=(src_user.first_name if src_user else "Student"),
                last_name=(src_user.last_name if src_user else f"{idx:02d}"),
                is_verified=True,
                is_active=True,
            )
            db.add(dest_user)
            db.flush()
            phone = ""
            if src_user:
                profile = db.scalar(select(UserProfile).where(UserProfile.user_id == src_user.id))
                phone = (profile.phone if profile else "") or ""
            db.add(
                UserProfile(
                    user_id=dest_user.id,
                    phone=phone or f"+9198766{10000 + idx}",
                    headline="Campus student",
                    summary=f"Copied from {SOURCE_EMAIL} institute data.",
                )
            )
        if src_uid:
            user_map[src_uid] = dest_user.id
        existing = db.scalar(
            select(InstituteAssignment).where(
                InstituteAssignment.institute_id == dest.id,
                InstituteAssignment.student_user_id == dest_user.id,
            )
        )
        if existing is None:
            db.add(
                InstituteAssignment(
                    institute_id=dest.id,
                    student_user_id=dest_user.id,
                    candidate_email=email,
                    status=src.status if isinstance(src.status, AssignmentStatus) else AssignmentStatus.ACTIVE,
                    accepted_at=src.accepted_at or _now(),
                    note=src.note or "",
                    details=deepcopy(src.details) if src.details else {},
                )
            )
    db.flush()
    return user_map


def copy_campus(db: Session) -> dict:
    source, _source_user = _resolve_institute(db, SOURCE_EMAIL)
    dest, dest_user = _resolve_institute(db, DEST_EMAIL)
    if source.id == dest.id:
        raise SystemExit("Source and destination resolve to the same institute")

    _ensure_subscription(db, source, dest, dest_user)
    _copy_settings(source, dest)
    _clear_campus(db, dest.id)

    user_map = _ensure_students(db, source.id, dest)
    location_map = _map_copy(db, InstituteLocation, source.id, dest.id, remap={})
    trainer_map = _map_copy(
        db,
        InstituteTrainer,
        source.id,
        dest.id,
        remap={"location_id": location_map},
        extra_skip={"user_id"},
    )
    tag = dest.id.hex[:6]
    for src in db.scalars(select(InstituteTrainer).where(InstituteTrainer.institute_id == source.id)):
        dst_id = trainer_map.get(src.id)
        if not dst_id:
            continue
        dst = db.get(InstituteTrainer, dst_id)
        if dst and src.email:
            local, _, domain = src.email.partition("@")
            dst.email = f"{local}.{tag}@{domain}" if domain else f"{src.email}.{tag}"

    course_map = _map_copy(
        db,
        InstituteCourse,
        source.id,
        dest.id,
        remap={"location_id": location_map, "trainer_id": trainer_map},
    )
    batch_map = _map_copy(
        db,
        InstituteBatch,
        source.id,
        dest.id,
        remap={"course_id": course_map, "location_id": location_map},
    )
    media_map = _map_copy(
        db,
        InstituteMediaAsset,
        source.id,
        dest.id,
        remap={},
        extra_skip={"uploaded_by_user_id"},
    )
    settings = dict(dest.settings or {})
    gallery_ids = settings.get("site_gallery_item_ids") or []
    if isinstance(gallery_ids, list) and media_map:
        remapped = []
        for item in gallery_ids:
            try:
                key = item if isinstance(item, uuid.UUID) else uuid.UUID(str(item))
            except Exception:
                continue
            if key in media_map:
                remapped.append(str(media_map[key]))
        settings["site_gallery_item_ids"] = remapped
        dest.settings = settings

    _map_copy(db, InstituteBlogPost, source.id, dest.id, remap={})
    _map_copy(db, InstituteLegalPage, source.id, dest.id, remap={})
    _map_copy(db, InstituteEvent, source.id, dest.id, remap={"location_id": location_map})
    _map_copy(db, InstituteRole, source.id, dest.id, remap={})
    for src in db.scalars(select(InstituteReferralCode).where(InstituteReferralCode.institute_id == source.id)):
        dst = InstituteReferralCode(institute_id=dest.id)
        _clone_columns(src, dst, skip={"id", "institute_id", "created_at", "updated_at"})
        code = (src.code or "REF").strip()
        dst.code = f"{tag.upper()}-{code}"[:40]
        db.add(dst)
    db.flush()
    template_map = _map_copy(db, InstituteCertificateTemplate, source.id, dest.id, remap={})
    fee_map = _map_copy(db, InstituteFeePlan, source.id, dest.id, remap={"course_id": course_map})
    assessment_map = _map_copy(
        db,
        InstituteAssessment,
        source.id,
        dest.id,
        remap={"course_id": course_map, "batch_id": batch_map, "trainer_id": trainer_map, "location_id": location_map},
    )
    _map_copy(db, InstituteAssessmentQuestion, source.id, dest.id, remap={"assessment_id": assessment_map})
    _map_copy(
        db,
        InstituteLiveClass,
        source.id,
        dest.id,
        remap={"course_id": course_map, "batch_id": batch_map, "trainer_id": trainer_map},
        extra_skip={"zoom_meeting_id"},
    )
    _map_copy(
        db,
        InstituteBatchEnrollment,
        source.id,
        dest.id,
        remap={"batch_id": batch_map, "course_id": course_map, "user_id": user_map},
    )
    _map_copy(
        db,
        InstituteStudentFee,
        source.id,
        dest.id,
        remap={"fee_plan_id": fee_map, "user_id": user_map, "course_id": course_map},
        extra_skip={"provider_payment_id"},
    )
    for src in db.scalars(select(InstituteCertificate).where(InstituteCertificate.institute_id == source.id)):
        dst = InstituteCertificate(institute_id=dest.id)
        _clone_columns(src, dst, skip={"id", "institute_id", "created_at", "updated_at"})
        if src.template_id in template_map:
            dst.template_id = template_map[src.template_id]
        if src.course_id in course_map:
            dst.course_id = course_map[src.course_id]
        if src.user_id in user_map:
            dst.user_id = user_map[src.user_id]
        code = (src.public_code or "").strip() or uuid.uuid4().hex[:10].upper()
        dst.public_code = f"{tag.upper()}{code}"[-16:]
        number = (src.certificate_number or "").strip()
        dst.certificate_number = f"{tag.upper()}-{number}" if number else f"{tag.upper()}-{uuid.uuid4().hex[:8].upper()}"
        if isinstance(dst.details, dict):
            details = deepcopy(dst.details)
            if details.get("issuer"):
                details["issuer"] = dest.name
            dst.details = details
        db.add(dst)
    db.flush()
    _map_copy(
        db,
        InstituteDocument,
        source.id,
        dest.id,
        remap={"user_id": user_map},
        extra_skip={"uploaded_by_user_id"},
    )
    for src in db.scalars(select(InstituteParentLink).where(InstituteParentLink.institute_id == source.id)):
        dst = InstituteParentLink(institute_id=dest.id)
        _clone_columns(src, dst, skip={"id", "institute_id", "created_at", "updated_at", "access_token"})
        if src.student_user_id in user_map:
            dst.student_user_id = user_map[src.student_user_id]
        dst.access_token = uuid.uuid4().hex
        email = (src.guardian_email or "").strip().lower()
        if "@" in email:
            local, _, domain = email.partition("@")
            dst.guardian_email = f"{local}.{tag}@{domain}"
        db.add(dst)
    db.flush()
    _map_copy(db, InstituteAttendance, source.id, dest.id, remap={"batch_id": batch_map, "user_id": user_map})
    social_map = _map_copy(
        db,
        InstituteSocialAccount,
        source.id,
        dest.id,
        remap={},
        extra_skip={"connected_by_user_id", "external_id"},
    )
    _map_copy(
        db,
        InstituteSocialPost,
        source.id,
        dest.id,
        remap={},
        extra_skip={"created_by_user_id"},
    )
    for src in db.scalars(select(InstituteContactRequest).where(InstituteContactRequest.institute_id == source.id)):
        dst = InstituteContactRequest(institute_id=dest.id)
        _clone_columns(src, dst, skip={"id", "institute_id", "created_at", "updated_at"})
        db.add(dst)

    domain = db.scalar(
        select(InstituteDomain).where(
            InstituteDomain.institute_id == dest.id,
            InstituteDomain.domain_type == DomainType.PLATFORM_SUBDOMAIN,
        )
    )
    db.commit()
    return {
        "source_email": SOURCE_EMAIL,
        "source_institute": source.name,
        "source_id": str(source.id),
        "dest_email": DEST_EMAIL,
        "dest_institute": dest.name,
        "dest_id": str(dest.id),
        "hostname": domain.hostname if domain else None,
        "courses": db.scalar(select(func.count()).select_from(InstituteCourse).where(InstituteCourse.institute_id == dest.id)),
        "trainers": db.scalar(select(func.count()).select_from(InstituteTrainer).where(InstituteTrainer.institute_id == dest.id)),
        "students": db.scalar(select(func.count()).select_from(InstituteAssignment).where(InstituteAssignment.institute_id == dest.id)),
        "media": db.scalar(select(func.count()).select_from(InstituteMediaAsset).where(InstituteMediaAsset.institute_id == dest.id)),
        "social_accounts": len(social_map),
    }


def main() -> None:
    db = SessionLocal()
    try:
        summary = copy_campus(db)
    finally:
        db.close()
    print(f"Copied campus data {SOURCE_EMAIL} -> {DEST_EMAIL}")
    for key, value in summary.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
