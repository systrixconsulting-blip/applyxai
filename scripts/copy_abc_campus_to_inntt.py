"""Copy abc coaching campus data onto the innttdata@gmail.com institute (create if missing)."""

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
from backend.app.services import institute_service, institute_subdomain_service

SOURCE_ID = uuid.UUID("fbd5a6a5-04dd-44d3-b102-542e341da1c6")
DEST_EMAIL = "innttdata@gmail.com"
DEST_PASSWORD = "Inntt@12345"
DEST_NAME = "INNTT Data"
DEST_SUBDOMAIN = "inntt"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clone_columns(src, dst, *, skip: set[str]) -> None:
    for col in src.__table__.columns:
        if col.name in skip:
            continue
        setattr(dst, col.name, deepcopy(getattr(src, col.name)))


def _ensure_dest(db: Session) -> tuple[Institute, User, bool]:
    user = db.scalar(select(User).where(User.email == DEST_EMAIL))
    created = False
    if user is None:
        institute = institute_service.create_by_admin(
            db,
            name=DEST_NAME,
            email=DEST_EMAIL,
            password=DEST_PASSWORD,
            contact_name="INNTT Admin",
            phone="",
            approve=True,
        )
        user = db.scalar(select(User).where(User.email == DEST_EMAIL))
        assert user is not None
        created = True
        db.flush()
    else:
        member = db.scalar(select(InstituteMember).where(InstituteMember.user_id == user.id))
        if member is None:
            institute = institute_service.register(
                db,
                user,
                name=DEST_NAME,
                contact_name=f"{user.first_name} {user.last_name}".strip() or DEST_NAME,
                source="admin",
                status=InstituteStatus.ACTIVE,
                preferred_subdomain=DEST_SUBDOMAIN,
            )
            created = True
        else:
            institute = db.get(Institute, member.institute_id)
            assert institute is not None
            institute.status = InstituteStatus.ACTIVE
            if not institute.name:
                institute.name = DEST_NAME
    institute_subdomain_service.provision(
        db, institute, actor_id=user.id, preferred_subdomain=DEST_SUBDOMAIN,
    )
    db.flush()
    return institute, user, created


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
        row = Subscription(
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
        db.add(row)
        have_plans.add(src.plan_id)


def _copy_settings(source: Institute, dest: Institute) -> None:
    settings = deepcopy(dict(source.settings or {}))
    # Keep dest mailbox secrets empty; retarget brand for the new campus.
    for key in ("smtp_password", "smtp_password_configured"):
        settings.pop(key, None)
    settings["custom_domain"] = ""
    settings["custom_subdomain"] = DEST_SUBDOMAIN
    settings["white_label_enabled"] = True
    brand = (settings.get("brand_name") or "").strip()
    if not brand or "abc" in brand.lower():
        settings["brand_name"] = DEST_NAME
    seo = str(settings.get("site_seo_title") or "")
    if "ABC" in seo or "abc coaching" in seo.lower():
        settings["site_seo_title"] = f"{DEST_NAME} — Placement-ready training"
    headline = str(settings.get("site_headline") or "")
    if "ABC" in headline or "abc coaching" in headline.lower():
        settings["site_headline"] = f"Build career-ready skills with {DEST_NAME}"
    tagline = str(settings.get("site_tagline") or "")
    if "ABC" in tagline:
        settings["site_tagline"] = tagline.replace("ABC Coaching", DEST_NAME).replace("ABC", DEST_NAME)
    dest.settings = settings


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
            elif old is not None and field.endswith("_id") and field in remap:
                setattr(dst, field, mapping.get(old))
        db.add(dst)
        db.flush()
        id_map[src.id] = dst.id
    return id_map


def _ensure_students(db: Session, source_id: uuid.UUID, dest: Institute) -> dict[uuid.UUID, uuid.UUID]:
    """Clone student users referenced by source assignments; return user_id map."""
    user_map: dict[uuid.UUID, uuid.UUID] = {}
    assignments = list(
        db.scalars(
            select(InstituteAssignment).where(InstituteAssignment.institute_id == source_id).order_by(InstituteAssignment.created_at.asc())
        ).all()
    )
    for idx, src in enumerate(assignments, start=1):
        src_uid = src.student_user_id
        src_user = db.get(User, src_uid) if src_uid else None
        email = f"student{idx:02d}.inntt@applyxai.test"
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
            db.add(UserProfile(
                user_id=dest_user.id,
                phone=phone or f"+9198766{10000 + idx}",
                headline="Campus student",
                summary="Copied from abc coaching demo data.",
            ))
        if src_uid:
            user_map[src_uid] = dest_user.id
        existing = db.scalar(
            select(InstituteAssignment).where(
                InstituteAssignment.institute_id == dest.id,
                InstituteAssignment.student_user_id == dest_user.id,
            )
        )
        if existing is None:
            row = InstituteAssignment(
                institute_id=dest.id,
                student_user_id=dest_user.id,
                candidate_email=email,
                status=src.status if isinstance(src.status, AssignmentStatus) else AssignmentStatus.ACTIVE,
                accepted_at=src.accepted_at or _now(),
                note=src.note or "",
                details=deepcopy(src.details) if src.details else {},
            )
            db.add(row)
    db.flush()
    return user_map


def copy_campus(db: Session) -> dict:
    source = db.get(Institute, SOURCE_ID)
    if source is None:
        raise SystemExit("Source institute abc coaching not found")

    dest, dest_user, created = _ensure_dest(db)
    _ensure_subscription(db, source, dest, dest_user)
    _copy_settings(source, dest)
    _clear_campus(db, dest.id)

    user_map = _ensure_students(db, source.id, dest)
    location_map = _map_copy(db, InstituteLocation, source.id, dest.id, remap={})
    trainer_map = _map_copy(
        db, InstituteTrainer, source.id, dest.id,
        remap={"location_id": location_map},
        extra_skip={"user_id"},
    )
    for src in db.scalars(select(InstituteTrainer).where(InstituteTrainer.institute_id == source.id)):
        dst_id = trainer_map.get(src.id)
        if not dst_id:
            continue
        dst = db.get(InstituteTrainer, dst_id)
        if dst and src.email:
            # Keep emails unique across institutes when possible.
            local, _, domain = src.email.partition("@")
            dst.email = f"{local}.inntt@{domain}" if domain else f"{src.email}.inntt"
    course_map = _map_copy(
        db, InstituteCourse, source.id, dest.id,
        remap={"location_id": location_map, "trainer_id": trainer_map},
    )
    batch_map = _map_copy(
        db, InstituteBatch, source.id, dest.id,
        remap={"course_id": course_map, "location_id": location_map},
    )
    media_map = _map_copy(
        db, InstituteMediaAsset, source.id, dest.id,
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
        dst.code = f"INNTT-{code}"[:40]
        db.add(dst)
    db.flush()
    template_map = _map_copy(db, InstituteCertificateTemplate, source.id, dest.id, remap={})
    fee_map = _map_copy(db, InstituteFeePlan, source.id, dest.id, remap={"course_id": course_map})
    assessment_map = _map_copy(
        db, InstituteAssessment, source.id, dest.id,
        remap={"course_id": course_map, "batch_id": batch_map, "trainer_id": trainer_map, "location_id": location_map},
    )
    _map_copy(
        db, InstituteAssessmentQuestion, source.id, dest.id,
        remap={"assessment_id": assessment_map},
    )
    _map_copy(
        db, InstituteLiveClass, source.id, dest.id,
        remap={"course_id": course_map, "batch_id": batch_map, "trainer_id": trainer_map},
        extra_skip={"zoom_meeting_id"},
    )
    _map_copy(
        db, InstituteBatchEnrollment, source.id, dest.id,
        remap={"batch_id": batch_map, "course_id": course_map, "user_id": user_map},
    )
    _map_copy(
        db, InstituteStudentFee, source.id, dest.id,
        remap={"fee_plan_id": fee_map, "user_id": user_map, "course_id": course_map},
        extra_skip={"provider_payment_id"},
    )
    cert_rows = list(db.scalars(select(InstituteCertificate).where(InstituteCertificate.institute_id == source.id)).all())
    for src in cert_rows:
        dst = InstituteCertificate(institute_id=dest.id)
        _clone_columns(src, dst, skip={"id", "institute_id", "created_at", "updated_at"})
        if src.template_id in template_map:
            dst.template_id = template_map[src.template_id]
        if src.course_id in course_map:
            dst.course_id = course_map[src.course_id]
        if src.user_id in user_map:
            dst.user_id = user_map[src.user_id]
        code = (src.public_code or "").strip() or uuid.uuid4().hex[:10].upper()
        dst.public_code = f"INN{code}"[-16:]
        number = (src.certificate_number or "").strip()
        dst.certificate_number = f"INNTT-{number}" if number else f"INNTT-{uuid.uuid4().hex[:8].upper()}"
        if isinstance(dst.details, dict):
            details = deepcopy(dst.details)
            if details.get("issuer"):
                details["issuer"] = DEST_NAME
            dst.details = details
        db.add(dst)
    db.flush()
    _map_copy(
        db, InstituteDocument, source.id, dest.id,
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
        if email.endswith("@applyxai.test"):
            dst.guardian_email = email.replace(".abc@", ".inntt@", 1)
            if dst.guardian_email == email:
                local, _, domain = email.partition("@")
                dst.guardian_email = f"{local}.inntt@{domain}"
        db.add(dst)
    db.flush()
    _map_copy(
        db, InstituteAttendance, source.id, dest.id,
        remap={"batch_id": batch_map, "user_id": user_map},
    )
    social_map = _map_copy(
        db, InstituteSocialAccount, source.id, dest.id,
        remap={},
        extra_skip={"connected_by_user_id", "external_id"},
    )
    _map_copy(
        db, InstituteSocialPost, source.id, dest.id,
        remap={},
        extra_skip={"created_by_user_id"},
    )
    # Contact requests (no hard user FK required)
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
        "created": created,
        "institute_id": str(dest.id),
        "institute_name": dest.name,
        "email": DEST_EMAIL,
        "password": DEST_PASSWORD if created else "(unchanged)",
        "hostname": domain.hostname if domain else None,
        "courses": db.scalar(select(func.count()).select_from(InstituteCourse).where(InstituteCourse.institute_id == dest.id)),
        "trainers": db.scalar(select(func.count()).select_from(InstituteTrainer).where(InstituteTrainer.institute_id == dest.id)),
        "students": db.scalar(select(func.count()).select_from(InstituteAssignment).where(InstituteAssignment.institute_id == dest.id)),
        "media": db.scalar(select(func.count()).select_from(InstituteMediaAsset).where(InstituteMediaAsset.institute_id == dest.id)),
        "unused_social": len(social_map),
    }


def main() -> None:
    db = SessionLocal()
    try:
        summary = copy_campus(db)
    finally:
        db.close()
    print("Copied abc coaching campus data -> innttdata institute")
    for key, value in summary.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
