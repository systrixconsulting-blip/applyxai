"""Paginated campus list queries + single/bulk delete helpers for institute admin."""

from __future__ import annotations

import uuid
from typing import Any, Callable, Sequence

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response, paginate
from backend.app.models.campus_os import (
    InstituteAssessment,
    InstituteAttendance,
    InstituteBatch,
    InstituteBlogPost,
    InstituteCertificate,
    InstituteCourse,
    InstituteDocument,
    InstituteEvent,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteParentLink,
    InstituteReferralCode,
    InstituteSocialPost,
    InstituteStudentFee,
    InstituteTrainer,
)
from backend.app.models.user import User
from backend.app.models.institute import Institute
from backend.app.models.institute_contact import InstituteContactRequest
from backend.app.services import campus_os_service as campus
from backend.app.services.campus_media_library_service import media_out
from backend.app.services.campus_rbac_service import list_roles as rbac_list_roles
from backend.app.services.campus_rbac_service import list_team as rbac_list_team


BULK_MAX = 100


def _ids(raw: Sequence[Any]) -> list[uuid.UUID]:
    out: list[uuid.UUID] = []
    for item in raw or []:
        try:
            out.append(uuid.UUID(str(item)))
        except (TypeError, ValueError):
            continue
    # de-dupe preserve order
    seen: set[uuid.UUID] = set()
    unique: list[uuid.UUID] = []
    for i in out:
        if i in seen:
            continue
        seen.add(i)
        unique.append(i)
    if len(unique) > BULK_MAX:
        raise AppError("VALIDATION", f"Select at most {BULK_MAX} rows.", 422)
    if not unique:
        raise AppError("VALIDATION", "No valid ids provided.", 422)
    return unique


def _apply_q(stmt: Select, q: str | None, columns: Sequence) -> Select:
    needle = (q or "").strip()
    if not needle or not columns:
        return stmt
    pattern = f"%{needle}%"
    clauses = [col.ilike(pattern) for col in columns]
    return stmt.where(or_(*clauses))


def _apply_status(stmt: Select, status: str | None, column) -> Select:
    value = (status or "").strip()
    if not value or value in ("all", "*"):
        return stmt
    return stmt.where(column == value)


def page_rows(
    db: Session,
    stmt: Select,
    params: PageParams,
    serialize: Callable[[Any], dict],
) -> dict:
    rows, total = paginate(db, stmt, params)
    return page_response([serialize(r) for r in rows], total, params)


def delete_row(db: Session, model, institute: Institute, row_id: uuid.UUID, *, label: str) -> dict:
    row = db.scalar(select(model).where(model.id == row_id, model.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", f"{label} not found.", 404)
    db.delete(row)
    db.flush()
    return {"deleted": str(row_id)}


def bulk_delete_rows(db: Session, model, institute: Institute, ids: Sequence[Any], *, label: str) -> dict:
    parsed = _ids(ids)
    rows = list(db.scalars(
        select(model).where(model.institute_id == institute.id, model.id.in_(parsed))
    ).all())
    found = {r.id for r in rows}
    for row in rows:
        db.delete(row)
    db.flush()
    missing = [str(i) for i in parsed if i not in found]
    return {"deleted": len(rows), "missing": missing}


# --- Resource list pages ---

def page_courses(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
    category: str | None = None,
) -> dict:
    stmt = select(InstituteCourse).where(InstituteCourse.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [
        InstituteCourse.title, InstituteCourse.course_code, InstituteCourse.summary,
        InstituteCourse.category, InstituteCourse.level, InstituteCourse.status,
    ])
    stmt = _apply_status(stmt, status, InstituteCourse.status)
    cat = (category or "").strip()
    if cat and cat not in ("all", "*"):
        stmt = stmt.where(InstituteCourse.category == cat)
    stmt = stmt.order_by(InstituteCourse.created_at.desc())
    return page_rows(db, stmt, params, campus.course_out)


def page_trainers(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
    specialty: str | None = None,
    visibility: str | None = None,
) -> dict:
    stmt = select(InstituteTrainer).where(InstituteTrainer.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [
        InstituteTrainer.name, InstituteTrainer.title, InstituteTrainer.bio,
        InstituteTrainer.trainer_code, InstituteTrainer.email, InstituteTrainer.status,
    ])
    stmt = _apply_status(stmt, status, InstituteTrainer.status)
    vis = (visibility or "").strip().lower()
    if vis == "public":
        stmt = stmt.where(InstituteTrainer.is_public.is_(True))
    elif vis == "hidden":
        stmt = stmt.where(InstituteTrainer.is_public.is_(False))
    # specialty lives in details JSON — filter in Python after page if set; for SQL skip unless exact
    stmt = stmt.order_by(InstituteTrainer.name.asc())
    result = page_rows(db, stmt, params, campus.trainer_out)
    sp = (specialty or "").strip().lower()
    if sp and sp not in ("all", "*"):
        items = [
            row for row in result["items"]
            if sp in " ".join([
                str((row.get("details") or {}).get("specialty") or ""),
                str(row.get("title") or ""),
            ]).lower()
        ]
        # Keep page contract; specialty filter is soft (current page) when JSON-backed
        result = {**result, "items": items, "total": result["total"]}
    return result


def page_live_classes(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteLiveClass).where(InstituteLiveClass.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [InstituteLiveClass.title, InstituteLiveClass.agenda, InstituteLiveClass.status])
    stmt = _apply_status(stmt, status, InstituteLiveClass.status)
    stmt = stmt.order_by(InstituteLiveClass.starts_at.desc().nullslast())
    return page_rows(db, stmt, params, campus.live_out)


def page_attendance(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    present: str | None = None,
    batch_id: str | None = None,
) -> dict:
    stmt = (
        select(InstituteAttendance)
        .outerjoin(User, User.id == InstituteAttendance.user_id)
        .outerjoin(InstituteBatch, InstituteBatch.id == InstituteAttendance.batch_id)
        .where(InstituteAttendance.institute_id == institute.id)
    )
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            InstituteAttendance.session_date.ilike(pattern),
            InstituteAttendance.note.ilike(pattern),
            InstituteBatch.name.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
        ))
    present_key = (present or "").strip().lower()
    if present_key in ("present", "true", "1", "yes"):
        stmt = stmt.where(InstituteAttendance.present.is_(True))
    elif present_key in ("absent", "false", "0", "no"):
        stmt = stmt.where(InstituteAttendance.present.is_(False))
    batch_raw = (batch_id or "").strip()
    if batch_raw:
        try:
            stmt = stmt.where(InstituteAttendance.batch_id == uuid.UUID(batch_raw))
        except (TypeError, ValueError):
            pass
    stmt = stmt.order_by(InstituteAttendance.session_date.desc(), InstituteAttendance.created_at.desc())
    return page_rows(db, stmt, params, lambda row: campus.attendance_out(db, row))


def page_assessments(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteAssessment).where(InstituteAssessment.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [InstituteAssessment.title, InstituteAssessment.instructions, InstituteAssessment.status])
    stmt = _apply_status(stmt, status, InstituteAssessment.status)
    stmt = stmt.order_by(InstituteAssessment.created_at.desc())
    return page_rows(db, stmt, params, campus.assessment_out)


def page_events(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteEvent).where(InstituteEvent.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [InstituteEvent.title, InstituteEvent.summary, InstituteEvent.status])
    stmt = _apply_status(stmt, status, InstituteEvent.status)
    stmt = stmt.order_by(InstituteEvent.starts_at.desc().nullslast(), InstituteEvent.created_at.desc())
    return page_rows(db, stmt, params, campus.event_out)


def page_locations(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteLocation).where(InstituteLocation.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [
        InstituteLocation.name, InstituteLocation.city, InstituteLocation.state,
        InstituteLocation.address_line, InstituteLocation.phone,
    ])
    stmt = _apply_status(stmt, status, InstituteLocation.status)
    stmt = stmt.order_by(InstituteLocation.is_primary.desc(), InstituteLocation.name.asc())
    return page_rows(db, stmt, params, campus.location_out)


def page_blog(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteBlogPost).where(InstituteBlogPost.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [InstituteBlogPost.title, InstituteBlogPost.slug, InstituteBlogPost.excerpt, InstituteBlogPost.status])
    stmt = _apply_status(stmt, status, InstituteBlogPost.status)
    stmt = stmt.order_by(InstituteBlogPost.created_at.desc())
    return page_rows(db, stmt, params, campus.blog_out)


def page_certificates(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteCertificate).where(InstituteCertificate.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [
        InstituteCertificate.student_name, InstituteCertificate.course_title,
        InstituteCertificate.public_code, InstituteCertificate.certificate_number,
        InstituteCertificate.status,
    ])
    stmt = _apply_status(stmt, status, InstituteCertificate.status)
    stmt = stmt.order_by(InstituteCertificate.issued_at.desc().nullslast(), InstituteCertificate.created_at.desc())
    return page_rows(db, stmt, params, campus.cert_out)


def page_referrals(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteReferralCode).where(InstituteReferralCode.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [
        InstituteReferralCode.code, InstituteReferralCode.label, InstituteReferralCode.partner_name,
    ])
    st = (status or "").strip().lower()
    if st == "active":
        stmt = stmt.where(InstituteReferralCode.is_active.is_(True))
    elif st in ("inactive", "disabled"):
        stmt = stmt.where(InstituteReferralCode.is_active.is_(False))
    stmt = stmt.order_by(InstituteReferralCode.created_at.desc())

    def _out(r: InstituteReferralCode) -> dict:
        return {
            "id": str(r.id), "code": r.code, "label": r.label, "partner_name": r.partner_name,
            "uses": r.uses, "is_active": r.is_active,
        }

    return page_rows(db, stmt, params, _out)


def page_social_posts(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteSocialPost).where(InstituteSocialPost.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [InstituteSocialPost.body, InstituteSocialPost.status])
    stmt = _apply_status(stmt, status, InstituteSocialPost.status)
    stmt = stmt.order_by(InstituteSocialPost.created_at.desc())
    return page_rows(db, stmt, params, campus.social_post_out)


def page_student_fees(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = (
        select(InstituteStudentFee)
        .outerjoin(User, User.id == InstituteStudentFee.user_id)
        .outerjoin(InstituteCourse, InstituteCourse.id == InstituteStudentFee.course_id)
        .where(InstituteStudentFee.institute_id == institute.id)
    )
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            InstituteStudentFee.label.ilike(pattern),
            InstituteStudentFee.status.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
            InstituteCourse.title.ilike(pattern),
        ))
    stmt = _apply_status(stmt, status, InstituteStudentFee.status)
    stmt = stmt.order_by(InstituteStudentFee.due_at.desc().nullslast(), InstituteStudentFee.created_at.desc())

    def _out(row: InstituteStudentFee) -> dict:
        data = campus.student_fee_out(row)
        user = db.get(User, row.user_id) if row.user_id else None
        name = ""
        email = ""
        if user is not None:
            name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
            email = str(getattr(user, "email", "") or "")
        course_title = ""
        if row.course_id:
            course = db.get(InstituteCourse, row.course_id)
            if course is not None:
                course_title = str(getattr(course, "title", "") or "")
        data["student_name"] = name or email or "Student"
        data["student_email"] = email
        data["course_title"] = course_title
        return data

    return page_rows(db, stmt, params, _out)


def _user_display(db: Session, user_id) -> tuple[str, str]:
    if not user_id:
        return "", ""
    user = db.get(User, user_id)
    if user is None:
        return "", ""
    name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
    email = str(getattr(user, "email", "") or "")
    return name or email or "Student", email


def page_documents(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = (
        select(InstituteDocument)
        .outerjoin(User, User.id == InstituteDocument.user_id)
        .where(InstituteDocument.institute_id == institute.id)
    )
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            InstituteDocument.title.ilike(pattern),
            InstituteDocument.doc_type.ilike(pattern),
            InstituteDocument.status.ilike(pattern),
            InstituteDocument.visibility.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
        ))
    stmt = _apply_status(stmt, status, InstituteDocument.status)
    stmt = stmt.order_by(InstituteDocument.created_at.desc())

    def _out(row: InstituteDocument) -> dict:
        data = campus.document_out(row)
        name, email = _user_display(db, row.user_id)
        data["student_name"] = name or "Student"
        data["student_email"] = email
        return data

    return page_rows(db, stmt, params, _out)


def page_parent_links(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = (
        select(InstituteParentLink)
        .outerjoin(User, User.id == InstituteParentLink.student_user_id)
        .where(InstituteParentLink.institute_id == institute.id)
    )
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            InstituteParentLink.guardian_name.ilike(pattern),
            InstituteParentLink.guardian_email.ilike(pattern),
            InstituteParentLink.guardian_phone.ilike(pattern),
            InstituteParentLink.status.ilike(pattern),
            InstituteParentLink.relationship.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
        ))
    stmt = _apply_status(stmt, status, InstituteParentLink.status)
    stmt = stmt.order_by(InstituteParentLink.created_at.desc())

    def _out(row: InstituteParentLink) -> dict:
        data = campus.parent_link_out(row)
        name, email = _user_display(db, row.student_user_id)
        data["student_name"] = name or "Student"
        data["student_email"] = email
        return data

    return page_rows(db, stmt, params, _out)


def page_media(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    stmt = select(InstituteMediaAsset).where(InstituteMediaAsset.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [InstituteMediaAsset.title, InstituteMediaAsset.alt, InstituteMediaAsset.kind])
    kind = (status or "").strip().lower()
    if kind in ("image", "video"):
        stmt = stmt.where(InstituteMediaAsset.kind == kind)
    stmt = stmt.order_by(InstituteMediaAsset.sort_order.asc(), InstituteMediaAsset.created_at.desc())
    return page_rows(db, stmt, params, media_out)


def page_legal(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    # Legal uses ensure templates then filter in memory (small set)
    items = campus.ensure_legal_templates(db, institute)
    needle = (q or "").strip().lower()
    st = (status or "").strip().lower()
    if st and st not in ("all", "*"):
        items = [r for r in items if str(r.get("status") or "").lower() == st]
    if needle:
        items = [
            r for r in items
            if needle in " ".join([
                str(r.get("page_key") or ""), str(r.get("title") or ""), str(r.get("summary") or ""),
            ]).lower()
        ]
    total = len(items)
    start = (params.page - 1) * params.page_size
    page_items = items[start:start + params.page_size]
    return page_response(page_items, total, params)


def page_roles(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    items = rbac_list_roles(db, institute)
    needle = (q or "").strip().lower()
    st = (status or "").strip().lower()
    if st and st not in ("all", "*"):
        items = [r for r in items if str(r.get("status") or "").lower() == st]
    if needle:
        items = [
            r for r in items
            if needle in " ".join([str(r.get("name") or ""), str(r.get("key") or ""), str(r.get("description") or "")]).lower()
        ]
    total = len(items)
    start = (params.page - 1) * params.page_size
    return page_response(items[start:start + params.page_size], total, params)


def page_team(
    db: Session, institute: Institute, params: PageParams, *, q: str | None = None, status: str | None = None,
) -> dict:
    items = rbac_list_team(db, institute)
    needle = (q or "").strip().lower()
    st = (status or "").strip().lower()
    if st and st not in ("all", "*"):
        items = [r for r in items if str(r.get("role") or "").lower() == st or str(r.get("status") or "").lower() == st]
    if needle:
        items = [
            r for r in items
            if needle in " ".join([
                str(r.get("name") or ""), str(r.get("email") or ""), str(r.get("role") or ""),
            ]).lower()
        ]
    total = len(items)
    start = (params.page - 1) * params.page_size
    return page_response(items[start:start + params.page_size], total, params)


def page_enquiries(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
) -> dict:
    from backend.app.services.campus_complete_service import ENQUIRY_STAGES

    stmt = select(InstituteContactRequest).where(InstituteContactRequest.institute_id == institute.id)
    stmt = _apply_q(stmt, q, [
        InstituteContactRequest.name, InstituteContactRequest.email,
        InstituteContactRequest.phone, InstituteContactRequest.subject,
        InstituteContactRequest.message,
    ])
    stmt = _apply_status(stmt, status, InstituteContactRequest.status)
    stmt = stmt.order_by(InstituteContactRequest.created_at.desc())
    rows, total = paginate(db, stmt, params)

    def _out(r: InstituteContactRequest) -> dict:
        return {
            "id": str(r.id),
            "name": r.name,
            "email": r.email,
            "phone": r.phone,
            "subject": r.subject,
            "message": r.message,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }

    return page_response([_out(r) for r in rows], total, params) | {"stages": list(ENQUIRY_STAGES)}


def bulk_revoke_certificates(db: Session, institute: Institute, ids: Sequence[Any], reason: str = "") -> dict:
    parsed = _ids(ids)
    rows = list(db.scalars(
        select(InstituteCertificate).where(
            InstituteCertificate.institute_id == institute.id,
            InstituteCertificate.id.in_(parsed),
        )
    ).all())
    for row in rows:
        campus.revoke_certificate(db, institute, row.id, reason or "Bulk revoke")
    return {"revoked": len(rows)}


def bulk_cancel_unpaid_fees(db: Session, institute: Institute, ids: Sequence[Any]) -> dict:
    parsed = _ids(ids)
    rows = list(db.scalars(
        select(InstituteStudentFee).where(
            InstituteStudentFee.institute_id == institute.id,
            InstituteStudentFee.id.in_(parsed),
        )
    ).all())
    cancelled = 0
    skipped = 0
    for row in rows:
        if str(row.status or "").lower() in ("paid", "refunded"):
            skipped += 1
            continue
        row.status = "cancelled"
        cancelled += 1
    db.flush()
    return {"cancelled": cancelled, "skipped": skipped}


def bulk_archive_contact_requests(db: Session, institute: Institute, ids: Sequence[Any]) -> dict:
    parsed = _ids(ids)
    rows = list(db.scalars(
        select(InstituteContactRequest).where(
            InstituteContactRequest.institute_id == institute.id,
            InstituteContactRequest.id.in_(parsed),
        )
    ).all())
    for row in rows:
        row.status = "archived"
    db.flush()
    return {"archived": len(rows)}
