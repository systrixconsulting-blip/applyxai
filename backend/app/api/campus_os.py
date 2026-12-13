"""Institute Campus OS APIs (Learning / Growth / Commerce) + public verify."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Body, Depends, File, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_institute_member
from backend.app.core.pagination import PageParams, page_params
from backend.app.core.campus_modules import (
    MODULE_AI_SITE,
    MODULE_ANALYTICS,
    MODULE_ASSESSMENTS,
    MODULE_ATTENDANCE,
    MODULE_AUDIT_EXPORT,
    MODULE_BLOG,
    MODULE_CERTIFICATES,
    MODULE_COURSES,
    MODULE_DOCUMENT_VAULT,
    MODULE_ENQUIRY_CRM,
    MODULE_EVENTS,
    MODULE_FEE_PLANS,
    MODULE_LEGAL_PAGES,
    MODULE_LIVE_CLASSES,
    MODULE_LOCATIONS,
    MODULE_PARENT_PORTAL,
    MODULE_PAYMENTS_BYOK,
    MODULE_RBAC,
    MODULE_REFERRALS,
    MODULE_REGISTRATION,
    MODULE_SOCIAL,
    MODULE_TRAINERS,
    MODULE_WHATSAPP,
    MODULE_WHITE_LABEL_SITE,
)
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import User
from backend.app.models.enums import InstituteMemberRole
from backend.app.services import campus_complete_service as complete
from backend.app.services import campus_entitlements_service as entitlements
from backend.app.services import campus_list_service as campus_list
from backend.app.services import campus_media_library_service as media_library
from backend.app.services import campus_media_service
from backend.app.services import campus_os_service as campus
from backend.app.services import campus_rbac_service as rbac
from backend.app.services import institute_service
from backend.app.core.campus_site_sections import normalize_gallery_item_ids
from backend.app.models.campus_os import (
    InstituteAssessment,
    InstituteBlogPost,
    InstituteCourse,
    InstituteDocument,
    InstituteEvent,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteParentLink,
    InstituteReferralCode,
    InstituteSocialPost,
    InstituteTrainer,
)

router = APIRouter(prefix="/institute/campus", tags=["campus-os"])
public_router = APIRouter(prefix="/site/campus-os", tags=["campus-os-public"])
student_router = APIRouter(prefix="/me/campus", tags=["campus-os-student"])


def _admin(ctx):
    user, institute, member = ctx
    institute_service.require_active(institute)
    return user, institute, member


def _rbac(member, *roles: InstituteMemberRole):
    complete.require_roles(member, *roles)


@router.get("/entitlements")
def get_entitlements(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(entitlements.entitlements_payload(db, institute))


@router.get("/analytics")
def analytics(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _m = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_ANALYTICS)
    return ok(campus.analytics_summary(db, institute))


# --- Learning ---
@router.get("/trainers")
def trainers(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    specialty: str | None = Query(None, max_length=120),
    visibility: str | None = Query(None, max_length=20),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_TRAINERS)
    return ok(campus_list.page_trainers(
        db, institute, params, q=q, status=status, specialty=specialty, visibility=visibility,
    ))


@router.post("/trainers")
def create_trainer(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = _admin(ctx)
    result = campus.upsert_trainer(db, institute, body)
    db.commit()
    return ok(result)


@router.put("/trainers/{trainer_id}")
def update_trainer(trainer_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_trainer(db, institute, body, trainer_id)
    db.commit()
    return ok(result)


@router.get("/trainers/{trainer_id}")
def get_trainer(trainer_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_TRAINERS)
    return ok(campus.get_trainer(db, institute, trainer_id))


@router.delete("/trainers/{trainer_id}")
def delete_trainer(trainer_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_TRAINERS)
    result = campus_list.delete_row(db, InstituteTrainer, institute, trainer_id, label="Trainer")
    db.commit()
    return ok(result)


@router.post("/trainers/bulk-delete")
def bulk_delete_trainers(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_TRAINERS)
    result = campus_list.bulk_delete_rows(db, InstituteTrainer, institute, body.get("ids") or [], label="Trainer")
    db.commit()
    return ok(result)


@router.get("/courses")
def courses(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    category: str | None = Query(None, max_length=120),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_COURSES)
    return ok(campus_list.page_courses(db, institute, params, q=q, status=status, category=category))


@router.post("/courses")
def create_course(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_course(db, institute, body)
    db.commit()
    return ok(result)


@router.put("/courses/{course_id}")
def update_course(course_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_course(db, institute, body, course_id)
    db.commit()
    return ok(result)


@router.get("/courses/{course_id}")
def get_course(course_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_COURSES)
    return ok(campus.get_course(db, institute, course_id))


@router.delete("/courses/{course_id}")
def delete_course(course_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_COURSES)
    result = campus_list.delete_row(db, InstituteCourse, institute, course_id, label="Course")
    db.commit()
    return ok(result)


@router.post("/courses/bulk-delete")
def bulk_delete_courses(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_COURSES)
    result = campus_list.bulk_delete_rows(db, InstituteCourse, institute, body.get("ids") or [], label="Course")
    db.commit()
    return ok(result)


@router.post("/uploads")
async def upload_course_media(
    kind: str = "image",
    file: UploadFile = File(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    # Shared media upload for courses, social, events, trainers, certificates, vault.
    media_modules = (
        MODULE_COURSES, MODULE_SOCIAL, MODULE_EVENTS, MODULE_TRAINERS,
        MODULE_CERTIFICATES, MODULE_DOCUMENT_VAULT, MODULE_BLOG,
    )
    if not any(entitlements.has_module(db, institute, m) for m in media_modules):
        entitlements.assert_module(db, institute, MODULE_COURSES)
    # Enforce plan storage before writing; count already-used MB against the new file size.
    used_mb = campus_media_service.storage_used_mb(institute.id)
    entitlements.assert_cap(db, institute, "storage_mb_max", used_mb)
    result = await campus_media_service.save_upload(institute.id, file, kind)
    return ok(result)


@router.get("/media/{institute_id}/{filename}", include_in_schema=False)
def get_course_media(institute_id: uuid.UUID, filename: str):
    """Public on purpose: course cover / video / brochure on the campus site."""
    path = campus_media_service.media_path(institute_id, filename)
    if path is None:
        raise AppError("NOT_FOUND", "Media not found.", 404)
    return FileResponse(
        path,
        media_type=campus_media_service.media_type_of(path),
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/batches")
def batches(course_id: uuid.UUID | None = None, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_COURSES)
    return ok({"items": campus.list_batches(db, institute, course_id)})


@router.post("/batches")
def create_batch(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.create_batch(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/batch-enrollments")
def batch_enrollments(
    course_id: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    return ok({"items": campus.list_batch_enrollments(db, institute, course_id=course_id, batch_id=batch_id)})


@router.post("/batch-enrollments")
def enroll_batch(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.enroll_batch_students(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/course-students")
def course_students(
    course_id: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    return ok({"items": campus.list_course_students(db, institute, course_id=course_id, batch_id=batch_id)})


@router.get("/attendance")
def list_attendance(
    q: str | None = Query(None, max_length=200),
    present: str | None = Query(None, max_length=20),
    batch_id: str | None = Query(None, max_length=64),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_ATTENDANCE)
    return ok(campus_list.page_attendance(db, institute, params, q=q, present=present, batch_id=batch_id))


@router.post("/attendance")
def attendance(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.mark_attendance(db, institute, body)
    db.commit()
    return ok(result)


@router.delete("/attendance/{attendance_id}")
def delete_attendance(attendance_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_ATTENDANCE)
    from backend.app.models.campus_os import InstituteAttendance
    result = campus_list.delete_row(db, InstituteAttendance, institute, attendance_id, label="Attendance")
    db.commit()
    return ok(result)


@router.post("/attendance/bulk-delete")
def bulk_delete_attendance(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_ATTENDANCE)
    from backend.app.models.campus_os import InstituteAttendance
    result = campus_list.bulk_delete_rows(db, InstituteAttendance, institute, body.get("ids") or [], label="Attendance")
    db.commit()
    return ok(result)


@router.get("/live-classes")
def live_classes(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    return ok(campus_list.page_live_classes(db, institute, params, q=q, status=status))


@router.post("/live-classes")
def create_live(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.create_live_class(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/live-classes/{live_id}")
def get_live(live_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    return ok(campus.get_live_class(db, institute, live_id))


@router.put("/live-classes/{live_id}")
def update_live(
    live_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    _u, institute, _m = _admin(ctx)
    result = campus.update_live_class(db, institute, live_id, body)
    db.commit()
    return ok(result)


@router.delete("/live-classes/{live_id}")
def delete_live(live_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    result = campus_list.delete_row(db, InstituteLiveClass, institute, live_id, label="Live class")
    db.commit()
    return ok(result)


@router.post("/live-classes/bulk-delete")
def bulk_delete_live(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    result = campus_list.bulk_delete_rows(db, InstituteLiveClass, institute, body.get("ids") or [], label="Live class")
    db.commit()
    return ok(result)


@router.get("/zoom")
def zoom_get(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    return ok(campus.zoom_settings_out(institute))


@router.put("/zoom")
def zoom_put(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "settings.manage")
    result = campus.save_zoom_settings(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/assessments")
def assessments(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    return ok(campus_list.page_assessments(db, institute, params, q=q, status=status))


@router.post("/assessments")
def create_assessment(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_assessment(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/assessments/{assessment_id}")
def get_assessment(assessment_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    return ok(campus.get_assessment(db, institute, assessment_id))


@router.put("/assessments/{assessment_id}")
def update_assessment(
    assessment_id: uuid.UUID,
    body: dict = Body(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_assessment(db, institute, body, assessment_id)
    db.commit()
    return ok(result)


@router.delete("/assessments/{assessment_id}")
def delete_assessment(assessment_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    result = campus_list.delete_row(db, InstituteAssessment, institute, assessment_id, label="Assessment")
    db.commit()
    return ok(result)


@router.post("/assessments/bulk-delete")
def bulk_delete_assessments(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    result = campus_list.bulk_delete_rows(db, InstituteAssessment, institute, body.get("ids") or [], label="Assessment")
    db.commit()
    return ok(result)


@router.post("/assessments/{assessment_id}/questions")
def add_question(assessment_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.add_question(db, institute, assessment_id, body)
    db.commit()
    return ok(result)


@router.post("/assessments/{assessment_id}/attempts")
def attempt(assessment_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, _m = ctx
    student_id = uuid.UUID(str(body.get("user_id") or user.id))
    result = campus.submit_attempt(db, institute, assessment_id, student_id, body.get("answers") or {})
    db.commit()
    return ok(result)


@router.get("/certificate-templates")
def certificate_templates(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    campus.ensure_default_certificate_template(db, institute)
    db.commit()
    return ok({"items": campus.list_certificate_templates(db, institute)})


@router.post("/certificate-templates")
def create_certificate_template(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.upsert_certificate_template(db, institute, body)
    db.commit()
    return ok(result)


@router.put("/certificate-templates/{template_id}")
def update_certificate_template(
    template_id: uuid.UUID,
    body: dict = Body(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.upsert_certificate_template(db, institute, body, template_id)
    db.commit()
    return ok(result)


@router.get("/certificates")
def certificates(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    return ok(campus_list.page_certificates(db, institute, params, q=q, status=status))


@router.post("/certificates")
def issue_cert(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.TRAINER, InstituteMemberRole.EDITOR)
    result = campus.issue_certificate(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/certificates/{cert_id}/pdf")
def cert_pdf(cert_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    from backend.app.models.campus_os import InstituteCertificate
    cert = db.get(InstituteCertificate, cert_id)
    if cert is None or cert.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Certificate not found.", 404)
    data = complete.certificate_pdf_bytes(db, cert)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{cert.public_code}.pdf"'})


@router.get("/certificates/{cert_id}/image")
def cert_image(cert_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    from backend.app.models.campus_os import InstituteCertificate
    cert = db.get(InstituteCertificate, cert_id)
    if cert is None or cert.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Certificate not found.", 404)
    data = complete.certificate_png_bytes(db, cert)
    return Response(
        content=data,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="{cert.public_code}.png"'},
    )


@router.post("/certificates/{cert_id}/revoke")
def revoke_cert(cert_id: uuid.UUID, body: dict = Body(default={}), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.revoke_certificate(db, institute, cert_id, str(body.get("reason") or ""))
    db.commit()
    return ok(result)


@router.post("/certificates/bulk-revoke")
def bulk_revoke_certs(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    result = campus_list.bulk_revoke_certificates(
        db, institute, body.get("ids") or [], str(body.get("reason") or "Bulk revoke"),
    )
    db.commit()
    return ok(result)


@router.get("/blog")
def blog(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_BLOG)
    return ok(campus_list.page_blog(db, institute, params, q=q, status=status))


@router.post("/blog")
def create_blog(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_blog(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/blog/{post_id}")
def get_blog_post(post_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_BLOG)
    return ok(campus.get_blog_post(db, institute, post_id))


@router.put("/blog/{post_id}")
def update_blog(post_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_blog(db, institute, body, post_id)
    db.commit()
    return ok(result)


@router.delete("/blog/{post_id}")
def delete_blog(post_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_BLOG)
    result = campus_list.delete_row(db, InstituteBlogPost, institute, post_id, label="Blog post")
    db.commit()
    return ok(result)


@router.post("/blog/bulk-delete")
def bulk_delete_blog(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_BLOG)
    result = campus_list.bulk_delete_rows(db, InstituteBlogPost, institute, body.get("ids") or [], label="Blog post")
    db.commit()
    return ok(result)


@router.get("/legal")
def legal_list(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    if not entitlements.has_module(db, institute, MODULE_LEGAL_PAGES):
        return ok({"items": [], "total": 0, "page": params.page, "page_size": params.page_size})
    campus.ensure_legal_templates(db, institute)
    db.commit()
    return ok(campus_list.page_legal(db, institute, params, q=q, status=status))


@router.get("/legal/{page_key}")
def legal_get(page_key: str, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    return ok(campus.get_legal_page(db, institute, page_key))


@router.put("/legal/{page_key}")
def legal_save(page_key: str, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    result = campus.save_legal_page(db, institute, page_key, body)
    db.commit()
    return ok(result)


@router.post("/legal/{page_key}/ai-draft")
def legal_ai_draft(page_key: str, body: dict = Body(default={}), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.ai_legal_draft(db, institute, page_key, body or {})
    db.commit()
    return ok(result)


@router.delete("/legal/{page_key}")
def legal_delete(page_key: str, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.delete_legal_page(db, institute, page_key)
    db.commit()
    return ok(result)


@router.post("/legal/bulk-delete")
def legal_bulk_delete(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    keys = [str(k).strip() for k in (body.get("ids") or body.get("page_keys") or []) if str(k).strip()]
    deleted = 0
    for key in keys[:campus_list.BULK_MAX]:
        try:
            campus.delete_legal_page(db, institute, key)
            deleted += 1
        except AppError:
            continue
    db.commit()
    return ok({"deleted": deleted})


# --- Growth ---
@router.get("/social/accounts")
def social_accounts(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    items = campus.list_social_accounts(db, institute)
    db.commit()  # persist status repairs (e.g. connected → local without token)
    return ok({"items": items})


@router.post("/social/accounts")
def social_connect(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.connect_social_account(db, institute, user.id, body)
    db.commit()
    return ok(result)


@router.post("/social/accounts/auto-connect")
def social_auto_connect(body: dict = Body(default={}), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.auto_connect_social_accounts(db, institute, user.id, body or {})
    db.commit()
    return ok(result)


@router.post("/social/ai-draft")
def social_ai_draft(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    result = campus.ai_social_draft(
        db, institute, str(body.get("brief") or ""),
        body.get("networks") if isinstance(body.get("networks"), list) else list(campus.SOCIAL_NETWORKS),
    )
    db.commit()
    return ok(result)


@router.get("/social/posts")
def social_posts(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    return ok(campus_list.page_social_posts(db, institute, params, q=q, status=status))


@router.post("/social/posts")
def social_create_post(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, _m = _admin(ctx)
    result = campus.create_social_post(db, institute, user.id, body)
    db.commit()
    return ok(result)


@router.get("/social/posts/{post_id}")
def social_get_post(post_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    return ok(campus.get_social_post(db, institute, post_id))


@router.put("/social/posts/{post_id}")
def social_update_post(post_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.update_social_post(db, institute, post_id, body)
    db.commit()
    return ok(result)


@router.post("/social/posts/{post_id}/approve")
def social_approve(post_id: uuid.UUID, body: dict = Body(default={}), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.approve_social_post(db, institute, post_id, body or {})
    db.commit()
    return ok(result)


@router.post("/social/posts/{post_id}/publish")
def social_publish(post_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    ids = body.get("account_ids") if isinstance(body.get("account_ids"), list) else []
    result = campus.publish_social_post_now(db, institute, post_id, [str(x) for x in ids])
    db.commit()
    return ok(result)


@router.delete("/social/posts/{post_id}")
def social_delete_post(post_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    result = campus_list.delete_row(db, InstituteSocialPost, institute, post_id, label="Social post")
    db.commit()
    return ok(result)


@router.post("/social/posts/bulk-delete")
def social_bulk_delete(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    result = campus_list.bulk_delete_rows(db, InstituteSocialPost, institute, body.get("ids") or [], label="Social post")
    db.commit()
    return ok(result)


@router.get("/events")
def events(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_EVENTS)
    return ok(campus_list.page_events(db, institute, params, q=q, status=status))


@router.post("/events")
def create_event(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_event(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/events/{event_id}")
def get_event(event_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_EVENTS)
    return ok(campus.get_event(db, institute, event_id))


@router.put("/events/{event_id}")
def update_event(
    event_id: uuid.UUID,
    body: dict = Body(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = _admin(ctx)
    result = campus.upsert_event(db, institute, body, event_id)
    db.commit()
    return ok(result)


@router.delete("/events/{event_id}")
def delete_event(event_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_EVENTS)
    result = campus_list.delete_row(db, InstituteEvent, institute, event_id, label="Event")
    db.commit()
    return ok(result)


@router.post("/events/bulk-delete")
def bulk_delete_events(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_EVENTS)
    result = campus_list.bulk_delete_rows(db, InstituteEvent, institute, body.get("ids") or [], label="Event")
    db.commit()
    return ok(result)


@router.get("/referrals")
def referrals(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_REFERRALS)
    return ok(campus_list.page_referrals(db, institute, params, q=q, status=status))


@router.post("/referrals")
def create_referral(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.create_referral(db, institute, body)
    db.commit()
    return ok(result)


@router.delete("/referrals/{referral_id}")
def delete_referral(referral_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_REFERRALS)
    result = campus_list.delete_row(db, InstituteReferralCode, institute, referral_id, label="Referral")
    db.commit()
    return ok(result)


@router.post("/referrals/bulk-delete")
def bulk_delete_referrals(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_REFERRALS)
    result = campus_list.bulk_delete_rows(db, InstituteReferralCode, institute, body.get("ids") or [], label="Referral")
    db.commit()
    return ok(result)


@router.get("/whatsapp")
def wa_get(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_WHATSAPP)
    return ok(campus.whatsapp_settings_out(institute))


@router.put("/whatsapp")
def wa_put(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "settings.manage")
    result = campus.save_whatsapp_settings(db, institute, body)
    db.commit()
    return ok(result)


# --- Commerce ---
@router.get("/locations")
def locations(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_LOCATIONS)
    return ok(campus_list.page_locations(db, institute, params, q=q, status=status))


@router.post("/locations")
def create_location(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.create_location(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/locations/{location_id}")
def get_location(location_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    return ok(campus.get_location(db, institute, location_id))


@router.put("/locations/{location_id}")
def update_location(
    location_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = campus.update_location(db, institute, location_id, body)
    db.commit()
    return ok(result)


@router.delete("/locations/{location_id}")
def delete_location(location_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_LOCATIONS)
    result = campus_list.delete_row(db, InstituteLocation, institute, location_id, label="Location")
    db.commit()
    return ok(result)


@router.post("/locations/bulk-delete")
def bulk_delete_locations(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_LOCATIONS)
    result = campus_list.bulk_delete_rows(db, InstituteLocation, institute, body.get("ids") or [], label="Location")
    db.commit()
    return ok(result)


@router.get("/payments-byok")
def payments_get(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_PAYMENTS_BYOK)
    return ok(campus.payments_byok_out(institute))


@router.put("/payments-byok")
def payments_put(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "settings.manage")
    result = campus.save_payments_byok(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/ai-keys")
def ai_keys_get(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    return ok(campus.institute_ai_out(institute))


@router.put("/ai-keys")
def ai_keys_put(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "settings.manage")
    result = campus.save_institute_ai(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/fee-plans")
def fee_plans(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    return ok({"items": campus.list_fee_plans(db, institute)})


@router.post("/fee-plans")
def create_fee_plan(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.create_fee_plan(db, institute, body)
    db.commit()
    return ok(result)


@router.get("/student-fees")
def student_fees(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    return ok(campus_list.page_student_fees(db, institute, params, q=q, status=status))


@router.post("/student-fees")
def create_student_fee(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = _admin(ctx)
    result = campus.create_student_fee(db, institute, body)
    db.commit()
    return ok(result)


@router.post("/student-fees/bulk-cancel")
def bulk_cancel_fees(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.ACCOUNTANT)
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    result = campus_list.bulk_cancel_unpaid_fees(db, institute, body.get("ids") or [])
    db.commit()
    return ok(result)


@router.post("/student-fees/{fee_id}/refund")
def refund_fee(fee_id: uuid.UUID, body: dict = Body(default={}), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.ACCOUNTANT)
    result = campus.mark_fee_refund(db, institute, fee_id, body)
    db.commit()
    return ok(result)


@router.post("/student-fees/{fee_id}/pay-link")
def fee_pay_link(fee_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.ACCOUNTANT, InstituteMemberRole.STAFF)
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    from backend.app.models.campus_os import InstituteStudentFee
    fee = db.get(InstituteStudentFee, fee_id)
    if fee is None or fee.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Fee not found.", 404)
    result = complete.create_fee_payment_link(db, institute, fee)
    db.commit()
    return ok(result)


@router.get("/documents")
def list_docs(
    user_id: uuid.UUID | None = None,
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_DOCUMENT_VAULT)
    if user_id is not None:
        # Keep narrow student vault dumps unpaginated for wizards.
        return ok({"items": campus.list_documents(db, institute, user_id)})
    return ok(campus_list.page_documents(db, institute, params, q=q, status=status))


@router.post("/documents")
def add_doc(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    entitlements.assert_module(db, institute, MODULE_DOCUMENT_VAULT)
    result = campus.add_document(db, institute, user.id, body)
    db.commit()
    return ok(result)


@router.delete("/documents/{doc_id}")
def delete_doc(doc_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    entitlements.assert_module(db, institute, MODULE_DOCUMENT_VAULT)
    result = campus_list.delete_row(db, InstituteDocument, institute, doc_id, label="Document")
    db.commit()
    return ok(result)


@router.post("/documents/bulk-delete")
def bulk_delete_docs(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    entitlements.assert_module(db, institute, MODULE_DOCUMENT_VAULT)
    result = campus_list.bulk_delete_rows(db, InstituteDocument, institute, body.get("ids") or [], label="Document")
    db.commit()
    return ok(result)


@router.get("/parent-links")
def parent_links(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_PARENT_PORTAL)
    return ok(campus_list.page_parent_links(db, institute, params, q=q, status=status))


@router.post("/parent-links")
def parent_link(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    entitlements.assert_module(db, institute, MODULE_PARENT_PORTAL)
    result = campus.create_parent_link(db, institute, body)
    db.commit()
    return ok(result)


@router.delete("/parent-links/{link_id}")
def delete_parent_link(link_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    entitlements.assert_module(db, institute, MODULE_PARENT_PORTAL)
    result = campus_list.delete_row(db, InstituteParentLink, institute, link_id, label="Parent link")
    db.commit()
    return ok(result)


@router.post("/parent-links/bulk-delete")
def bulk_delete_parent_links(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    entitlements.assert_module(db, institute, MODULE_PARENT_PORTAL)
    result = campus_list.bulk_delete_rows(db, InstituteParentLink, institute, body.get("ids") or [], label="Parent link")
    db.commit()
    return ok(result)


@router.get("/enquiries")
def enquiries_board(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    board: bool = Query(True),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_ENQUIRY_CRM)
    # Paginated list when search/filter/paging requested; otherwise Kanban board payload.
    if board and not q and not status and params.page == 1 and params.page_size == 20:
        return ok(complete.list_enquiries_by_stage(db, institute))
    return ok(campus_list.page_enquiries(db, institute, params, q=q, status=status))

@router.patch("/enquiries/{request_id}")
def enquiry_stage(request_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_ENQUIRY_CRM)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    result = complete.set_enquiry_stage(db, institute, request_id, str(body.get("status") or body.get("stage") or ""))
    db.commit()
    return ok(result)


@router.post("/enquiries/bulk-archive")
def enquiries_bulk_archive(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_ENQUIRY_CRM)
    _rbac(member, InstituteMemberRole.STAFF, InstituteMemberRole.COUNSELOR)
    result = campus_list.bulk_archive_contact_requests(db, institute, body.get("ids") or [])
    db.commit()
    return ok(result)


@router.get("/ai-site")
def ai_site_get(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_AI_SITE)
    return ok(complete.ai_site_status(institute))


@router.post("/ai-site")
def ai_site(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.EDITOR, InstituteMemberRole.STAFF)
    entitlements.assert_module(db, institute, MODULE_AI_SITE)
    apply = body.get("apply")
    apply_flag = True if apply is None else bool(apply)
    result = complete.ai_restyle_site(
        db,
        institute,
        str(body.get("brief") or ""),
        tone=str(body.get("tone") or ""),
        apply=apply_flag,
    )
    db.commit()
    return ok(result)


@router.post("/ai-site/apply")
def ai_site_apply(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.EDITOR, InstituteMemberRole.STAFF)
    entitlements.assert_module(db, institute, MODULE_AI_SITE)
    result = complete.ai_apply_site_copy(db, institute, body if isinstance(body, dict) else {})
    db.commit()
    return ok(result)


@router.post("/ai-site/restore/{history_id}")
def ai_site_restore(history_id: str, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    _rbac(member, InstituteMemberRole.EDITOR, InstituteMemberRole.STAFF)
    entitlements.assert_module(db, institute, MODULE_AI_SITE)
    result = complete.ai_restore_site_history(db, institute, history_id)
    db.commit()
    return ok(result)


@router.post("/whatsapp/test")
def wa_test(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_WHATSAPP)
    result = complete.send_whatsapp_template(
        institute,
        to_phone=str(body.get("to_phone") or ""),
        template_name=str(body.get("template_name") or "hello_world"),
        body_params=body.get("body_params") if isinstance(body.get("body_params"), list) else None,
    )
    return ok(result)


# --- Student (managed candidate) ---
@student_router.get("/certificates")
def my_certs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": campus.student_my_certificates(db, user.id)})


@student_router.get("/fees")
def my_fees(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": campus.student_my_fees(db, user.id)})


@student_router.post("/fees/{fee_id}/pay-link")
def my_fee_pay(fee_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.models.campus_os import InstituteStudentFee
    fee = db.get(InstituteStudentFee, fee_id)
    if fee is None or fee.user_id != user.id:
        raise AppError("NOT_FOUND", "Fee not found.", 404)
    institute = institute_service.managed_institute_for_user(db, user.id)
    if institute is None or fee.institute_id != institute.id:
        raise AppError("FORBIDDEN", "Not your campus fee.", 403)
    result = complete.create_fee_payment_link(db, institute, fee)
    db.commit()
    return ok(result)


@student_router.get("/live-classes")
def my_live(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": campus.student_my_live_classes(db, user.id)})


@student_router.get("/assessments")
def my_assessments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": campus.student_my_assessments(db, user.id)})


@student_router.post("/assessments/{assessment_id}/attempts")
def my_attempt(assessment_id: uuid.UUID, body: dict = Body(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    institute = institute_service.managed_institute_for_user(db, user.id)
    if institute is None:
        raise AppError("NOT_CAMPUS", "You are not enrolled at a campus.", 404)
    result = campus.submit_attempt(db, institute, assessment_id, user.id, body.get("answers") or {})
    db.commit()
    return ok(result)


@router.post("/home/{section}/ai-draft")
def home_section_ai_draft(
    section: str, body: dict = Body(default={}), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    _u, institute, member = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_WHITE_LABEL_SITE)
    rbac.require_permission(db, institute, member, "cms.edit")
    result = campus.ai_home_section_draft(db, institute, section, body or {})
    db.commit()
    return ok(result)


@router.get("/media-library")
def media_library_list(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    return ok(campus_list.page_media(db, institute, params, q=q, status=status))


@router.post("/media-library")
async def media_library_upload(
    kind: str = "image",
    file: UploadFile = File(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "media.manage")
    result = await media_library.create_from_upload(db, institute, user.id, file, kind)
    rbac.record_audit(db, institute, user.id, "media.upload", target=result.get("id") or "")
    db.commit()
    return ok(result)


@router.patch("/media-library/{asset_id}")
def media_library_patch(
    asset_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "media.manage")
    result = media_library.update_media(db, institute, asset_id, body or {})
    rbac.record_audit(db, institute, user.id, "media.update", target=str(asset_id))
    db.commit()
    return ok(result)


@router.delete("/media-library/{asset_id}")
def media_library_delete(asset_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "media.manage")
    result = media_library.delete_media(db, institute, asset_id)
    rbac.record_audit(db, institute, user.id, "media.delete", target=str(asset_id))
    db.commit()
    return ok(result)


@router.post("/media-library/bulk-delete")
def media_library_bulk_delete(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "media.manage")
    result = campus_list.bulk_delete_rows(
        db, InstituteMediaAsset, institute, body.get("ids") or [], label="Media asset",
    )
    rbac.record_audit(db, institute, user.id, "media.bulk_delete", meta=result)
    db.commit()
    return ok(result)


@router.get("/permissions")
def permissions_catalog(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_RBAC)
    return ok({"items": rbac.permissions_catalog()})


@router.get("/roles")
def roles_list(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, member = ctx
    rbac.require_permission(db, institute, member, "roles.manage")
    rbac.list_roles(db, institute)  # ensure system roles
    db.commit()
    return ok(campus_list.page_roles(db, institute, params, q=q, status=status))


@router.post("/roles")
def roles_create(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "roles.manage")
    result = rbac.save_role(db, institute, body or {})
    rbac.record_audit(db, institute, user.id, "roles.create", target=result.get("id") or "")
    db.commit()
    return ok(result)


@router.put("/roles/{role_id}")
def roles_update(
    role_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "roles.manage")
    result = rbac.save_role(db, institute, body or {}, role_id=role_id)
    rbac.record_audit(db, institute, user.id, "roles.update", target=str(role_id))
    db.commit()
    return ok(result)


@router.delete("/roles/{role_id}")
def roles_delete(role_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "roles.manage")
    result = rbac.delete_role(db, institute, role_id)
    rbac.record_audit(db, institute, user.id, "roles.delete", target=str(role_id))
    db.commit()
    return ok(result)


@router.post("/roles/bulk-delete")
def roles_bulk_delete(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "roles.manage")
    deleted = 0
    errors: list[str] = []
    for raw in (body.get("ids") or [])[:campus_list.BULK_MAX]:
        try:
            rid = uuid.UUID(str(raw))
            rbac.delete_role(db, institute, rid)
            deleted += 1
        except Exception as exc:  # noqa: BLE001 — collect per-id failures
            errors.append(str(exc))
    rbac.record_audit(db, institute, user.id, "roles.bulk_delete", meta={"deleted": deleted})
    db.commit()
    return ok({"deleted": deleted, "errors": errors})


@router.get("/team")
def team_list(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _u, institute, _m = ctx
    entitlements.assert_module(db, institute, MODULE_RBAC)
    rbac.list_team(db, institute)
    db.commit()
    return ok(campus_list.page_team(db, institute, params, q=q, status=status))


@router.post("/team/invite")
def team_invite(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "roles.manage")
    result = rbac.invite_staff(db, institute, body or {}, user)
    db.commit()
    return ok(result)


@router.patch("/team/{member_id}")
def team_assign_role(
    member_id: uuid.UUID, body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    user, institute, member = _admin(ctx)
    rbac.require_permission(db, institute, member, "roles.manage")
    result = rbac.assign_member_role(db, institute, member_id, body.get("custom_role_id"))
    rbac.record_audit(db, institute, user.id, "team.assign_role", target=str(member_id), meta=body or {})
    db.commit()
    return ok(result)


@router.get("/audit/export")
def audit_export(format: str = "json", ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    entitlements.assert_module(db, institute, MODULE_AUDIT_EXPORT)
    rbac.require_permission(db, institute, member, "audit.export")
    media_type, filename, data = rbac.export_audit(db, institute, format)
    rbac.record_audit(db, institute, user.id, "audit.export", target=format)
    db.commit()
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/social/oauth/{network}/start")
def social_oauth_start(network: str, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    result = complete.social_oauth_start(db, institute, network, user.id)
    db.commit()
    return ok(result)


@router.get("/social/oauth/{network}/callback")
def social_oauth_callback(
    network: str,
    code: str = "",
    state: str = "",
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    user, institute, member = _admin(ctx)
    institute_service.require_admin_member(member)
    result = complete.social_oauth_callback(db, institute, network, code=code, state=state, actor_id=user.id)
    db.commit()
    return ok(result)


# --- Public (campus host) ---
def _public_institute(db: Session, request: Request):
    institute, _resolution = institute_service.institute_for_public_host(db, request.url.hostname or "")
    return institute


@public_router.get("/verify/{public_code}")
def verify_cert(public_code: str, db: Session = Depends(get_db)):
    return ok(campus.verify_certificate(db, public_code))


@public_router.get("/certificates/{public_code}/pdf")
def public_cert_pdf(public_code: str, db: Session = Depends(get_db)):
    from backend.app.models.campus_os import InstituteCertificate
    from sqlalchemy import select
    cert = db.scalar(select(InstituteCertificate).where(InstituteCertificate.public_code == public_code))
    if cert is None or cert.status != "issued":
        raise AppError("NOT_FOUND", "Certificate not found.", 404)
    data = complete.certificate_pdf_bytes(db, cert)
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{cert.public_code}.pdf"'})


@public_router.get("/certificates/{public_code}/image")
def public_cert_image(public_code: str, db: Session = Depends(get_db)):
    from backend.app.models.campus_os import InstituteCertificate
    from sqlalchemy import select
    cert = db.scalar(select(InstituteCertificate).where(InstituteCertificate.public_code == public_code))
    if cert is None or cert.status != "issued":
        raise AppError("NOT_FOUND", "Certificate not found.", 404)
    data = complete.certificate_png_bytes(db, cert)
    return Response(
        content=data,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="{cert.public_code}.png"'},
    )


@public_router.post("/payments/{institute_id}/{token}/webhook")
async def byok_webhook(institute_id: uuid.UUID, token: str, request: Request, db: Session = Depends(get_db)):
    from backend.app.models.institute import Institute
    institute = db.get(Institute, institute_id)
    if institute is None:
        raise AppError("NOT_FOUND", "Not found", 404)
    body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    result = complete.handle_institute_payment_webhook(db, institute, token, headers, body)
    db.commit()
    return ok(result)


@public_router.get("/catalogue/courses")
def public_course_catalogue(request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None or not entitlements.has_module(db, institute, MODULE_COURSES):
        return ok({"items": []})
    return ok({"items": campus.list_courses(db, institute, published_only=True)})


@public_router.get("/catalogue/courses/{slug_or_id}")
def public_course_detail(slug_or_id: str, request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None or not entitlements.has_module(db, institute, MODULE_COURSES):
        raise AppError("NOT_FOUND", "Course not found.", 404)
    return ok(campus.get_public_course(db, institute, slug_or_id))


@public_router.get("/catalogue/blog")
def public_blog(request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None or not entitlements.has_module(db, institute, MODULE_BLOG):
        return ok({"items": []})
    return ok({"items": campus.list_blog(db, institute, published_only=True)})


@public_router.get("/catalogue/blog/{slug_or_id}")
def public_blog_detail(slug_or_id: str, request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None or not entitlements.has_module(db, institute, MODULE_BLOG):
        raise AppError("NOT_FOUND", "Post not found.", 404)
    return ok(campus.get_public_blog_post(db, institute, slug_or_id))


@public_router.get("/catalogue/trainers")
def public_trainers(request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None or not entitlements.has_module(db, institute, MODULE_TRAINERS):
        return ok({"items": []})
    return ok({"items": campus.list_trainers(db, institute, public_only=True)})


@public_router.get("/catalogue/trainers/{trainer_id}")
def public_trainer_detail(trainer_id: str, request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None or not entitlements.has_module(db, institute, MODULE_TRAINERS):
        raise AppError("NOT_FOUND", "Trainer not found.", 404)
    return ok(campus.get_public_trainer(db, institute, trainer_id))


@public_router.get("/catalogue/gallery")
def public_gallery(request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None:
        return ok({"items": []})
    stored = dict(institute.settings or {})
    ids = normalize_gallery_item_ids(stored.get("site_gallery_item_ids"))
    return ok({"items": media_library.public_gallery(db, institute, ids)})


@public_router.get("/catalogue/legal/{page_key}")
def public_legal(page_key: str, request: Request, db: Session = Depends(get_db)):
    institute = _public_institute(db, request)
    if institute is None:
        return ok(None)
    return ok(campus.public_legal(db, institute, page_key))


@public_router.post("/register")
def public_register(request: Request, body: dict = Body(...), db: Session = Depends(get_db)):
    from backend.app.core.errors import AppError

    institute = _public_institute(db, request)
    if institute is None:
        raise AppError("NOT_CAMPUS", "Course registration is only available on a campus site.", 404)
    entitlements.assert_module(db, institute, MODULE_REGISTRATION)
    result = campus.register_for_course(db, institute, body)
    db.commit()
    return ok(result)
