import uuid

from fastapi import APIRouter, BackgroundTasks, Body, Depends, File, Query, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, get_mailer, require_institute_member
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.core.cookies import set_institute_cookie
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.core.pagination import PageParams, page_params
from backend.app.core.plans import PLAN_LIMITS
from backend.app.models import AssignmentStatus, Plan, PlanKind, User
from backend.app.core.security import create_institute_context_token
from backend.app.schemas.institute import (
    ContactRequestStatusIn,
    InstituteContextIn,
    InstituteProfileIn,
    InstituteSettingsIn,
    InviteIn,
    PlacementPushIn,
    TestEmailIn,
)
from backend.app.services import billing_service, institute_logo_service, institute_service
from backend.app.services.tenant_context import select_membership
from backend.app.services.email_service import (
    Email,
    EmailSender,
    get_email_sender,
    institute_smtp,
    institute_student_credentials_email,
    institute_student_enrolled_email,
    institute_student_released_email,
    institute_student_suspended_email,
    smtp_configured,
)
from backend.app.services.payments import get_payment_provider
from backend.app.api.application_preparations import InstituteDraftIn, institute_create, institute_list

router = APIRouter(prefix="/institute", tags=["institute"])


def _sender_for(db: Session, institute, mailer: EmailSender) -> EmailSender:
    """Campus mailbox when configured, else the injected mailer (tests override it)."""
    campus = institute_smtp(institute)
    if campus is not None and campus.configured:
        return get_email_sender(db, institute)
    return mailer


@router.post("/application-preparations")
def create_student_preparation(body: InstituteDraftIn, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    return institute_create(body, ctx, db)


@router.get("/application-preparations")
def list_student_preparations(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    return institute_list(ctx, db)


@router.post("/context")
def choose_context(body: InstituteContextIn, response: Response, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """Store a server-signed institute selection. The body is not trusted on any other route."""
    try:
        institute_id = uuid.UUID(body.institute_id)
    except ValueError:
        raise AppError("FORBIDDEN", "You don't have permission to do that.", 403) from None
    member = select_membership(db, user, institute_id)
    set_institute_cookie(response, create_institute_context_token(user.id, user.token_version, institute_id))
    return ok({"institute_id": str(institute_id), "role": member.role.value})


@router.get("/browser-executions")
def browser_executions(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.services import browser_execution_service as executions
    _user, institute, _member = ctx
    return ok({"items": executions.list_executions(db, _user, institute=institute)})


@router.get("/me")
def me(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    return ok({"institute": institute_service.institute_out(db, institute), "role": member.role.value})


@router.get("/dashboard")
def dashboard(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.dashboard(db, institute))


@router.get("/students")
def students(status: AssignmentStatus | None = None, q: str | None = Query(None, max_length=200),
             track: str | None = Query(None, max_length=16),
             params: PageParams = Depends(page_params),
             ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.list_assignments(
        db, institute, params, status=status, q=q, track=track,
    ))


@router.get("/students/{assignment_id}")
def student(assignment_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.student_detail(db, institute, assignment_id))


@router.post("/students/checkout")
def student_checkout(body: InviteIn, ctx=Depends(require_institute_member),
                     db: Session = Depends(get_db), provider=Depends(get_payment_provider)):
    """Pay the placement advance online; the roster seat is created after payment."""
    user, institute, _member = ctx
    details = body.details.model_dump()
    details["enrollment_track"] = "placement"
    result = institute_service.start_student_checkout(
        db, institute, user, provider,
        email=str(body.email), name=body.name, phone=body.phone, note=body.note,
        password=body.password, details=details,
    )
    db.commit()
    return ok(result)


@router.post("/students/{assignment_id}/placement-checkout")
def student_placement_checkout(
    assignment_id: uuid.UUID,
    body: PlacementPushIn,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    provider=Depends(get_payment_provider),
):
    """Upgrade a training-only student to placement after paying the advance."""
    user, institute, _member = ctx
    result = institute_service.start_placement_push_checkout(
        db, institute, user, provider, assignment_id,
        fee_category=body.fee_category, note=body.note,
    )
    db.commit()
    return ok(result)


@router.post("/students/{assignment_id}/balance-checkout")
def student_balance_checkout(
    assignment_id: uuid.UUID,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    provider=Depends(get_payment_provider),
):
    """Collect final placement balance after advance; partner commission accrues on payment."""
    user, institute, _member = ctx
    result = institute_service.start_balance_checkout(
        db, institute, user, provider, assignment_id,
    )
    db.commit()
    return ok(result)


@router.get("/students/orders/{order_id}")
def student_order(order_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    order = institute_service.get_student_order(db, institute, order_id)
    return ok(institute_service.student_order_out(order))


@router.post("/students/invite")
def invite(body: InviteIn, background: BackgroundTasks, ctx=Depends(require_institute_member),
           db: Session = Depends(get_db), mailer: EmailSender = Depends(get_mailer)):
    """Add a training-only student immediately (no placement advance)."""
    user, institute, _member = ctx
    details = body.details.model_dump()
    # Free invite is training-only; placement must go through checkout.
    details["enrollment_track"] = "training"
    details.pop("fee_category", None)
    assignment, temp_password = institute_service.invite_candidate(
        db, institute, body.email, user, body.note, name=body.name, phone=body.phone,
        password=body.password, details=details,
    )
    login_url = institute_service.campus_login_url(db, institute)
    sender = _sender_for(db, institute, mailer)
    db.commit()
    if temp_password:
        background.add_task(
            sender.send,
            institute_student_credentials_email(body.email, institute.name, temp_password, db, login_url=login_url),
        )
    else:
        background.add_task(
            sender.send,
            institute_student_enrolled_email(body.email, institute.name, db, login_url=login_url),
        )
    return ok({
        "assignment": institute_service.assignment_out(assignment, db),
        "account_created": bool(temp_password),
    })


@router.post("/students/bulk")
async def bulk_upload_students(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_mailer),
):
    import csv
    import io

    user, institute, _member = ctx
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE", "CSV file must be 2 MB or smaller.", 413)
    try:
        text_body = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError("INVALID_CSV", "Upload a UTF-8 CSV file with name, email, and phone columns.", 422) from exc
    reader = csv.DictReader(io.StringIO(text_body))
    if not reader.fieldnames:
        raise AppError("INVALID_CSV", "CSV file is empty or missing a header row.", 422)

    login_url = institute_service.campus_login_url(db, institute)
    sender = _sender_for(db, institute, mailer)
    created_count = 0
    skipped_count = 0
    errors: list[dict] = []
    queued_emails: list = []

    for row_num, raw_row in enumerate(reader, start=2):
        if row_num > 501:
            errors.append({"row": row_num, "error": "Stopped after 500 rows."})
            break
        norm = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        name = norm.get("name") or norm.get("full_name") or norm.get("student_name") or ""
        email = norm.get("email") or norm.get("student_email") or ""
        phone = norm.get("phone") or norm.get("mobile") or norm.get("phone_number") or ""
        track = (norm.get("track") or norm.get("enrollment_track") or "training").strip().lower()
        if not any((name, email, phone)):
            continue
        if track == "placement":
            skipped_count += 1
            errors.append({
                "row": row_num,
                "email": email,
                "error": "Placement students need payment. Add them one at a time via Add student (Training + Placement), or upload as training and push later.",
            })
            continue
        try:
            with db.begin_nested():
                assignment, temp_password = institute_service.invite_candidate(
                    db, institute, email, user, "", name=name, phone=phone,
                    details={"enrollment_track": "training"},
                )
            created_count += 1
            if temp_password:
                queued_emails.append(institute_student_credentials_email(email, institute.name, temp_password, db, login_url=login_url))
            else:
                queued_emails.append(institute_student_enrolled_email(email, institute.name, db, login_url=login_url))
        except AppError as exc:
            skipped_count += 1
            errors.append({"row": row_num, "email": email, "error": exc.message})

    db.commit()
    for msg in queued_emails:
        background.add_task(sender.send, msg)
    return ok({"created": created_count, "skipped": skipped_count, "errors": errors[:25]})


@router.post("/students/{assignment_id}/release")
def release(assignment_id: uuid.UUID, background: BackgroundTasks, ctx=Depends(require_institute_member),
            db: Session = Depends(get_db), mailer: EmailSender = Depends(get_mailer)):
    _user, institute, _member = ctx
    row, notify_email = institute_service.release_assignment(db, institute, assignment_id)
    sender = _sender_for(db, institute, mailer)
    db.commit()
    if notify_email:
        background.add_task(
            sender.send,
            institute_student_released_email(notify_email, institute.name, db),
        )
    return ok({"assignment": institute_service.assignment_out(row, db)})


@router.post("/students/{assignment_id}/suspend")
def suspend(assignment_id: uuid.UUID, background: BackgroundTasks, ctx=Depends(require_institute_member),
            db: Session = Depends(get_db), mailer: EmailSender = Depends(get_mailer)):
    _user, institute, _member = ctx
    row, notify_email = institute_service.suspend_assignment(db, institute, assignment_id)
    sender = _sender_for(db, institute, mailer)
    db.commit()
    if notify_email:
        background.add_task(
            sender.send,
            institute_student_suspended_email(notify_email, institute.name, db),
        )
    return ok({"assignment": institute_service.assignment_out(row, db)})


@router.post("/students/bulk-suspend")
def bulk_suspend_students(
    background: BackgroundTasks,
    body: dict = Body(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_mailer),
):
    _user, institute, _member = ctx
    sender = _sender_for(db, institute, mailer)
    done = 0
    for raw in (body.get("ids") or [])[:100]:
        try:
            aid = uuid.UUID(str(raw))
            _row, notify_email = institute_service.suspend_assignment(db, institute, aid)
            done += 1
            if notify_email:
                background.add_task(
                    sender.send,
                    institute_student_suspended_email(notify_email, institute.name, db),
                )
        except Exception:
            continue
    db.commit()
    return ok({"suspended": done})


@router.post("/students/bulk-release")
def bulk_release_students(
    background: BackgroundTasks,
    body: dict = Body(...),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
    mailer: EmailSender = Depends(get_mailer),
):
    _user, institute, _member = ctx
    sender = _sender_for(db, institute, mailer)
    done = 0
    for raw in (body.get("ids") or [])[:100]:
        try:
            aid = uuid.UUID(str(raw))
            _row, notify_email = institute_service.release_assignment(db, institute, aid)
            done += 1
            if notify_email:
                background.add_task(
                    sender.send,
                    institute_student_released_email(notify_email, institute.name, db),
                )
        except Exception:
            continue
    db.commit()
    return ok({"released": done})


@router.get("/invitations")
def invitations(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok({"items": institute_service.list_invites(db, institute)})


@router.get("/seats", summary="Legacy seat inventory (per-student billing UI; endpoint retained)")
def seats(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok({
        "items": institute_service.list_seats(db, institute),
        "counts": institute_service.seat_counts(db, institute.id),
        "billing_model": "per_student",
        "deprecated_ui": True,
        "message": "Campus UI uses Students + Billing (per-student). Seat rows remain for assignment bookkeeping.",
    })


@router.get("/plans")
def plans(db: Session = Depends(get_db)):
    from backend.app.core.campus_modules import CAMPUS_SAAS_CODES, is_campus_saas_plan
    from backend.app.core.plans import STUDENT_PACKAGE_CODES

    billing_service.seed_plans(db)
    rows = db.scalars(select(Plan).where(Plan.is_active.is_(True), Plan.kind == PlanKind.INSTITUTE)
                      .order_by(Plan.sort_order, Plan.price_cents)).all()
    items = []
    for p in rows:
        limits = {**PLAN_LIMITS.get(p.code, {}), **(p.limits or {})}
        items.append({
            "code": p.code, "name": p.name, "price_cents": p.price_cents, "currency": p.currency,
            "interval": p.interval, "limits": limits,
            "campus_saas": is_campus_saas_plan(p.code) or bool(limits.get("campus_saas")),
            "student_package": p.code in STUDENT_PACKAGE_CODES,
        })
    saas = [i for i in items if i["campus_saas"] or i["code"] in CAMPUS_SAAS_CODES]
    student_packages = [i for i in items if i["student_package"]]
    return ok({"plans": items, "saas_tiers": saas, "student_packages": student_packages})


@router.get("/subscription", summary="Campus SaaS subscription + entitlements")
def subscription(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.services import campus_entitlements_service as campus_entitlements

    _user, institute, _member = ctx
    entitlements = campus_entitlements.entitlements_payload(db, institute)
    sub = campus_entitlements._entitled_saas_subscription(db, institute.id)
    return ok({
        "subscription": billing_service.sub_out(sub),
        "entitlements": entitlements,
        "billing_model": "campus_saas",
        "seats": institute_service.seat_counts(db, institute.id),
    })


@router.post("/subscription/checkout", summary="Upgrade Campus SaaS tier (yearly platform Razorpay)")
def checkout(body: dict, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.core.campus_modules import is_campus_saas_plan

    user, institute, member = ctx
    institute_service.require_active(institute)
    institute_service.require_admin_member(member)
    plan_code = str(body.get("plan") or "")
    if not is_campus_saas_plan(plan_code) or plan_code == "campus_free":
        raise AppError("INVALID_PLAN", "Choose Campus Learning, Growth, or Commerce.", 422)
    provider = get_payment_provider(db)
    result = billing_service.checkout(db, user, provider, plan_code, institute_id=institute.id)
    db.commit()
    return ok(result)


@router.post("/subscription/downgrade", summary="Schedule Campus SaaS downgrade at period end")
def schedule_downgrade(body: dict, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.services import campus_entitlements_service as campus_entitlements

    _user, institute, member = ctx
    institute_service.require_active(institute)
    institute_service.require_admin_member(member)
    sub = campus_entitlements.schedule_downgrade(db, institute, str(body.get("plan") or "campus_free"))
    db.commit()
    return ok({"subscription": billing_service.sub_out(sub)})


@router.delete("/subscription/downgrade", summary="Cancel a scheduled Campus SaaS downgrade")
def clear_downgrade(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.services import campus_entitlements_service as campus_entitlements

    _user, institute, member = ctx
    institute_service.require_admin_member(member)
    sub = campus_entitlements.clear_scheduled_downgrade(db, institute)
    db.commit()
    return ok({"subscription": billing_service.sub_out(sub)})


@router.post("/subscription/confirm", summary="Confirm Campus SaaS Razorpay checkout")
def confirm_saas(body: dict, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    provider = get_payment_provider(db)
    result = billing_service.confirm_checkout(
        db, user, provider,
        payment_id=str(body.get("payment_id") or ""),
        subscription_id=str(body.get("subscription_id") or ""),
        signature=str(body.get("signature") or ""),
        institute_id=institute.id,
    )
    db.commit()
    return ok(result)


@router.get("/payments", summary="Institute payments for per-student campus advances")
def institute_payments(params: PageParams = Depends(page_params), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.list_payments(db, institute, params))


@router.get("/invoices", summary="Tax invoices for the institute's payments")
def institute_invoices(params: PageParams = Depends(page_params), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.list_invoices(db, institute, params))


@router.get("/invoices/{invoice_id}/pdf", summary="Download one tax invoice")
def institute_invoice_pdf(invoice_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.services import gst_service

    _user, institute, _member = ctx
    row = institute_service.get_invoice(db, institute, invoice_id)
    return Response(
        content=gst_service.invoice_pdf_bytes(row), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{row.invoice_number}.pdf"'},
    )


@router.get("/reports")
def reports(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.reports(db, institute))


@router.get("/enquiry-market")
def enquiry_market(q: str = "", ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    """Enquiry helper: market signal from past campus student job searches for a profile query."""
    _user, institute, _member = ctx
    return ok(institute_service.enquiry_market_search(db, institute, q))


@router.get("/contact-requests")
def contact_requests(
    status: str | None = Query(None),
    q: str | None = Query(None, max_length=200),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    """Messages submitted on this campus public contact page."""
    _user, institute, _member = ctx
    return ok(institute_service.list_contact_requests(db, institute, params, status=status, q=q))


@router.post("/contact-requests/bulk-archive")
def bulk_archive_contact_requests(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    from backend.app.services import campus_list_service as campus_list
    _user, institute, _member = ctx
    result = campus_list.bulk_archive_contact_requests(db, institute, body.get("ids") or [])
    db.commit()
    return ok(result)


@router.get("/contact-requests/summary")
def contact_requests_summary(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.contact_request_counts(db, institute))


@router.patch("/contact-requests/{request_id}")
def update_contact_request(
    request_id: uuid.UUID,
    body: ContactRequestStatusIn,
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    return ok(institute_service.update_contact_request_status(db, institute, request_id, body.status))


@router.get("/students/{assignment_id}/mail-status")
def student_mail_status(assignment_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    detail = institute_service.student_detail(db, institute, assignment_id)
    student_user_id = detail.get("student_user_id") or detail.get("assignment", {}).get("student_user_id")
    if not student_user_id:
        return ok({"configured": False, "address": None, "status": None, "mail_applied": 0})
    from backend.app.models import ApplicationEmailLog
    from backend.app.services import gmail_vault_service
    status = gmail_vault_service.status(db, uuid.UUID(str(student_user_id)))
    logs = db.scalars(select(ApplicationEmailLog).where(ApplicationEmailLog.candidate_user_id == uuid.UUID(str(student_user_id))).limit(5)).all()
    return ok({**status, "recent_mail": [{"id": str(l.id), "to_email": l.to_email, "status": l.status} for l in logs], "mail_applied": len(logs)})


@router.post("/students/{assignment_id}/handover")
def student_handover(assignment_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, _member = ctx
    detail = institute_service.student_detail(db, institute, assignment_id)
    student_user_id = detail.get("student_user_id") or detail.get("assignment", {}).get("student_user_id")
    if not student_user_id:
        raise AppError("NOT_FOUND", "Student has no account.", 404)
    from backend.app.services import gmail_vault_service
    result = gmail_vault_service.handover(db, uuid.UUID(str(student_user_id)), actor_user_id=user.id)
    db.commit()
    return ok(result)


@router.get("/profile")
def get_profile(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.institute_out(db, institute))


@router.put("/profile")
def put_profile(body: InstituteProfileIn, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, member = ctx
    institute_service.require_admin_member(member)
    institute_service.save_profile(db, institute, body.model_dump(exclude_none=True))
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.get("/logo/{institute_id}", include_in_schema=False)
def get_logo(institute_id: uuid.UUID):
    """Public on purpose: the campus brand is shown to students and on sign-in. The URL carries a content version."""
    path = institute_logo_service.logo_path(institute_id)
    if path is None:
        raise AppError("NOT_FOUND", "No logo", 404)
    return FileResponse(
        path,
        media_type=institute_logo_service.media_type_of(path),
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/logo")
async def upload_logo(file: UploadFile = File(...), ctx=Depends(require_institute_member),
                      db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    url = await institute_logo_service.save_logo(institute, file)
    institute_service.save_settings(db, institute, {"logo_url": url}, actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.delete("/logo")
def delete_logo(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    institute_logo_service.delete_logo(institute)
    institute_service.save_settings(db, institute, {"logo_url": ""}, actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.get("/banner/{institute_id}", include_in_schema=False)
def get_banner(institute_id: uuid.UUID):
    """Public on purpose: it is the campus home page banner."""
    path = institute_logo_service.image_path(institute_id, "banner")
    if path is None:
        raise AppError("NOT_FOUND", "No banner", 404)
    return FileResponse(
        path,
        media_type=institute_logo_service.media_type_of(path),
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/banner")
async def upload_banner(file: UploadFile = File(...), ctx=Depends(require_institute_member),
                        db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    url = await institute_logo_service.save_image(institute, file, "banner")
    institute_service.save_settings(db, institute, {"site_banner_url": url}, actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.delete("/banner")
def delete_banner(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    institute_logo_service.delete_image(institute, "banner")
    institute_service.save_settings(db, institute, {"site_banner_url": ""}, actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.get("/favicon/{institute_id}", include_in_schema=False)
def get_favicon(institute_id: uuid.UUID):
    """Public on purpose: browser tab icon for the campus site."""
    path = institute_logo_service.image_path(institute_id, "favicon")
    if path is None:
        raise AppError("NOT_FOUND", "No favicon", 404)
    return FileResponse(
        path,
        media_type=institute_logo_service.media_type_of(path),
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/favicon")
async def upload_favicon(file: UploadFile = File(...), ctx=Depends(require_institute_member),
                         db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    url = await institute_logo_service.save_image(institute, file, "favicon")
    institute_service.save_settings(db, institute, {"favicon_url": url}, actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.delete("/favicon")
def delete_favicon(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    institute_logo_service.delete_image(institute, "favicon")
    institute_service.save_settings(db, institute, {"favicon_url": ""}, actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.post("/email/test")
def email_test(body: TestEmailIn, ctx=Depends(require_institute_member), db: Session = Depends(get_db),
               limiter: RateLimiter = Depends(get_rate_limiter)):
    """Send one message through this campus mailbox so the admin can see whether it was accepted."""
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    limiter.hit("10/hour", "institute-test-email", str(user.id))
    to = str(body.to or user.email)
    sender = get_email_sender(db, institute)
    campus = institute_smtp(institute)
    using_campus = campus is not None and campus.configured
    mode = "smtp" if using_campus or smtp_configured(db) else "console"
    email = Email(
        to=to,
        subject=f"{institute.name} test email",
        body=f"This is a test from {institute.name}.\n\nIf you can read it, candidate emails from this campus can be delivered.",
    )
    try:
        deliver = getattr(sender, "deliver", None)
        if deliver is not None:
            deliver(email)
        else:
            sender.send(email)
    except Exception as exc:
        message = str(exc).strip() or "No details from the mail server."
        return ok({
            "delivered": False, "mode": mode, "source": "campus" if using_campus else "platform",
            "error": f"{type(exc).__name__}: {message}"[:300],
        })
    return ok({"delivered": True, "mode": mode, "source": "campus" if using_campus else "platform", "error": ""})


@router.put("/settings")
def put_settings(body: InstituteSettingsIn, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    institute_service.save_settings(db, institute, body.model_dump(exclude_none=True), actor=user)
    db.commit()
    return ok(institute_service.institute_out(db, institute))


@router.post("/demo-data", summary="Load one-time dummy campus package personalized with the institute name")
def load_demo_data(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    institute_service.require_active(institute)
    from backend.app.services import campus_demo_seed_service

    seed = campus_demo_seed_service.load_demo_data(db, institute)
    db.commit()
    db.refresh(institute)
    out = institute_service.institute_out(db, institute)
    out["demo_seed"] = seed
    return ok(out)


@router.get("/domains", summary="Campus domains registered for this institute")
def institute_domains(ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    from backend.app.services.domain_golive_service import edge_public_info, list_institute_domains

    return ok({"items": list_institute_domains(db, institute), "edge": edge_public_info()})


@router.post("/domains/{domain_id}/challenge", summary="Create ownership TXT challenge")
def institute_domain_challenge(
    domain_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    from backend.app.services.domain_golive_service import ensure_challenge

    result = ensure_challenge(db, user, institute, domain_id)
    db.commit()
    return ok(result)


@router.post("/domains/{domain_id}/go-live", summary="Verify DNS/TLS and activate this campus domain")
def institute_domain_go_live(
    domain_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    user, institute, member = ctx
    institute_service.require_admin_member(member)
    from backend.app.services.domain_golive_service import go_live

    try:
        result = go_live(db, user, institute, domain_id)
    except Exception:
        db.commit()
        raise
    db.commit()
    return ok(result)


@router.get("/applications")
def institute_applications(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    return ok(institute_service.list_institute_applications(db, institute, params, q=q, status=status))


@router.delete("/applications/{application_id}")
def delete_institute_application(
    application_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    result = institute_service.delete_institute_application(db, institute, application_id)
    db.commit()
    return ok(result)


@router.post("/applications/bulk-delete")
def bulk_delete_institute_applications(
    body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    result = institute_service.bulk_delete_institute_applications(db, institute, body.get("ids") or [])
    db.commit()
    return ok(result)


@router.get("/interviews")
def institute_interviews(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    return ok(institute_service.list_institute_interviews(db, institute, params, q=q, status=status))


@router.delete("/interviews/{interview_id}")
def delete_institute_interview(interview_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    result = institute_service.delete_institute_interview(db, institute, interview_id)
    db.commit()
    return ok(result)


@router.post("/interviews/bulk-delete")
def bulk_delete_institute_interviews(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    result = institute_service.bulk_delete_institute_interviews(db, institute, body.get("ids") or [])
    db.commit()
    return ok(result)


@router.get("/offers")
def institute_offers(
    q: str | None = Query(None, max_length=200),
    status: str | None = Query(None, max_length=40),
    params: PageParams = Depends(page_params),
    ctx=Depends(require_institute_member),
    db: Session = Depends(get_db),
):
    _user, institute, _member = ctx
    return ok(institute_service.list_institute_offers(db, institute, params, q=q, status=status))


@router.get("/offers/{offer_id}")
def institute_offer_detail(offer_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    return ok(institute_service.get_institute_offer(db, institute, offer_id))


@router.delete("/offers/{offer_id}")
def delete_institute_offer(offer_id: uuid.UUID, ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    result = institute_service.delete_institute_offer(db, institute, offer_id)
    db.commit()
    return ok(result)


@router.post("/offers/bulk-delete")
def bulk_delete_institute_offers(body: dict = Body(...), ctx=Depends(require_institute_member), db: Session = Depends(get_db)):
    _user, institute, _member = ctx
    result = institute_service.bulk_delete_institute_offers(db, institute, body.get("ids") or [])
    db.commit()
    return ok(result)


invites = APIRouter(prefix="/invites", tags=["invites"])


@invites.get("/{token}")
def preview_invite(token: str, db: Session = Depends(get_db)):
    return ok(institute_service.invite_preview(db, token))


@invites.post("/{token}/accept")
def accept_invite(token: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = institute_service.accept_invite(db, user, token)
    db.commit()
    return ok({"assignment": institute_service.assignment_out(row, db)})
