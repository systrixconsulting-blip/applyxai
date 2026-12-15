"""Training-institute workspace: seats, student invites, and entitlements."""

from __future__ import annotations

import re
import secrets
import uuid
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import case, cast, func, or_, select, String
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response, paginate
from backend.app.core.plans import PLAN_LIMITS
from backend.app.core.security import generate_token, hash_password, hash_token
from backend.app.models import (
    Application,
    ApplicationStatus,
    AssignmentStatus,
    CandidateInterview,
    CandidateOffer,
    CompanyDirectoryProfile,
    DomainType,
    Institute,
    InstituteContactRequest,
    InstituteDomain,
    InstituteAssignment,
    InstituteInvite,
    InstituteMember,
    InstituteMemberRole,
    InstituteSeat,
    InstituteStatus,
    InstituteStudentOrder,
    Job,
    JobMatch,
    JobSource,
    OPEN_ASSIGNMENT_STATUSES,
    Partner,
    PartnerCommission,
    Payment,
    Plan,
    PlanKind,
    SeatStatus,
    Subscription,
    SubscriptionStatus,
    User,
    UserProfile,
)
from backend.app.services import billing_service, gst_service, institute_logo_service

INSTITUTE_TYPES = (
    "TRAINING_CENTRE", "COLLEGE", "SCHOOL", "IT_TRAINING", "COACHING",
    "UNIVERSITY", "CORPORATE_LEARNING", "OTHER",
)

PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
SUPPORT_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Keep these ids aligned with frontend/src/lib/instituteThemes.ts.
FRONTEND_THEMES = ("ocean", "forest", "violet", "sunset", "rose", "ink")
# Public home-page arrangements. Keep these ids aligned with frontend/src/lib/siteLayouts.ts.
SITE_LAYOUTS = ("classic", "split", "editorial", "spotlight", "studio")
DEFAULT_SETTINGS = {
    "timezone": "Asia/Kolkata",
    "notify_invites": True,
    "notify_acceptances": True,
    "notify_low_seats": True,
    "low_seat_threshold": 3,
    "invite_expiry_days": 7,
    "invite_note": "",
    "custom_domain": "",
    "custom_subdomain": "",
    "frontend_theme": "ocean",
    "frontend_accent": "",
    "site_layout": "classic",
    "white_label_enabled": False,
    "brand_name": "",
    "logo_url": "",
    "favicon_url": "",
    "hide_platform_name": False,
    "support_email": "",
    # Campus home page, shown at the campus address.
    "site_seo_title": "",
    "site_headline": "",
    "site_tagline": "",
    "site_banner_url": "",
    "site_cta_label": "",
    "site_cta_url": "",
    "site_highlights_title": "",
    "site_highlight_1_title": "",
    "site_highlight_1_body": "",
    "site_highlight_2_title": "",
    "site_highlight_2_body": "",
    "site_highlight_3_title": "",
    "site_highlight_3_body": "",
    "site_advantages_title": "",
    "site_advantages_body": "",
    "site_advantage_1_title": "",
    "site_advantage_1_body": "",
    "site_advantage_1_image": "",
    "site_advantage_2_title": "",
    "site_advantage_2_body": "",
    "site_advantage_2_image": "",
    "site_advantage_3_title": "",
    "site_advantage_3_body": "",
    "site_advantage_3_image": "",
    "site_placements_title": "",
    "site_placements_intro": "",
    "site_placements": [],
    "site_placement_1_role": "",
    "site_placement_1_company": "",
    "site_placement_1_student": "",
    "site_placement_1_year": "",
    "site_placement_2_role": "",
    "site_placement_2_company": "",
    "site_placement_2_student": "",
    "site_placement_2_year": "",
    "site_placement_3_role": "",
    "site_placement_3_company": "",
    "site_placement_3_student": "",
    "site_placement_3_year": "",
    "site_reviews_title": "",
    "site_reviews_intro": "",
    "site_reviews": [],
    "site_review_1_quote": "",
    "site_review_1_name": "",
    "site_review_1_detail": "",
    "site_review_2_quote": "",
    "site_review_2_name": "",
    "site_review_2_detail": "",
    "site_review_3_quote": "",
    "site_review_3_name": "",
    "site_review_3_detail": "",
    "site_steps_title": "",
    "site_step_1": "",
    "site_step_2": "",
    "site_step_3": "",
    "site_contact_title": "",
    "site_contact_note": "",
    "site_contact_email": "",
    "site_contact_phone": "",
    "site_contact_address": "",
    "site_contact_hours": "",
    "site_contact_cta_label": "",
    "site_contact_map_url": "",
    "site_copyright": "",
    "site_courses_title": "",
    "site_courses_intro": "",
    "site_gallery_title": "",
    "site_gallery_intro": "",
    "site_gallery_item_ids": [],
    "site_sections_enabled": {},
    "site_section_layouts": {},
    "site_section_home_counts": {},
    "site_features_title": "",
    "site_features_eyebrow": "",
    "site_features_body": "",
    "site_features": [],
    "site_how_title": "",
    "site_how_eyebrow": "",
    "site_how_body": "",
    "site_how_steps": [],
    "site_about_title": "",
    "site_about_eyebrow": "",
    "site_about_body": "",
    "site_about_mission": "",
    "site_about_vision": "",
    "site_about_image": "",
    "site_about_highlights_title": "",
    "site_about_highlights": [],
    "site_about_stats": [],
    "site_about_story_title": "",
    "site_about_story_body": "",
    "site_about_story_image": "",
    "site_about_cta_label": "",
    "site_about_cta_url": "",
    "site_about_cta_body": "",
    "site_topbar_enabled": True,
    "site_topbar_note": "",
    "site_topbar_show_phone": True,
    "site_topbar_show_email": True,
    "site_topbar_show_hours": True,
    "site_topbar_show_social": True,
    "site_social_links": {},
    "site_menu": {},
    "site_interview_title": "",
    "site_interview_eyebrow": "",
    "site_interview_body": "",
    "site_interview_image": "",
    "site_interview_visual_label": "",
    "site_interview_mock_title": "",
    "site_interview_mock_body": "",
    "site_interview_mock_points": [],
    "site_interview_live_title": "",
    "site_interview_live_body": "",
    "site_interview_live_points": [],
    "site_interview_highlights": [],
    # Campus mailbox for candidate emails. The password is stored separately and never returned.
    "smtp_enabled": False,
    "smtp_host": "",
    "smtp_port": 587,
    "smtp_username": "",
    "smtp_from_address": "",
}

# Never copy these onto an API response.
_SECRET_SETTING_KEYS = ("smtp_password_encrypted", "smtp_password")

SITE_HEADLINE_MAX = 120
SITE_TAGLINE_MAX = 300
SITE_CTA_LABEL_MAX = 40
SITE_SEO_TITLE_MAX = 200
# In-app places the campus button may point at, besides an https address.
SITE_CTA_PATHS = (
    "/login",
    "/register",
    "/contact",
    "/courses",
    "/about",
    "/gallery",
    "/blog",
    "/features",
    "/how",
    "/advantages",
    "/interviews",
    "/placements",
    "/testimonials",
    "/trainers",
    "/certifications",
    "/verify",
)
SITE_PAGE_TEXT_LIMITS = {
    "site_highlights_title": 80,
    "site_highlight_1_title": 60,
    "site_highlight_1_body": 180,
    "site_highlight_2_title": 60,
    "site_highlight_2_body": 180,
    "site_highlight_3_title": 60,
    "site_highlight_3_body": 180,
    "site_advantages_title": 80,
    "site_advantages_body": 400,
    "site_advantage_1_title": 60,
    "site_advantage_1_body": 180,
    "site_advantage_2_title": 60,
    "site_advantage_2_body": 180,
    "site_advantage_3_title": 60,
    "site_advantage_3_body": 180,
    "site_placements_title": 80,
    "site_placements_intro": 400,
    "site_placement_1_role": 60,
    "site_placement_1_company": 80,
    "site_placement_1_student": 60,
    "site_placement_1_year": 20,
    "site_placement_2_role": 60,
    "site_placement_2_company": 80,
    "site_placement_2_student": 60,
    "site_placement_2_year": 20,
    "site_placement_3_role": 60,
    "site_placement_3_company": 80,
    "site_placement_3_student": 60,
    "site_placement_3_year": 20,
    "site_reviews_title": 80,
    "site_reviews_intro": 400,
    "site_review_1_quote": 180,
    "site_review_1_name": 60,
    "site_review_1_detail": 80,
    "site_review_2_quote": 180,
    "site_review_2_name": 60,
    "site_review_2_detail": 80,
    "site_review_3_quote": 180,
    "site_review_3_name": 60,
    "site_review_3_detail": 80,
    "site_steps_title": 80,
    "site_step_1": 180,
    "site_step_2": 180,
    "site_step_3": 180,
    "site_contact_title": 80,
    "site_contact_note": 400,
    "site_contact_phone": 40,
    "site_contact_address": 240,
    "site_contact_hours": 120,
    "site_contact_cta_label": 40,
    "site_copyright": 160,
    "site_courses_title": 80,
    "site_courses_intro": 400,
    "site_gallery_title": 80,
    "site_gallery_intro": 400,
    "site_features_title": 80,
    "site_features_eyebrow": 40,
    "site_features_body": 400,
    "site_how_title": 80,
    "site_how_eyebrow": 40,
    "site_how_body": 400,
    "site_interview_title": 80,
    "site_interview_eyebrow": 40,
    "site_interview_body": 400,
    "site_interview_visual_label": 60,
    "site_interview_mock_title": 80,
    "site_interview_mock_body": 240,
    "site_interview_live_title": 80,
    "site_interview_live_body": 240,
    "site_about_title": 80,
    "site_about_eyebrow": 40,
    "site_about_body": 6000,
    "site_about_mission": 900,
    "site_about_vision": 900,
    "site_about_highlights_title": 80,
    "site_about_story_title": 80,
    "site_about_story_body": 4000,
    "site_about_cta_label": 40,
    "site_about_cta_body": 240,
    "site_topbar_note": 160,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _validate_tax(gstin: str, pan: str) -> tuple[str, str]:
    try:
        gstin = gst_service.validate_gstin(gstin)
    except AppError as exc:
        if exc.code == "GSTIN_INVALID":
            raise AppError("INSTITUTE_GSTIN_INVALID", exc.message, exc.status) from exc
        raise
    pan = pan.upper().strip()
    if pan and PAN_RE.match(pan) is None:
        raise AppError("INSTITUTE_PAN_INVALID", "Enter a valid PAN.", 422)
    return gstin, pan


def membership_for(db: Session, user: User) -> tuple[Institute, InstituteMember]:
    """Newest active membership. Institute authorization does not call this when enforcement is on."""
    row = db.execute(
        select(InstituteMember, Institute)
        .join(Institute, Institute.id == InstituteMember.institute_id)
        .where(
            InstituteMember.user_id == user.id,
            InstituteMember.status == "active",
            Institute.status != InstituteStatus.CLOSED,
        )
        .order_by(Institute.created_at.desc())
        .limit(1)
    ).first()
    if row is None:
        raise AppError("FORBIDDEN", "This account is not linked to an institute.", 403)
    member, institute = row
    return institute, member


def require_active(institute: Institute) -> None:
    if institute.status != InstituteStatus.ACTIVE:
        raise AppError("INSTITUTE_NOT_ACTIVE", "This institute must be approved before you can do that.", 403)


def require_admin_member(member: InstituteMember) -> None:
    if member.role != InstituteMemberRole.ADMIN:
        raise AppError("FORBIDDEN", "Only an institute admin can do that.", 403)


def register(
    db: Session,
    user: User,
    *,
    name: str,
    contact_name: str,
    phone: str = "",
    institute_type: str = "OTHER",
    gstin: str = "",
    pan_number: str = "",
    partner_id: uuid.UUID | None = None,
    source: str = "direct",
    status: InstituteStatus = InstituteStatus.PENDING,
    preferred_subdomain: str = "",
) -> Institute:
    name = name.strip()
    if not name or len(name) > 190:
        raise AppError("INSTITUTE_NAME_INVALID", "Enter the institute name.", 422)
    contact_name = contact_name.strip() or f"{user.first_name} {user.last_name}".strip() or user.email
    itype = institute_type.upper().strip() or "OTHER"
    if itype not in INSTITUTE_TYPES:
        itype = "OTHER"
    gstin, pan_number = _validate_tax(gstin, pan_number)
    institute = Institute(
        name=name,
        email=user.email,
        contact_name=contact_name,
        phone=phone.strip()[:32],
        institute_type=itype,
        gstin=gstin,
        pan_number=pan_number,
        status=status,
        partner_id=partner_id,
        source=source,
        claimed_by_user_id=user.id,
        settings=dict(DEFAULT_SETTINGS),
    )
    db.add(institute)
    db.flush()
    from backend.app.services import campus_entitlements_service as entitlements
    staff_count = db.scalar(
        select(func.count()).select_from(InstituteMember).where(
            InstituteMember.institute_id == institute.id,
            InstituteMember.status == "active",
        )
    ) or 0
    entitlements.assert_cap(db, institute, "staff_seats_max", int(staff_count))
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN))
    db.flush()
    if partner_id is not None:
        from backend.app.services import partner_service
        partner_service.attribute_institute(db, partner_id, institute.id, source="referral")
    # <institute-name>.<PLATFORM_ZONE>. A no-op unless AUTO_INSTITUTE_SUBDOMAIN is on, and it
    # never blocks registration.
    from backend.app.services import institute_subdomain_service
    institute_subdomain_service.provision(
        db, institute, actor_id=user.id, preferred_subdomain=preferred_subdomain,
    )
    return institute


def create_by_admin(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    contact_name: str = "",
    phone: str = "",
    approve: bool = True,
) -> Institute:
    """Create an institute and its admin login. The contact can sign in immediately."""
    from backend.app.services.auth_service import normalize_email
    email = normalize_email(email)
    if password.lower() == email:
        raise AppError("WEAK_PASSWORD", "Password must not be the email address.", 422)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise AppError("EMAIL_TAKEN", "That email already has an account.", 409)
    contact_name = contact_name.strip()
    first, _, last = contact_name.partition(" ")
    user = User(
        email=email,
        password_hash=hash_password(password),
        first_name=(first or name)[:100],
        last_name=last.strip()[:100],
        is_verified=True,
    )
    db.add(user)
    db.flush()
    return register(
        db, user,
        name=name,
        contact_name=contact_name or name,
        phone=phone,
        source="admin",
        status=InstituteStatus.ACTIVE if approve else InstituteStatus.PENDING,
    )


def public_settings(institute: Institute) -> dict:
    """Settings safe to return. The mailbox password stays encrypted in the row."""
    from backend.app.core.campus_site_sections import (
        normalize_gallery_item_ids,
        normalize_section_home_counts,
        normalize_section_layouts,
        normalize_sections_enabled,
        normalize_interview_points,
        normalize_site_features,
        normalize_site_how_steps,
        normalize_site_interview_highlights,
        normalize_site_placements,
        normalize_site_reviews,
    )

    stored = {**DEFAULT_SETTINGS, **(institute.settings or {})}
    encrypted = str(stored.get("smtp_password_encrypted") or "")
    for key in _SECRET_SETTING_KEYS:
        stored.pop(key, None)
    stored["smtp_password_configured"] = bool(encrypted)
    stored["site_sections_enabled"] = normalize_sections_enabled(stored.get("site_sections_enabled"))
    stored["site_section_layouts"] = normalize_section_layouts(stored.get("site_section_layouts"))
    stored["site_section_home_counts"] = normalize_section_home_counts(stored.get("site_section_home_counts"))
    stored["site_gallery_item_ids"] = normalize_gallery_item_ids(stored.get("site_gallery_item_ids"))
    stored["site_placements"] = normalize_site_placements(stored.get("site_placements"), legacy_stored=stored)
    stored["site_reviews"] = normalize_site_reviews(stored.get("site_reviews"), legacy_stored=stored)
    stored["site_features"] = normalize_site_features(stored.get("site_features"), legacy_stored=stored)
    stored["site_how_steps"] = normalize_site_how_steps(stored.get("site_how_steps"), legacy_stored=stored)
    stored["site_interview_mock_points"] = normalize_interview_points(stored.get("site_interview_mock_points"))
    stored["site_interview_live_points"] = normalize_interview_points(stored.get("site_interview_live_points"))
    stored["site_interview_highlights"] = normalize_site_interview_highlights(
        stored.get("site_interview_highlights"), legacy_stored=stored,
    )
    apps = stored.get("social_apps")
    if isinstance(apps, dict):
        safe_apps = {}
        for network, cfg in apps.items():
            if not isinstance(cfg, dict):
                continue
            safe_apps[str(network)] = {
                "client_id": str(cfg.get("client_id") or ""),
                "redirect_uri": str(cfg.get("redirect_uri") or ""),
                "client_secret_configured": bool(cfg.get("client_secret_encrypted") or cfg.get("client_secret_configured")),
            }
        stored["social_apps"] = safe_apps
    stored.pop("social_oauth_pending", None)
    return stored


def institute_out(db: Session, institute: Institute) -> dict:
    counts = seat_counts(db, institute.id)
    return {
        "id": str(institute.id),
        "name": institute.name,
        "email": institute.email,
        "contact_name": institute.contact_name,
        "phone": institute.phone,
        "institute_type": institute.institute_type,
        "gstin": institute.gstin,
        "pan_number": institute.pan_number,
        "status": institute.status.value,
        "partner_id": str(institute.partner_id) if institute.partner_id else None,
        "source": institute.source,
        "settings": public_settings(institute),
        "links": campus_links(db, institute),
        "domains": campus_domains(db, institute),
        "seats": counts,
        "created_at": _iso(institute.created_at),
    }


def seat_counts(db: Session, institute_id: uuid.UUID) -> dict:
    rows = db.execute(
        select(InstituteSeat.status, func.count()).where(InstituteSeat.institute_id == institute_id)
        .group_by(InstituteSeat.status)
    ).all()
    by = {status.value: 0 for status in SeatStatus}
    for status, n in rows:
        by[status.value if hasattr(status, "value") else status] = n
    available = by[SeatStatus.PURCHASED.value]
    assigned = by[SeatStatus.ASSIGNED.value]
    return {"total": sum(by.values()), "available": available, "assigned": assigned, "by_status": by}


def _login_out(user: User | None) -> dict | None:
    if user is None:
        return None
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "last_login_at": _iso(user.last_login_at),
        "created_at": _iso(user.created_at),
    }


def _partner_brief(partner: Partner) -> dict:
    return {
        "id": str(partner.id),
        "organization": partner.organization,
        "referral_code": partner.referral_code,
        "status": partner.status.value,
        "kyc_status": partner.kyc_status.value,
    }


def _members_out(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(
        select(InstituteMember).where(InstituteMember.institute_id == institute.id)
        .order_by(InstituteMember.created_at.asc())
    ).all()
    out = []
    for member in rows:
        user = db.get(User, member.user_id)
        out.append({
            "id": str(member.id),
            "user_id": str(member.user_id),
            "email": user.email if user else "",
            "name": " ".join(part for part in ((user.first_name if user else ""), (user.last_name if user else "")) if part).strip(),
            "role": member.role.value,
            "status": member.status,
        })
    return out


def admin_detail(db: Session, institute: Institute) -> dict:
    """Full campus record for the admin institute dashboard."""
    dash = dashboard(db, institute)
    login = admin_user(db, institute)
    partner = db.get(Partner, institute.partner_id) if institute.partner_id else None
    assignments = db.scalars(
        select(InstituteAssignment).where(InstituteAssignment.institute_id == institute.id)
        .order_by(InstituteAssignment.created_at.desc()).limit(50)
    ).all()
    subs = db.scalars(
        select(Subscription).where(Subscription.institute_id == institute.id)
        .order_by(Subscription.created_at.desc()).limit(20)
    ).all()
    payments = db.scalars(
        select(Payment).join(Subscription, Payment.subscription_id == Subscription.id)
        .where(Subscription.institute_id == institute.id)
        .order_by(Payment.created_at.desc()).limit(20)
    ).all()
    commissions = db.scalars(
        select(PartnerCommission).where(PartnerCommission.institute_id == institute.id)
        .order_by(PartnerCommission.created_at.desc()).limit(20)
    ).all()
    from backend.app.services import campus_entitlements_service as campus_entitlements
    return {
        "institute": dash["institute"],
        "dashboard": dash,
        "login": _login_out(login),
        "partner": _partner_brief(partner) if partner else None,
        "subscription": dash["subscription"],
        "subscriptions": [billing_service.sub_out(s) for s in subs],
        "payments": [billing_service.payment_out(p) for p in payments],
        "students": [assignment_out(a, db) for a in assignments],
        "invitations": list_invites(db, institute),
        "seats": {"counts": dash["seats"], "items": list_seats(db, institute)},
        "reports": reports(db, institute),
        "members": _members_out(db, institute),
        "campus_entitlements": campus_entitlements.entitlements_payload(db, institute),
        "commissions": [{
            "id": str(row.id),
            "institute_id": str(row.institute_id) if row.institute_id else None,
            "amount_cents": row.amount_cents,
            "currency": row.currency,
            "rate_bps": row.rate_bps,
            "status": row.status.value,
            "note": row.note,
            "created_at": _iso(row.created_at),
        } for row in commissions],
    }


def placement_stats(db: Session, institute_id: uuid.UUID, *, candidates: int | None = None) -> dict:
    """Placement funnel for the institute dashboard.

    Companies / jobs are platform-wide sourced inventory. Candidates through
    job offers stay scoped to this campus's active students.
    """
    user_ids = active_student_user_ids(db, institute_id)
    if candidates is None:
        candidates = db.scalar(select(func.count()).select_from(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute_id,
            InstituteAssignment.status == AssignmentStatus.ACTIVE,
        )) or 0

    # Sourced employers: directory profiles when present, else distinct names on jobs.
    directory_companies = db.scalar(select(func.count()).select_from(CompanyDirectoryProfile)) or 0
    job_companies = db.scalar(
        select(func.count(func.distinct(Job.company))).where(Job.company != "")
    ) or 0
    companies = directory_companies or job_companies
    # Total jobs ingested from every job source / platform.
    jobs = db.scalar(select(func.count()).select_from(Job)) or 0
    # How many configured sources feed that catalogue (shown in API for UI hints).
    job_sources = db.scalar(select(func.count()).select_from(JobSource)) or 0

    applications = 0
    interviews = 0
    job_offers = 0
    if user_ids:
        applications = db.scalar(
            select(func.count()).select_from(Application).where(
                Application.user_id.in_(user_ids),
                Application.status.in_((
                    ApplicationStatus.APPLIED,
                    ApplicationStatus.QUEUED,
                    ApplicationStatus.RUNNING,
                )),
            )
        ) or 0
        interviews = db.scalar(
            select(func.count()).select_from(CandidateInterview).where(CandidateInterview.user_id.in_(user_ids))
        ) or 0
        job_offers = db.scalar(
            select(func.count()).select_from(CandidateOffer).where(CandidateOffer.user_id.in_(user_ids))
        ) or 0
    return {
        "companies": companies,
        "jobs": jobs,
        "job_sources": job_sources,
        "candidates": candidates,
        "applications": applications,
        "interviews": interviews,
        "job_offers": job_offers,
    }


def _count_for_institute(db: Session, model, institute_id: uuid.UUID, *extra) -> int:
    stmt = select(func.count()).select_from(model).where(model.institute_id == institute_id, *extra)
    return int(db.scalar(stmt) or 0)


def campus_package_pulse(db: Session, institute: Institute) -> dict:
    """Live Campus OS package snapshot: tier, unlocked modules, caps, and present counts."""
    from backend.app.models import (
        InstituteAssessment,
        InstituteBlogPost,
        InstituteCertificate,
        InstituteContactRequest,
        InstituteCourse,
        InstituteDocument,
        InstituteEvent,
        InstituteLiveClass,
        InstituteLocation,
        InstituteParentLink,
        InstituteSocialAccount,
        InstituteSocialPost,
        InstituteStudentFee,
        InstituteTrainer,
    )
    from backend.app.services import campus_entitlements_service as campus_entitlements

    ent = campus_entitlements.entitlements_payload(db, institute)
    modules = ent.get("institute_modules") or {}
    caps = ent.get("institute_caps") or {}
    iid = institute.id

    stats: dict[str, int] = {
        "students_active": _count_for_institute(
            db, InstituteAssignment, iid, InstituteAssignment.status == AssignmentStatus.ACTIVE,
        ),
        "contact_requests": _count_for_institute(db, InstituteContactRequest, iid),
        "contact_new": _count_for_institute(
            db, InstituteContactRequest, iid, InstituteContactRequest.status == "new",
        ),
    }
    if modules.get("courses"):
        stats["courses"] = _count_for_institute(db, InstituteCourse, iid)
        stats["courses_published"] = _count_for_institute(
            db, InstituteCourse, iid, InstituteCourse.is_published.is_(True),
        )
    if modules.get("trainers"):
        stats["trainers"] = _count_for_institute(db, InstituteTrainer, iid)
    if modules.get("live_classes"):
        stats["live_classes"] = _count_for_institute(db, InstituteLiveClass, iid)
    if modules.get("assessments"):
        stats["assessments"] = _count_for_institute(db, InstituteAssessment, iid)
    if modules.get("certificates"):
        stats["certificates"] = _count_for_institute(db, InstituteCertificate, iid)
    if modules.get("blog"):
        stats["blog_posts"] = _count_for_institute(db, InstituteBlogPost, iid)
    if modules.get("social"):
        stats["social_accounts"] = _count_for_institute(db, InstituteSocialAccount, iid)
        stats["social_posts"] = _count_for_institute(db, InstituteSocialPost, iid)
        stats["social_drafts"] = _count_for_institute(
            db, InstituteSocialPost, iid, InstituteSocialPost.status.in_(("draft", "pending_approval")),
        )
    if modules.get("enquiry_crm"):
        stats["enquiries"] = stats["contact_requests"]
    if modules.get("events"):
        stats["events"] = _count_for_institute(db, InstituteEvent, iid)
    if modules.get("locations"):
        stats["locations"] = _count_for_institute(db, InstituteLocation, iid)
    if modules.get("fee_plans") or modules.get("payments_byok"):
        stats["fees_due"] = _count_for_institute(
            db, InstituteStudentFee, iid, InstituteStudentFee.status.in_(("due", "overdue")),
        )
        stats["fees_paid"] = _count_for_institute(
            db, InstituteStudentFee, iid, InstituteStudentFee.status == "paid",
        )
    if modules.get("parent_portal"):
        stats["parent_links"] = _count_for_institute(db, InstituteParentLink, iid)
    if modules.get("document_vault"):
        stats["documents"] = _count_for_institute(db, InstituteDocument, iid)

    usage: list[dict] = []
    cap_map = [
        ("courses", "courses_max", "Courses"),
        ("assessments", "tests_max", "Assessments"),
        ("certificates", "certs_per_year_max", "Certificates / year"),
        ("blog_posts", "blog_posts_max", "Blog posts"),
        ("social_accounts", "social_accounts_max", "Social accounts"),
        ("social_posts", "social_posts_per_month_max", "Social posts / month"),
        ("locations", "locations_max", "Locations"),
    ]
    for stat_key, cap_key, label in cap_map:
        if stat_key not in stats:
            continue
        limit = int(caps.get(cap_key) or 0)
        if limit <= 0:
            continue
        used = int(stats[stat_key])
        usage.append({
            "key": cap_key,
            "label": label,
            "used": used,
            "max": limit,
            "pct": min(100, round(100 * used / limit)) if limit else 0,
        })

    unlocked = [key for key, on in modules.items() if on]
    return {
        "tier": ent.get("institute_tier") or "free",
        "tier_rank": ent.get("institute_tier_rank") or 0,
        "plan_code": ent.get("institute_plan_code") or "campus_free",
        "modules": modules,
        "caps": caps,
        "stats": stats,
        "usage": usage,
        "unlocked_count": len(unlocked),
        "period_end": ent.get("saas_period_end"),
        "premium": int(ent.get("institute_tier_rank") or 0) >= 1,
    }


def dashboard(db: Session, institute: Institute) -> dict:
    counts = seat_counts(db, institute.id)
    students = db.scalar(select(func.count()).select_from(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.status == AssignmentStatus.ACTIVE,
    )) or 0
    pending = db.scalar(select(func.count()).select_from(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.status.in_((AssignmentStatus.INVITED, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE)),
    )) or 0
    sub = current_subscription(db, institute.id)
    recent = db.scalars(
        select(InstituteAssignment).where(InstituteAssignment.institute_id == institute.id)
        .order_by(InstituteAssignment.created_at.desc()).limit(8)
    ).all()
    package = campus_package_pulse(db, institute)
    return {
        "institute": institute_out(db, institute),
        "subscription": billing_service.sub_out(sub),
        "billing": per_student_billing(db, institute, active_students=students),
        "students": students,
        "pending_invites": pending,
        "seats": counts,
        "activity": student_activity(db, institute.id),
        "placement_stats": placement_stats(db, institute.id, candidates=students),
        "recent_assignments": [assignment_out(a, db) for a in recent],
        "package": package,
    }


def active_student_user_ids(db: Session, institute_id: uuid.UUID) -> list[uuid.UUID]:
    return list(db.scalars(
        select(InstituteAssignment.student_user_id).where(
            InstituteAssignment.institute_id == institute_id,
            InstituteAssignment.status.in_((AssignmentStatus.ACTIVE, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE)),
            InstituteAssignment.student_user_id.is_not(None),
        )
    ).all())


def _jobs_found_count(db: Session, user_ids: list[uuid.UUID]) -> int:
    """Jobs found for campus students: job matches (search results) or application rows."""
    if not user_ids:
        return 0
    matched = db.scalar(
        select(func.count()).select_from(JobMatch).where(JobMatch.user_id.in_(user_ids))
    ) or 0
    applied_rows = db.scalar(
        select(func.count()).select_from(Application).where(Application.user_id.in_(user_ids))
    ) or 0
    # Modern search writes job_matches; older flows only wrote applications.
    return max(matched, applied_rows)


def student_activity(db: Session, institute_id: uuid.UUID) -> dict:
    """Campus-wide jobs searched, applied, skipped, and failed for active students."""
    from backend.app.services.dashboard_service import CHART_DAYS, daily_series

    user_ids = active_student_user_ids(db, institute_id)
    by_status = {s.value: 0 for s in ApplicationStatus}
    if user_ids:
        for status, count in db.execute(
            select(Application.status, func.count())
            .where(Application.user_id.in_(user_ids))
            .group_by(Application.status)
        ):
            by_status[status.value] = count
    applied = by_status["applied"]
    failed = by_status["failed"]
    now = datetime.now(timezone.utc)
    today = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    chart_start = today - timedelta(days=CHART_DAYS - 1)
    if user_ids:
        series = daily_series(db, chart_start, Application.user_id.in_(user_ids))
        daily = [{"date": day, **counts} for day, counts in series.items()]
    else:
        daily = [
            {"date": (chart_start + timedelta(days=i)).date().isoformat(), "applied": 0, "failed": 0}
            for i in range(CHART_DAYS)
        ]
    return {
        "searched": _jobs_found_count(db, user_ids),
        "applied": applied,
        "skipped": by_status["skipped"],
        "failed": failed,
        "success_rate": round(applied / (applied + failed), 4) if applied + failed else None,
        "daily": daily,
    }


def current_subscription(db: Session, institute_id: uuid.UUID) -> Subscription | None:
    now = _now()
    subs = db.scalars(
        select(Subscription).where(
            Subscription.institute_id == institute_id,
            Subscription.status.in_(billing_service.ENTITLED),
        ).order_by(Subscription.created_at.desc())
    ).all()
    return next((s for s in subs if billing_service._entitled(s, now)), None)


def _per_student_plan(db: Session) -> Plan | None:
    """The institute plan whose price is the per-student rate (no package, no minimum seats)."""
    billing_service.seed_plans(db)
    return db.scalar(
        select(Plan).where(Plan.is_active.is_(True), Plan.kind == PlanKind.INSTITUTE)
        .order_by(Plan.sort_order, Plan.price_cents).limit(1)
    )


def per_student_billing(db: Session, institute: Institute, active_students: int | None = None) -> dict:
    """Per-student billing summary: no subscription, no pre-bought package.

    The institute pays only for students it has added. Each active student is
    charged the institute plan's per-student price per month.
    """
    if active_students is None:
        active_students = db.scalar(select(func.count()).select_from(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.status == AssignmentStatus.ACTIVE,
        )) or 0
    sub = current_subscription(db, institute.id)
    plan = sub.plan if sub is not None else _per_student_plan(db)
    price = int(getattr(plan, "price_cents", 0) or 0) if plan is not None else 0
    return {
        "model": "per_student",
        "plan_code": getattr(plan, "code", None),
        "plan_name": getattr(plan, "name", "Campus"),
        "per_student_cents": price,
        "currency": getattr(plan, "currency", "INR") or "INR",
        "interval": getattr(plan, "interval", "month") or "month",
        "active_students": int(active_students),
        "monthly_total_cents": price * int(active_students),
        "new_student_charge_cents": price,
        "payer": "institute",
    }


def _ensure_per_student_seat(db: Session, institute: Institute) -> InstituteSeat:
    """Reuse a free seat, else create one seat for the next student.

    Adding a student never requires a pre-bought subscription/package: the seat
    is created on demand and the institute is billed per student (see
    ``per_student_billing``). An existing entitled subscription is reused when
    one is already present.
    """
    seat = _available_seat(db, institute.id)
    if seat is not None:
        return seat
    sub = current_subscription(db, institute.id)
    if sub is None:
        plan = _per_student_plan(db)
        if plan is None:
            raise AppError("NO_PLAN", "No campus plan is available yet. Ask the platform admin to publish one.", 409)
        admin_user_id = institute.claimed_by_user_id
        if admin_user_id is None:
            member = db.scalar(
                select(InstituteMember).where(InstituteMember.institute_id == institute.id)
                .order_by(InstituteMember.created_at.asc())
            )
            admin_user_id = member.user_id if member else None
        if admin_user_id is None:
            raise AppError("NO_ADMIN", "This institute has no admin user.", 400)
        sub = Subscription(
            user_id=admin_user_id,
            institute_id=institute.id,
            plan_id=plan.id,
            plan=plan,
            status=SubscriptionStatus.ACTIVE,
            provider="per_student",
            current_period_start=_now(),
            current_period_end=None,
        )
        db.add(sub)
        db.flush()
    seat = InstituteSeat(institute_id=institute.id, subscription_id=sub.id, status=SeatStatus.PURCHASED)
    db.add(seat)
    db.flush()
    return seat


def seat_count_for_plan(plan: Plan) -> int:
    limits = {**PLAN_LIMITS.get(plan.code, {}), **(plan.limits or {})}
    try:
        return max(1, int(limits.get("seats") or 1))
    except (TypeError, ValueError):
        return 1


def ensure_seats_for_subscription(db: Session, sub: Subscription) -> int:
    if sub.institute_id is None or sub.status not in billing_service.ENTITLED:
        return 0
    existing = db.scalar(select(func.count()).select_from(InstituteSeat).where(
        InstituteSeat.subscription_id == sub.id
    )) or 0
    needed = seat_count_for_plan(sub.plan) - existing
    for _ in range(max(0, needed)):
        db.add(InstituteSeat(institute_id=sub.institute_id, subscription_id=sub.id, status=SeatStatus.PURCHASED))
    if needed > 0:
        db.flush()
    return max(0, needed)


def _available_seat(db: Session, institute_id: uuid.UUID) -> InstituteSeat | None:
    return db.scalar(
        select(InstituteSeat).where(
            InstituteSeat.institute_id == institute_id,
            InstituteSeat.status == SeatStatus.PURCHASED,
        ).order_by(InstituteSeat.created_at.asc())
    )


def _temp_password() -> str:
    """Random login password that meets auth password rules (never email it back via API JSON)."""
    return secrets.token_urlsafe(14)


def _reject_workspace_account(db: Session, user: User) -> None:
    from backend.app.services.workspace import workspace_for

    ws = workspace_for(db, user)["workspace"]
    if ws == "institute":
        raise AppError(
            "NOT_A_CANDIDATE",
            "That email belongs to an institute account. Invite a student email instead.",
            409,
        )
    if ws == "partner":
        raise AppError(
            "NOT_A_CANDIDATE",
            "That email belongs to a partner account. Invite a student email instead.",
            409,
        )
    if ws == "admin":
        raise AppError("NOT_A_CANDIDATE", "That email belongs to an admin account.", 409)


def _split_student_name(name: str) -> tuple[str, str]:
    name = " ".join(name.split())
    if not name:
        return "", ""
    first, _, last = name.partition(" ")
    return first[:100], last.strip()[:100]


def _apply_student_contact(db: Session, user: User, *, name: str, phone: str, created: bool) -> None:
    from backend.app.models import UserProfile

    first, last = _split_student_name(name)
    phone = phone.strip()[:32]
    if created or not (user.first_name or "").strip():
        user.first_name = first
    if created or not (user.last_name or "").strip():
        user.last_name = last
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if profile is None:
        db.add(UserProfile(user_id=user.id, phone=phone))
    elif created or not (profile.phone or "").strip():
        profile.phone = phone


CANDIDATE_GENDERS = ("male", "female", "other", "prefer_not_to_say")
# Course fee in rupees, before 18% GST. The advance is 10% of (fee + GST); balance after placement.
STUDENT_FEES = {
    "non_it_fresher": 50_000,
    "non_it_experienced": 100_000,
    "it_fresher": 10_000,
    "it_below_5": 150_000,
    "it_up_to_5": 150_000,  # legacy alias for it_below_5
    "it_above_5": 200_000,
}
STUDENT_FEE_ALIASES = {"it_up_to_5": "it_below_5"}
STUDENT_GST_PERCENT = 18
STUDENT_ADVANCE_PERCENT = 10


def student_fee_rupees(fee_category: str, db: Session | None = None) -> int | None:
    """Per-student package fee in rupees. Prefer the live campus_* plan price when db is given."""
    raw = str(fee_category or "").strip()
    if not raw:
        return None
    alias = STUDENT_FEE_ALIASES.get(raw, raw)
    if db is not None:
        from backend.app.models import Plan

        code = alias if alias.startswith("campus_") else f"campus_{alias}"
        plan = db.scalar(select(Plan).where(Plan.code == code))
        if plan is not None:
            return max(0, int(plan.price_cents or 0) // 100)
    return STUDENT_FEES.get(alias)
ENROLLMENT_TRACK_TRAINING = "training"
ENROLLMENT_TRACK_PLACEMENT = "placement"
ENROLLMENT_TRACKS = (ENROLLMENT_TRACK_TRAINING, ENROLLMENT_TRACK_PLACEMENT)
_DETAIL_LIMITS = {
    "street": 255, "city": 100, "state": 100, "postal_code": 16, "course": 120, "batch": 60,
    "roll_number": 60, "qualification": 120, "field_of_study": 120, "institution": 190,
    "guardian_name": 190,
}


def enrollment_track_of(details: dict | None) -> str:
    """Campus enrollment track. Missing/legacy values count as training (no agent)."""
    raw = str((details or {}).get("enrollment_track") or "").strip().lower()
    if raw == ENROLLMENT_TRACK_PLACEMENT:
        return ENROLLMENT_TRACK_PLACEMENT
    return ENROLLMENT_TRACK_TRAINING


def is_placement_track(details: dict | None) -> bool:
    return enrollment_track_of(details) == ENROLLMENT_TRACK_PLACEMENT


def candidate_details(raw: dict | None, db: Session | None = None) -> dict:
    """Clean what the institute typed about a candidate. Empty values are dropped."""
    from datetime import date

    raw = raw or {}
    out: dict[str, str] = {}
    for key, limit in _DETAIL_LIMITS.items():
        text = " ".join(str(raw.get(key) or "").split())
        if len(text) > limit:
            raise AppError("INVALID_DETAILS", f"{key.replace('_', ' ').capitalize()} is too long.", 422)
        if text:
            out[key] = text
    gender = str(raw.get("gender") or "").strip().lower()
    if gender:
        if gender not in CANDIDATE_GENDERS:
            raise AppError("INVALID_DETAILS", "Choose a gender from the list.", 422)
        out["gender"] = gender
    dob = str(raw.get("date_of_birth") or "").strip()
    if dob:
        try:
            born = date.fromisoformat(dob)
        except ValueError:
            raise AppError("INVALID_DETAILS", "Enter the date of birth as YYYY-MM-DD.", 422) from None
        if born.year < 1900 or born >= _now().date():
            raise AppError("INVALID_DETAILS", "Enter a valid date of birth.", 422)
        out["date_of_birth"] = born.isoformat()
    year = str(raw.get("passing_year") or "").strip()
    if year:
        if not year.isdigit() or not 1950 <= int(year) <= 2100:
            raise AppError("INVALID_DETAILS", "Enter the passing year as four digits, for example 2026.", 422)
        out["passing_year"] = year
    guardian_phone = " ".join(str(raw.get("guardian_phone") or "").split())
    if guardian_phone:
        digits = sum(ch.isdigit() for ch in guardian_phone)
        if not all(ch.isdigit() or ch in "+-() " for ch in guardian_phone) or not 10 <= digits <= 15:
            raise AppError("INVALID_DETAILS", "Enter a valid guardian phone number.", 422)
        out["guardian_phone"] = guardian_phone
    fee_category = str(raw.get("fee_category") or "").strip()
    if fee_category:
        fee = student_fee_rupees(fee_category, db)
        if fee is None:
            raise AppError("INVALID_DETAILS", "Choose a student type from the list.", 422)
        gst = fee * STUDENT_GST_PERCENT // 100
        total = fee + gst
        advance = total * STUDENT_ADVANCE_PERCENT // 100
        out["fee_category"] = STUDENT_FEE_ALIASES.get(fee_category, fee_category)
        out["fee_rupees"] = str(fee)
        out["gst_rupees"] = str(gst)
        out["total_rupees"] = str(total)
        out["advance_rupees"] = str(advance)
    track = str(raw.get("enrollment_track") or "").strip().lower()
    if track:
        if track not in ENROLLMENT_TRACKS:
            raise AppError(
                "INVALID_DETAILS",
                "Choose Training only or Training + Placement.",
                422,
            )
        out["enrollment_track"] = track
    # Preserve push metadata when re-saving details from an order.
    for key in ("placement_pushed_at", "placement_order_id", "push_assignment_id"):
        value = str(raw.get(key) or "").strip()
        if value:
            out[key] = value[:80] if key != "push_assignment_id" else value[:64]
    return out


def _fill_new_student_profile(db: Session, user: User, details: dict) -> None:
    """A new account starts with what the campus knows, so the student does not retype it."""
    from backend.app.models import UserProfile
    from backend.app.services import master_profile_service

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    if profile is None:
        return
    master = master_profile_service.ensure_master_data(profile)
    personal = master.setdefault("personal", {})
    for source, target in (("street", "street"), ("city", "city"), ("state", "state"),
                           ("postal_code", "postal_code"), ("gender", "gender")):
        if details.get(source) and not personal.get(target):
            personal[target] = details[source]
    profile.master_data = master
    if (details.get("qualification") or details.get("institution")) and not profile.education:
        profile.education = [{
            "school": details.get("institution", ""),
            "degree": details.get("qualification", ""),
            "field": details.get("field_of_study", ""),
            "start_year": "",
            "end_year": details.get("passing_year", ""),
        }]
    if details.get("city") and not profile.preferred_locations:
        profile.preferred_locations = [details["city"]]


def campus_login_url(db: Session, institute: Institute) -> str | None:
    """Where this campus's students sign in, when its address is serving."""
    address = campus_domains(db, institute).get("subdomain")
    if not address or address.get("status") != "active" or not address.get("url"):
        return None
    return f"{address['url'].rstrip('/')}/login"


def _auto_assign_internal_agent(
    db: Session,
    candidate_user_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    """Assign a newly uploaded candidate to the active Internal Agent with the fewest active candidates."""
    from backend.app.models import (
        StaffAssignmentScope,
        StaffAssignmentStatus,
        StaffCandidateAssignment,
        StaffMember,
        StaffMemberRole,
        StaffMemberStatus,
    )

    existing = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == candidate_user_id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    if existing is not None:
        return
    agents = list(db.scalars(select(StaffMember).where(
        StaffMember.status == StaffMemberStatus.ACTIVE,
        StaffMember.role.in_((StaffMemberRole.INTERNAL_AGENT, StaffMemberRole.INTERNAL_AGENT_LEAD)),
    )).all())
    if not agents:
        return
    counts: dict[uuid.UUID, int] = {a.user_id: 0 for a in agents}
    for staff_uid, total in db.execute(
        select(StaffCandidateAssignment.staff_user_id, func.count())
        .where(
            StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
            StaffCandidateAssignment.staff_user_id.in_(list(counts)),
        )
        .group_by(StaffCandidateAssignment.staff_user_id)
    ).all():
        counts[staff_uid] = int(total or 0)
    chosen = min(agents, key=lambda a: (0 if a.role == StaffMemberRole.INTERNAL_AGENT else 1, counts[a.user_id], str(a.user_id)))
    db.add(StaffCandidateAssignment(
        staff_user_id=chosen.user_id,
        candidate_user_id=candidate_user_id,
        scope=StaffAssignmentScope.PLACEMENT,
        status=StaffAssignmentStatus.ACTIVE,
        assigned_by_user_id=actor_id,
    ))
    db.flush()


def invite_candidate(
    db: Session,
    institute: Institute,
    email: str,
    invited_by: User,
    note: str = "",
    *,
    name: str = "",
    phone: str = "",
    password: str | None = None,
    details: dict | None = None,
) -> tuple[InstituteAssignment, str | None]:
    """Add a student: create the account if needed, activate the seat.

    Returns the password the new account was given (the one the institute set, or a generated one),
    or None when the student already had an account and keeps their own password.
    """
    require_active(institute)
    email = email.strip().lower()
    name = " ".join((name or "").split())
    phone = (phone or "").strip()
    clean_details = candidate_details(details, db)
    if not name:
        raise AppError("INVALID_NAME", "Enter the student name.", 422)
    if len(phone) < 5 or len(phone) > 32:
        raise AppError("INVALID_PHONE", "Enter a valid phone number.", 422)
    if "@" not in email or len(email) > 320:
        raise AppError("INVALID_EMAIL", "Enter a valid student email.", 422)
    open_row = db.scalar(select(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.candidate_email == email,
        InstituteAssignment.status.in_(OPEN_ASSIGNMENT_STATUSES),
    ))
    if open_row is not None:
        raise AppError("ALREADY_INVITED", "That student already has an open invitation or seat.", 409)
    # Per-student billing: no pre-bought subscription. A seat is created for
    # this student on demand and the institute pays the per-student charge.
    seat = _ensure_per_student_seat(db, institute)

    existing_user = db.scalar(select(User).where(User.email == email))
    temp_password: str | None = None
    created = False
    if existing_user is None:
        created = True
        temp_password = password or _temp_password()
        first, last = _split_student_name(name)
        existing_user = User(
            email=email,
            password_hash=hash_password(temp_password),
            first_name=first,
            last_name=last,
            is_verified=True,
        )
        db.add(existing_user)
        db.flush()
    else:
        _reject_workspace_account(db, existing_user)

    _apply_student_contact(db, existing_user, name=name, phone=phone, created=created)
    if created:
        db.flush()
        _fill_new_student_profile(db, existing_user, clean_details)

    seat.status = SeatStatus.ASSIGNED
    if "enrollment_track" not in clean_details:
        clean_details["enrollment_track"] = ENROLLMENT_TRACK_TRAINING
    assignment = InstituteAssignment(
        institute_id=institute.id,
        candidate_email=email,
        student_user_id=existing_user.id,
        seat_id=seat.id,
        invited_by_user_id=invited_by.id,
        status=AssignmentStatus.ACTIVE,
        note=note.strip()[:500],
        details=clean_details,
        accepted_at=_now(),
    )
    db.add(assignment)
    db.flush()
    if is_placement_track(clean_details):
        _auto_assign_internal_agent(db, existing_user.id, invited_by.id)
    notify_invite_accepted(db, assignment)
    return assignment, temp_password


def student_order_out(order: InstituteStudentOrder) -> dict:
    kind = (order.kind or "advance").strip().lower() or "advance"
    amount_cents = order.balance_cents if kind == "balance" else order.advance_cents
    return {
        "id": str(order.id),
        "kind": kind,
        "status": order.status,
        "candidate_email": order.candidate_email,
        "candidate_name": order.candidate_name,
        "fee_rupees": order.fee_rupees,
        "gst_rupees": order.gst_rupees,
        "total_rupees": order.total_rupees,
        "advance_cents": order.advance_cents,
        "balance_cents": order.balance_cents,
        "currency": order.currency,
        "payment_url": order.provider_link_url or None,
        "assignment_id": str(order.assignment_id) if order.assignment_id else None,
        "amount_cents": amount_cents,
        "created_at": _iso(order.created_at),
    }


def _placement_fee_amounts(details: dict) -> tuple[int, int, int]:
    """Return (fee_rupees, total_cents, advance_cents) from assignment/order details."""
    fee_rupees = int(details.get("fee_rupees") or 0)
    total_rupees = int(details.get("total_rupees") or 0)
    if "advance_rupees" in details:
        advance_cents = int(details.get("advance_rupees") or 0) * 100
    else:
        advance_cents = int(round(total_rupees * 100 * STUDENT_ADVANCE_PERCENT / 100))
    total_cents = total_rupees * 100
    return fee_rupees, total_cents, advance_cents


def placement_advance_paid(assignment: InstituteAssignment, db: Session | None = None) -> bool:
    details = dict(assignment.details or {})
    if details.get("placement_fee_complete") or details.get("placement_advance_paid"):
        return True
    if details.get("advance_order_id") or details.get("placement_order_id"):
        return True
    if db is None:
        return False
    paid = db.scalar(
        select(InstituteStudentOrder.id).where(
            InstituteStudentOrder.assignment_id == assignment.id,
            InstituteStudentOrder.status == "paid",
            or_(
                InstituteStudentOrder.kind == "advance",
                InstituteStudentOrder.kind.is_(None),
                InstituteStudentOrder.kind == "",
            ),
        )
    )
    if paid is not None:
        return True
    # Legacy rows before kind column / flags: any paid order for this email at the campus.
    return (
        db.scalar(
            select(InstituteStudentOrder.id).where(
                InstituteStudentOrder.institute_id == assignment.institute_id,
                InstituteStudentOrder.candidate_email == assignment.candidate_email,
                InstituteStudentOrder.status == "paid",
            ).limit(1)
        )
        is not None
    )


def placement_fee_complete(assignment: InstituteAssignment) -> bool:
    return bool((assignment.details or {}).get("placement_fee_complete"))


def _validate_student_draft(
    db: Session,
    institute: Institute,
    *,
    email: str,
    name: str,
    phone: str,
    details: dict | None,
) -> tuple[str, str, str, dict]:
    require_active(institute)
    email = email.strip().lower()
    name = " ".join((name or "").split())
    phone = (phone or "").strip()
    clean_details = candidate_details(details, db)
    # Paying the advance always means placement; reject explicit training track.
    raw_track = str((details or {}).get("enrollment_track") or "").strip().lower()
    if raw_track == ENROLLMENT_TRACK_TRAINING:
        raise AppError(
            "INVALID_DETAILS",
            "Training-only students are added without placement charges. Use Add student (training).",
            422,
        )
    clean_details["enrollment_track"] = ENROLLMENT_TRACK_PLACEMENT
    if not clean_details.get("fee_category"):
        raise AppError("INVALID_DETAILS", "Choose a student type before paying the advance.", 422)
    if not name:
        raise AppError("INVALID_NAME", "Enter the student name.", 422)
    if len(phone) < 5 or len(phone) > 32:
        raise AppError("INVALID_PHONE", "Enter a valid phone number.", 422)
    if "@" not in email or len(email) > 320:
        raise AppError("INVALID_EMAIL", "Enter a valid student email.", 422)
    open_row = db.scalar(select(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.candidate_email == email,
        InstituteAssignment.status.in_(OPEN_ASSIGNMENT_STATUSES),
    ))
    if open_row is not None:
        raise AppError("ALREADY_INVITED", "That student already has an open invitation or seat.", 409)
    pending = db.scalar(select(InstituteStudentOrder).where(
        InstituteStudentOrder.institute_id == institute.id,
        InstituteStudentOrder.candidate_email == email,
        InstituteStudentOrder.status == "pending",
    ))
    if pending is not None:
        raise AppError("CHECKOUT_PENDING", "A payment for this student is already in progress.", 409)
    return email, name, phone, clean_details


def start_student_checkout(
    db: Session,
    institute: Institute,
    invited_by: User,
    provider,
    *,
    email: str,
    name: str,
    phone: str,
    note: str = "",
    password: str | None = None,
    details: dict | None = None,
) -> dict:
    """Create a pending student order and open a payment link for the advance."""
    email, name, phone, clean_details = _validate_student_draft(
        db, institute, email=email, name=name, phone=phone, details=details,
    )
    fee_rupees = int(clean_details["fee_rupees"])
    gst_rupees = int(clean_details["gst_rupees"])
    total_rupees = int(clean_details["total_rupees"])
    advance_cents = int(clean_details["advance_rupees"]) * 100
    if advance_cents < 100:
        raise AppError("INVALID_DETAILS", "Advance amount is too small to charge.", 422)

    order = InstituteStudentOrder(
        institute_id=institute.id,
        created_by_user_id=invited_by.id,
        candidate_name=name,
        candidate_phone=phone,
        candidate_email=email,
        note=(note or "").strip()[:500],
        draft_password=(password or "").strip(),
        details=clean_details,
        kind="advance",
        fee_rupees=fee_rupees,
        gst_rupees=gst_rupees,
        total_rupees=total_rupees,
        advance_cents=advance_cents,
        balance_cents=max(0, total_rupees * 100 - advance_cents),
        currency="INR",
        status="pending",
        provider=getattr(provider, "name", "null") or "null",
    )
    db.add(order)
    db.flush()

    label = clean_details.get("fee_category", "student").replace("_", " ")
    link = provider.create_payment_link(
        amount_cents=advance_cents,
        currency="INR",
        description=f"Campus student advance · {label} · {name}",
        customer_name=institute.contact_name or institute.name,
        customer_email=invited_by.email,
        order_id=str(order.id),
        purpose="campus_student_advance",
    )
    order.provider_link_id = (link.id or "")[:128]
    order.provider_link_url = (link.url or "")[:1024]
    if link.status == "paid":
        fulfill_student_order(db, str(order.id), payment_id=link.id or f"null_{order.id}")
    db.flush()
    return {
        "order": student_order_out(order),
        "payment_url": order.provider_link_url or None,
        "amount_cents": order.advance_cents,
        "already_paid": order.status == "paid",
    }


def _mark_assignment_advance_paid(assignment: InstituteAssignment, order: InstituteStudentOrder, extra: dict | None = None) -> None:
    merged = dict(assignment.details or {})
    if extra:
        merged.update(extra)
    merged["enrollment_track"] = ENROLLMENT_TRACK_PLACEMENT
    merged["placement_advance_paid"] = True
    merged["placement_fee_complete"] = bool(merged.get("placement_fee_complete"))
    merged["advance_order_id"] = str(order.id)
    if not merged.get("fee_rupees") and order.fee_rupees:
        merged["fee_rupees"] = str(order.fee_rupees)
        merged["gst_rupees"] = str(order.gst_rupees)
        merged["total_rupees"] = str(order.total_rupees)
        merged["advance_rupees"] = str(order.advance_cents // 100)
    assignment.details = merged


def fulfill_student_order(db: Session, order_id: str, *, payment_id: str = "") -> bool:
    """Fulfill advance (activate seat) or balance (complete fee + partner commission). Idempotent."""
    try:
        oid = uuid.UUID(order_id)
    except ValueError:
        return False
    order = db.get(InstituteStudentOrder, oid)
    if order is None:
        return False
    kind = (order.kind or "advance").strip().lower() or "advance"

    if kind == "balance":
        return _fulfill_balance_order(db, order, payment_id=payment_id)

    if order.status == "paid" and order.assignment_id is not None:
        return True
    if order.status not in ("pending", "paid"):
        return False

    institute = db.get(Institute, order.institute_id)
    actor = db.get(User, order.created_by_user_id)
    if institute is None or actor is None:
        return False

    details = dict(order.details or {})
    details["enrollment_track"] = ENROLLMENT_TRACK_PLACEMENT
    push_raw = str(details.get("push_assignment_id") or "").strip()
    temp_password: str | None = None

    if push_raw:
        try:
            push_id = uuid.UUID(push_raw)
        except ValueError:
            return False
        assignment = db.get(InstituteAssignment, push_id)
        if (
            assignment is None
            or assignment.institute_id != institute.id
            or assignment.candidate_email != order.candidate_email
        ):
            return False
        if assignment.status not in (*OPEN_ASSIGNMENT_STATUSES, AssignmentStatus.SUSPENDED):
            return False
        # Upgrade existing roster row; agent helper is idempotent if already assigned.
        extra = {k: v for k, v in details.items() if k != "push_assignment_id"}
        extra["placement_pushed_at"] = (assignment.details or {}).get("placement_pushed_at") or _now().isoformat()
        extra["placement_order_id"] = str(order.id)
        _mark_assignment_advance_paid(assignment, order, extra)
        if order.note and not assignment.note:
            assignment.note = order.note[:500]
        db.flush()
        if assignment.student_user_id:
            _auto_assign_internal_agent(db, assignment.student_user_id, actor.id)
    else:
        password = order.draft_password.strip() or None
        assignment, temp_password = invite_candidate(
            db,
            institute,
            order.candidate_email,
            actor,
            order.note,
            name=order.candidate_name,
            phone=order.candidate_phone,
            password=password,
            details=details,
        )
        _mark_assignment_advance_paid(assignment, order)

    order.status = "paid"
    order.assignment_id = assignment.id
    order.draft_password = ""
    if payment_id:
        order.payment_id = payment_id[:255]
        existing = db.scalar(select(Payment).where(Payment.provider_payment_id == payment_id[:255]))
        if existing is None:
            db.add(Payment(
                user_id=actor.id,
                provider=order.provider or "null",
                provider_payment_id=payment_id[:255],
                amount_cents=order.advance_cents,
                currency=order.currency or "INR",
                status="captured",
                method="payment_link",
                description=f"Student advance · {order.candidate_email}",
                paid_at=_now(),
            ))
    db.flush()

    if not push_raw and not order.credentials_sent:
        try:
            from backend.app.services.email_service import (
                get_email_sender,
                institute_student_credentials_email,
                institute_student_enrolled_email,
            )
            login_url = campus_login_url(db, institute)
            sender = get_email_sender(db, institute)
            if temp_password:
                sender.send(institute_student_credentials_email(
                    order.candidate_email, institute.name, temp_password, db, login_url=login_url,
                ))
            else:
                sender.send(institute_student_enrolled_email(
                    order.candidate_email, institute.name, db, login_url=login_url,
                ))
            order.credentials_sent = True
        except Exception:
            pass
    elif push_raw:
        order.credentials_sent = True
    db.flush()
    return True


def _fulfill_balance_order(db: Session, order: InstituteStudentOrder, *, payment_id: str = "") -> bool:
    if order.status == "paid":
        return True
    if order.status != "pending":
        return False
    if order.assignment_id is None:
        return False

    institute = db.get(Institute, order.institute_id)
    actor = db.get(User, order.created_by_user_id)
    assignment = db.get(InstituteAssignment, order.assignment_id)
    if institute is None or actor is None or assignment is None:
        return False
    if assignment.institute_id != institute.id:
        return False

    payment_row: Payment | None = None
    order.status = "paid"
    if payment_id:
        order.payment_id = payment_id[:255]
        payment_row = db.scalar(select(Payment).where(Payment.provider_payment_id == payment_id[:255]))
        if payment_row is None:
            payment_row = Payment(
                user_id=actor.id,
                provider=order.provider or "null",
                provider_payment_id=payment_id[:255],
                amount_cents=order.balance_cents or max(0, order.total_rupees * 100 - order.advance_cents),
                currency=order.currency or "INR",
                status="captured",
                method="payment_link",
                description=f"Student balance · {order.candidate_email}",
                paid_at=_now(),
            )
            db.add(payment_row)
            db.flush()

    merged = dict(assignment.details or {})
    merged["enrollment_track"] = ENROLLMENT_TRACK_PLACEMENT
    merged["placement_advance_paid"] = True
    merged["placement_fee_complete"] = True
    merged["balance_order_id"] = str(order.id)
    if order.fee_rupees and not merged.get("fee_rupees"):
        merged["fee_rupees"] = str(order.fee_rupees)
        merged["gst_rupees"] = str(order.gst_rupees)
        merged["total_rupees"] = str(order.total_rupees)
    assignment.details = merged
    db.flush()

    from backend.app.services import partner_service
    partner_service.maybe_accrue_placement_commission(db, assignment, payment_row)
    return True


def start_placement_push_checkout(
    db: Session,
    institute: Institute,
    actor: User,
    provider,
    assignment_id: uuid.UUID,
    *,
    fee_category: str,
    note: str = "",
) -> dict:
    """Pay placement advance to upgrade a training-only student. Idempotent against duplicates."""
    require_active(institute)
    assignment = db.get(InstituteAssignment, assignment_id)
    if assignment is None or assignment.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Student not found.", 404)
    if assignment.status not in (
        *OPEN_ASSIGNMENT_STATUSES,
        AssignmentStatus.SUSPENDED,
    ):
        raise AppError("INVALID_STATUS", "This student cannot be pushed to placement.", 422)
    if is_placement_track(assignment.details):
        raise AppError("ALREADY_PLACEMENT", "This student is already on placement.", 409)

    pending = db.scalar(select(InstituteStudentOrder).where(
        InstituteStudentOrder.institute_id == institute.id,
        InstituteStudentOrder.candidate_email == assignment.candidate_email,
        InstituteStudentOrder.status == "pending",
    ))
    if pending is not None:
        raise AppError("CHECKOUT_PENDING", "A payment for this student is already in progress.", 409)

    fee_category = (fee_category or "").strip()
    clean_details = candidate_details({
        **dict(assignment.details or {}),
        "fee_category": fee_category,
        "enrollment_track": ENROLLMENT_TRACK_PLACEMENT,
        "push_assignment_id": str(assignment.id),
    }, db)
    if not clean_details.get("fee_category"):
        raise AppError("INVALID_DETAILS", "Choose a student type before paying the advance.", 422)

    fee_rupees = int(clean_details["fee_rupees"])
    gst_rupees = int(clean_details["gst_rupees"])
    total_rupees = int(clean_details["total_rupees"])
    advance_cents = int(clean_details["advance_rupees"]) * 100
    if advance_cents < 100:
        raise AppError("INVALID_DETAILS", "Advance amount is too small to charge.", 422)

    name = ""
    phone = ""
    if assignment.student_user_id:
        student = db.get(User, assignment.student_user_id)
        if student is not None:
            name = f"{student.first_name} {student.last_name}".strip()
            from backend.app.models import UserProfile
            profile = db.scalar(select(UserProfile).where(UserProfile.user_id == student.id))
            if profile is not None:
                phone = (profile.phone or "").strip()
    name = name or assignment.candidate_email
    phone = phone or "0000000000"

    order = InstituteStudentOrder(
        institute_id=institute.id,
        created_by_user_id=actor.id,
        candidate_name=name[:190],
        candidate_phone=phone[:32],
        candidate_email=assignment.candidate_email,
        note=(note or "").strip()[:500],
        draft_password="",
        details=clean_details,
        kind="advance",
        fee_rupees=fee_rupees,
        gst_rupees=gst_rupees,
        total_rupees=total_rupees,
        advance_cents=advance_cents,
        balance_cents=max(0, total_rupees * 100 - advance_cents),
        currency="INR",
        status="pending",
        provider=getattr(provider, "name", "null") or "null",
        assignment_id=assignment.id,
    )
    db.add(order)
    db.flush()

    label = clean_details.get("fee_category", "student").replace("_", " ")
    link = provider.create_payment_link(
        amount_cents=advance_cents,
        currency="INR",
        description=f"Campus placement advance · {label} · {name}",
        customer_name=institute.contact_name or institute.name,
        customer_email=actor.email,
        order_id=str(order.id),
        purpose="campus_student_advance",
    )
    order.provider_link_id = (link.id or "")[:128]
    order.provider_link_url = (link.url or "")[:1024]
    if link.status == "paid":
        fulfill_student_order(db, str(order.id), payment_id=link.id or f"null_{order.id}")
    db.flush()
    return {
        "order": student_order_out(order),
        "payment_url": order.provider_link_url or None,
        "amount_cents": order.advance_cents,
        "already_paid": order.status == "paid",
    }


def start_balance_checkout(
    db: Session,
    institute: Institute,
    actor: User,
    provider,
    assignment_id: uuid.UUID,
) -> dict:
    """Collect final placement balance after advance; partner commission accrues on fulfill."""
    require_active(institute)
    assignment = db.get(InstituteAssignment, assignment_id)
    if assignment is None or assignment.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Student not found.", 404)
    if assignment.status not in (*OPEN_ASSIGNMENT_STATUSES, AssignmentStatus.SUSPENDED):
        raise AppError("INVALID_STATUS", "This student is not on the active roster.", 422)
    if not is_placement_track(assignment.details):
        raise AppError(
            "NOT_PLACEMENT",
            "Final payment is only for placement students. Training students have no ApplyXAI placement fee.",
            422,
        )
    if placement_fee_complete(assignment):
        raise AppError("FEE_COMPLETE", "Placement fee is already fully paid for this student.", 409)
    if not placement_advance_paid(assignment, db):
        raise AppError("ADVANCE_REQUIRED", "Pay the placement advance before collecting the final balance.", 422)

    pending = db.scalar(select(InstituteStudentOrder).where(
        InstituteStudentOrder.institute_id == institute.id,
        InstituteStudentOrder.assignment_id == assignment.id,
        InstituteStudentOrder.status == "pending",
    ))
    if pending is None:
        pending = db.scalar(select(InstituteStudentOrder).where(
            InstituteStudentOrder.institute_id == institute.id,
            InstituteStudentOrder.candidate_email == assignment.candidate_email,
            InstituteStudentOrder.status == "pending",
        ))
    if pending is not None:
        if (pending.kind or "advance") == "balance" and pending.provider_link_url:
            return {
                "order": student_order_out(pending),
                "payment_url": pending.provider_link_url or None,
                "amount_cents": pending.balance_cents,
                "already_paid": False,
            }
        raise AppError("CHECKOUT_PENDING", "A payment for this student is already in progress.", 409)

    details = candidate_details({
        **dict(assignment.details or {}),
        "enrollment_track": ENROLLMENT_TRACK_PLACEMENT,
    }, db)
    if not details.get("fee_category") and not details.get("fee_rupees"):
        raise AppError("INVALID_DETAILS", "This student has no placement fee on file.", 422)

    fee_rupees = int(details.get("fee_rupees") or 0)
    gst_rupees = int(details.get("gst_rupees") or 0)
    total_rupees = int(details.get("total_rupees") or 0)
    if total_rupees <= 0 and fee_rupees > 0:
        total_rupees = fee_rupees + gst_rupees
    _, total_cents, advance_cents = _placement_fee_amounts({
        **details,
        "fee_rupees": fee_rupees,
        "total_rupees": total_rupees,
    })
    # Prefer amounts already stored from the advance order when present.
    paid_advance = db.scalar(
        select(InstituteStudentOrder).where(
            InstituteStudentOrder.assignment_id == assignment.id,
            InstituteStudentOrder.status == "paid",
            or_(
                InstituteStudentOrder.kind == "advance",
                InstituteStudentOrder.kind.is_(None),
                InstituteStudentOrder.kind == "",
            ),
        ).order_by(InstituteStudentOrder.created_at.desc())
    )
    if paid_advance is not None:
        fee_rupees = paid_advance.fee_rupees or fee_rupees
        gst_rupees = paid_advance.gst_rupees or gst_rupees
        total_rupees = paid_advance.total_rupees or total_rupees
        advance_cents = paid_advance.advance_cents or advance_cents
        total_cents = total_rupees * 100
    balance_cents = max(0, total_cents - advance_cents)
    if balance_cents < 100:
        raise AppError("INVALID_DETAILS", "Balance amount is too small to charge.", 422)

    name = ""
    if assignment.student_user_id:
        student = db.get(User, assignment.student_user_id)
        if student is not None:
            name = f"{student.first_name} {student.last_name}".strip()
    name = name or assignment.candidate_email

    order = InstituteStudentOrder(
        institute_id=institute.id,
        created_by_user_id=actor.id,
        candidate_name=name[:190],
        candidate_phone="",
        candidate_email=assignment.candidate_email,
        note="",
        draft_password="",
        details=details,
        kind="balance",
        fee_rupees=fee_rupees,
        gst_rupees=gst_rupees,
        total_rupees=total_rupees,
        advance_cents=advance_cents,
        balance_cents=balance_cents,
        currency="INR",
        status="pending",
        provider=getattr(provider, "name", "null") or "null",
        assignment_id=assignment.id,
    )
    db.add(order)
    db.flush()

    label = str(details.get("fee_category") or "student").replace("_", " ")
    link = provider.create_payment_link(
        amount_cents=balance_cents,
        currency="INR",
        description=f"Campus placement balance · {label} · {name}",
        customer_name=institute.contact_name or institute.name,
        customer_email=actor.email,
        order_id=str(order.id),
        purpose="campus_student_balance",
    )
    order.provider_link_id = (link.id or "")[:128]
    order.provider_link_url = (link.url or "")[:1024]
    if link.status == "paid":
        fulfill_student_order(db, str(order.id), payment_id=link.id or f"null_{order.id}")
    db.flush()
    return {
        "order": student_order_out(order),
        "payment_url": order.provider_link_url or None,
        "amount_cents": order.balance_cents,
        "already_paid": order.status == "paid",
    }


def get_student_order(db: Session, institute: Institute, order_id: uuid.UUID) -> InstituteStudentOrder:
    order = db.get(InstituteStudentOrder, order_id)
    if order is None or order.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Student checkout not found.", 404)
    return order


def managed_institute_for_user(db: Session, user_id: uuid.UUID) -> Institute | None:
    """Sponsoring institute when the user has an active entitled campus seat."""
    assignment = active_assignment_for_user(db, user_id)
    if assignment is None:
        return None
    return db.get(Institute, assignment.institute_id)


# Roster statuses that may use campus ↔ candidate chat (billing entitlement not required).
CHAT_ROSTER_STATUSES = (
    AssignmentStatus.ACTIVE,
    AssignmentStatus.SUSPENDED,
    AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE,
    AssignmentStatus.INVITED,
)


def roster_assignment_for_user(db: Session, user_id: uuid.UUID) -> InstituteAssignment | None:
    """Open campus roster row for messaging, even if the institute subscription lapsed."""
    return db.scalar(
        select(InstituteAssignment)
        .where(
            InstituteAssignment.student_user_id == user_id,
            InstituteAssignment.status.in_(CHAT_ROSTER_STATUSES),
        )
        .order_by(InstituteAssignment.accepted_at.desc().nullslast(), InstituteAssignment.created_at.desc())
        .limit(1)
    )


def roster_institute_for_user(db: Session, user_id: uuid.UUID) -> Institute | None:
    """Institute the candidate can message — roster membership, not paid entitlement."""
    managed = managed_institute_for_user(db, user_id)
    if managed is not None:
        return managed
    assignment = roster_assignment_for_user(db, user_id)
    if assignment is None:
        return None
    return db.get(Institute, assignment.institute_id)


def student_on_institute_roster(db: Session, institute_id: uuid.UUID, candidate_user_id: uuid.UUID) -> bool:
    return (
        db.scalar(
            select(InstituteAssignment.id).where(
                InstituteAssignment.institute_id == institute_id,
                InstituteAssignment.student_user_id == candidate_user_id,
                InstituteAssignment.status.in_(CHAT_ROSTER_STATUSES),
            ).limit(1)
        )
        is not None
    )


def roster_assignment_for_student(
    db: Session, institute_id: uuid.UUID, candidate_user_id: uuid.UUID,
) -> InstituteAssignment | None:
    return db.scalar(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute_id,
            InstituteAssignment.student_user_id == candidate_user_id,
            InstituteAssignment.status.in_(CHAT_ROSTER_STATUSES),
        ).order_by(InstituteAssignment.created_at.desc()).limit(1)
    )


def assignment_out(row: InstituteAssignment, db: Session | None = None) -> dict:
    name = ""
    phone = ""
    if db is not None and row.student_user_id:
        from backend.app.models import UserProfile

        student = db.get(User, row.student_user_id)
        if student is not None:
            name = f"{student.first_name} {student.last_name}".strip()
            profile = db.scalar(select(UserProfile).where(UserProfile.user_id == student.id))
            if profile is not None:
                phone = (profile.phone or "").strip()
    details = dict(row.details or {})
    track = enrollment_track_of(details)
    fee_complete = bool(details.get("placement_fee_complete"))
    advance_paid = bool(
        details.get("placement_advance_paid")
        or details.get("advance_order_id")
        or details.get("placement_order_id")
        or fee_complete
    )
    balance_due_cents = 0
    if track == ENROLLMENT_TRACK_PLACEMENT and advance_paid and not fee_complete:
        try:
            _, total_cents, advance_cents = _placement_fee_amounts(details)
            balance_due_cents = max(0, total_cents - advance_cents)
        except (TypeError, ValueError):
            balance_due_cents = 0
    return {
        "id": str(row.id),
        "candidate_email": row.candidate_email,
        "candidate_name": name or None,
        "candidate_phone": phone or None,
        "student_user_id": str(row.student_user_id) if row.student_user_id else None,
        "seat_id": str(row.seat_id) if row.seat_id else None,
        "status": row.status.value,
        "note": row.note,
        "details": details,
        "enrollment_track": track,
        "placement_pushed_at": details.get("placement_pushed_at") or None,
        "placement_advance_paid": advance_paid if track == ENROLLMENT_TRACK_PLACEMENT else False,
        "placement_fee_complete": fee_complete if track == ENROLLMENT_TRACK_PLACEMENT else False,
        "balance_due_cents": balance_due_cents,
        "accepted_at": _iso(row.accepted_at),
        "released_at": _iso(row.released_at),
        "created_at": _iso(row.created_at),
    }


def assignment_activity_map(db: Session, user_ids: list[uuid.UUID]) -> dict[str, dict]:
    """Per-student searched/applied/skipped/failed totals for a roster page."""
    empty = {"searched": 0, "applied": 0, "skipped": 0, "failed": 0}
    out = {str(uid): dict(empty) for uid in user_ids}
    if not user_ids:
        return out
    for user_id, status, n in db.execute(
        select(Application.user_id, Application.status, func.count())
        .where(Application.user_id.in_(user_ids))
        .group_by(Application.user_id, Application.status)
    ):
        bucket = out.setdefault(str(user_id), dict(empty))
        bucket["searched"] += n
        key = status.value
        if key in ("applied", "skipped", "failed"):
            bucket[key] += n
    for user_id, n in db.execute(
        select(JobMatch.user_id, func.count())
        .where(JobMatch.user_id.in_(user_ids))
        .group_by(JobMatch.user_id)
    ):
        bucket = out.setdefault(str(user_id), dict(empty))
        # Search results live in job_matches; keep the larger of matches vs application rows.
        bucket["searched"] = max(bucket["searched"], n)
    return out


def list_assignments(
    db: Session,
    institute: Institute,
    params: PageParams,
    status: AssignmentStatus | None = None,
    q: str | None = None,
    track: str | None = None,
) -> dict:
    stmt = select(InstituteAssignment).where(InstituteAssignment.institute_id == institute.id)
    if status is not None:
        stmt = stmt.where(InstituteAssignment.status == status)
    if q and q.strip():
        term = f"%{q.strip()}%"
        stmt = (
            stmt.outerjoin(User, User.id == InstituteAssignment.student_user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(or_(
                InstituteAssignment.candidate_email.ilike(term),
                User.email.ilike(term),
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                (User.first_name + " " + User.last_name).ilike(term),
                UserProfile.phone.ilike(term),
            ))
        )
    track_norm = (track or "").strip().lower()
    if track_norm in ENROLLMENT_TRACKS:
        dialect = db.get_bind().dialect.name
        if dialect == "postgresql":
            track_expr = func.coalesce(InstituteAssignment.details["enrollment_track"].as_string(), "")
        else:
            track_expr = func.coalesce(
                func.json_extract(InstituteAssignment.details, "$.enrollment_track"),
                "",
            )
        if track_norm == ENROLLMENT_TRACK_PLACEMENT:
            stmt = stmt.where(track_expr == ENROLLMENT_TRACK_PLACEMENT)
        else:
            stmt = stmt.where(or_(track_expr == ENROLLMENT_TRACK_TRAINING, track_expr == ""))
    stmt = stmt.order_by(InstituteAssignment.created_at.desc())
    rows, total = paginate(db, stmt, params)
    activity = assignment_activity_map(db, [r.student_user_id for r in rows if r.student_user_id])
    items = []
    for row in rows:
        payload = assignment_out(row, db)
        payload["activity"] = (
            activity.get(str(row.student_user_id), {"searched": 0, "applied": 0, "skipped": 0, "failed": 0})
            if row.student_user_id else {"searched": 0, "applied": 0, "skipped": 0, "failed": 0}
        )
        items.append(payload)
    return page_response(items, total, params)


def assignments_for_institute(db: Session, institute: Institute, assignment_ids: list[uuid.UUID]) -> list[InstituteAssignment]:
    """Every id must belong to this institute. A mixed list reveals nothing about the other rows."""
    wanted = list(dict.fromkeys(assignment_ids))
    if not wanted:
        return []
    rows = list(db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.id.in_(wanted),
        )
    ))
    if len(rows) != len(wanted):
        raise AppError("NOT_FOUND", "Student not found.", 404)
    return rows


def get_assignment(db: Session, institute: Institute, assignment_id: uuid.UUID) -> InstituteAssignment:
    row = db.get(InstituteAssignment, assignment_id)
    if row is not None and row.institute_id == institute.id:
        return row
    # Legacy support_message links used candidate user id in place of assignment id.
    by_user = db.scalar(
        select(InstituteAssignment)
        .where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.student_user_id == assignment_id,
        )
        .order_by(InstituteAssignment.created_at.desc())
        .limit(1)
    )
    if by_user is None:
        raise AppError("NOT_FOUND", "Student not found.", 404)
    return by_user


def student_detail(db: Session, institute: Institute, assignment_id: uuid.UUID) -> dict:
    """Roster identity and application counts. Documents and answers are not loaded."""
    row = get_assignment(db, institute, assignment_id)
    user = db.get(User, row.student_user_id) if row.student_user_id else None
    by_status = {s.value: 0 for s in ApplicationStatus}
    if user is not None:
        for status, count in db.execute(
            select(Application.status, func.count()).where(Application.user_id == user.id).group_by(Application.status)
        ):
            by_status[status.value] = count
    applied = by_status["applied"]
    failed = by_status["failed"]
    from backend.app.services.dashboard_service import CHART_DAYS, daily_series

    today = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    chart_start = today - timedelta(days=CHART_DAYS - 1)
    # Counts per day only: no job titles, companies, or links reach the campus.
    series = daily_series(db, chart_start, Application.user_id == user.id) if user is not None else {
        (chart_start + timedelta(days=i)).date().isoformat(): {"applied": 0, "failed": 0} for i in range(CHART_DAYS)
    }
    searched = _jobs_found_count(db, [user.id]) if user is not None else 0
    return {
        "assignment": assignment_out(row, db),
        "applications_daily": [{"date": day, **counts} for day, counts in series.items()],
        "user": None if user is None else {
            "id": str(user.id),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "is_active": user.is_active,
            "is_verified": user.is_verified,
            "last_login_at": _iso(user.last_login_at),
            "created_at": _iso(user.created_at),
        },
        "activity": {
            "searched": searched,
            "applied": applied,
            "skipped": by_status["skipped"],
            "failed": failed,
            "success_rate": round(applied / (applied + failed), 4) if applied + failed else None,
        },
        "applications_by_status": by_status,
        # Roster counts only. Resume bytes, answers, tokens, and the admin bundle stay off this route.
        "candidate": None,
    }


def list_invites(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.status.in_((AssignmentStatus.INVITED, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE)),
        ).order_by(InstituteAssignment.created_at.desc())
    ).all()
    items = []
    for row in rows:
        payload = assignment_out(row, db)
        invite = db.scalar(
            select(InstituteInvite)
            .where(InstituteInvite.assignment_id == row.id, InstituteInvite.accepted_at.is_(None))
            .order_by(InstituteInvite.expires_at.desc())
        )
        payload["expires_at"] = _iso(invite.expires_at) if invite else None
        items.append(payload)
    return items


def list_seats(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(
        select(InstituteSeat).where(InstituteSeat.institute_id == institute.id)
        .order_by(InstituteSeat.created_at.asc())
    ).all()
    by_seat: dict[str, InstituteAssignment] = {}
    if rows:
        for assignment in db.scalars(
            select(InstituteAssignment).where(
                InstituteAssignment.institute_id == institute.id,
                InstituteAssignment.seat_id.in_([s.id for s in rows]),
            )
        ):
            if assignment.seat_id is not None:
                by_seat[str(assignment.seat_id)] = assignment
    return [{
        "id": str(s.id),
        "subscription_id": str(s.subscription_id),
        "status": s.status.value,
        "created_at": _iso(s.created_at),
        "assignment": assignment_out(by_seat[str(s.id)], db) if str(s.id) in by_seat else None,
    } for s in rows]


def invite_preview(db: Session, raw_token: str) -> dict:
    invite, assignment = _invite_for(db, raw_token)
    institute = db.get(Institute, assignment.institute_id)
    return {
        "institute_name": institute.name if institute else "Institute",
        "email": assignment.candidate_email,
        "status": assignment.status.value,
        "expires_at": _iso(invite.expires_at),
    }


def _invite_for(db: Session, raw_token: str) -> tuple[InstituteInvite, InstituteAssignment]:
    invite = db.scalar(select(InstituteInvite).where(InstituteInvite.token_hash == hash_token(raw_token)))
    if invite is None or invite.accepted_at is not None or invite.expires_at <= _now():
        raise AppError("INVALID_TOKEN", "This invitation is invalid or has expired.", 400)
    assignment = db.get(InstituteAssignment, invite.assignment_id)
    if assignment is None or assignment.status not in (
        AssignmentStatus.INVITED, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE,
    ):
        raise AppError("INVALID_TOKEN", "This invitation is no longer open.", 400)
    return invite, assignment


def accept_invite(db: Session, user: User, raw_token: str) -> InstituteAssignment:
    invite, assignment = _invite_for(db, raw_token)
    if user.email != assignment.candidate_email:
        raise AppError("INVITE_EMAIL_MISMATCH", "Log in with the email this invitation was sent to.", 403)
    assignment.student_user_id = user.id
    assignment.status = AssignmentStatus.ACTIVE
    assignment.accepted_at = _now()
    invite.accepted_at = _now()
    if assignment.seat_id:
        seat = db.get(InstituteSeat, assignment.seat_id)
        if seat is not None:
            seat.status = SeatStatus.ASSIGNED
    db.flush()
    notify_invite_accepted(db, assignment)
    return assignment


def notify_candidate_invited(db: Session, institute: Institute, candidate_email: str, raw_token: str) -> None:
    from backend.app.models import User
    from backend.app.services import notification_service

    user = db.scalar(select(User).where(User.email == candidate_email.lower().strip()))
    if user is None:
        return
    link = f"/invite/{raw_token}"
    notification_service.notify_event(
        db,
        user.id,
        "institute_invite",
        link=link,
        variables={
            "institute_name": institute.name,
            "message": f"{institute.name} reserved a seat for you. Open the invitation to accept.",
        },
        institute=institute,
    )


def notify_invite_accepted(db: Session, assignment: InstituteAssignment) -> None:
    from backend.app.models.enums import InstituteMemberRole
    from backend.app.services import notification_service

    institute = db.get(Institute, assignment.institute_id)
    if institute is None:
        return
    admins = db.scalars(
        select(InstituteMember).where(
            InstituteMember.institute_id == institute.id,
            InstituteMember.role == InstituteMemberRole.ADMIN,
        )
    ).all()
    message = f"{assignment.candidate_email} joined {institute.name}."
    for member in admins:
        notification_service.notify_event(
            db,
            member.user_id,
            "institute_invite_accepted",
            link="/institute/students",
            variables={"candidate_email": assignment.candidate_email, "institute_name": institute.name, "message": message},
        )


_RELEASABLE_STATUSES = (*OPEN_ASSIGNMENT_STATUSES, AssignmentStatus.SUSPENDED)


def release_assignment(
    db: Session, institute: Institute, assignment_id: uuid.UUID,
) -> tuple[InstituteAssignment, str | None]:
    """Unbind a candidate from campus billing. Institute seats stay in inventory as available."""
    assignment = db.get(InstituteAssignment, assignment_id)
    if assignment is None or assignment.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Assignment not found.", 404)
    if assignment.status not in _RELEASABLE_STATUSES:
        raise AppError("NOT_OPEN", "That candidate is already released from this campus.", 409)
    notify_email = (
        assignment.candidate_email
        if assignment.status in (AssignmentStatus.ACTIVE, AssignmentStatus.SUSPENDED)
        else None
    )
    _free_seat(db, assignment)
    assignment.status = AssignmentStatus.RELEASED
    assignment.released_at = _now()
    db.flush()
    return assignment, notify_email


def suspend_assignment(
    db: Session, institute: Institute, assignment_id: uuid.UUID,
) -> tuple[InstituteAssignment, str | None]:
    """Suspend an active student. Returns (assignment, student_email_to_notify)."""
    assignment = db.get(InstituteAssignment, assignment_id)
    if assignment is None or assignment.institute_id != institute.id:
        raise AppError("NOT_FOUND", "Assignment not found.", 404)
    if assignment.status != AssignmentStatus.ACTIVE:
        raise AppError("NOT_ACTIVE", "Only an active student can be suspended.", 409)
    notify_email = assignment.candidate_email
    _free_seat(db, assignment)
    assignment.status = AssignmentStatus.SUSPENDED
    assignment.released_at = _now()
    db.flush()
    return assignment, notify_email


def _free_seat(db: Session, assignment: InstituteAssignment) -> None:
    if assignment.seat_id is None:
        return
    seat = db.get(InstituteSeat, assignment.seat_id)
    if seat is not None and seat.status == SeatStatus.ASSIGNED:
        seat.status = SeatStatus.PURCHASED
    assignment.seat_id = None


def close_assignments(db: Session, institute: Institute, status: AssignmentStatus = AssignmentStatus.SUSPENDED) -> int:
    rows = db.scalars(select(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.status.in_(OPEN_ASSIGNMENT_STATUSES),
    )).all()
    for row in rows:
        _free_seat(db, row)
        row.status = status
        row.released_at = _now()
    db.flush()
    return len(rows)


def set_status(db: Session, institute: Institute, status: InstituteStatus) -> Institute:
    if status not in InstituteStatus:
        raise AppError("INVALID_STATUS", "Unknown institute status.", 422)
    institute.status = status
    if status in (InstituteStatus.SUSPENDED, InstituteStatus.CLOSED):
        close_assignments(db, institute, AssignmentStatus.SUSPENDED if status == InstituteStatus.SUSPENDED else AssignmentStatus.CANCELLED)
    db.flush()
    return institute


def update_by_admin(db: Session, institute: Institute, *, name: str, contact_name: str = "", phone: str = "") -> Institute:
    save_profile(db, institute, {"name": name, "contact_name": contact_name, "phone": phone})
    return institute


def save_profile(db: Session, institute: Institute, body: dict) -> Institute:
    if name := (body.get("name") or "").strip():
        institute.name = name[:190]
    if contact := (body.get("contact_name") or "").strip():
        institute.contact_name = contact[:190]
    if "phone" in body:
        institute.phone = str(body.get("phone") or "")[:32]
    itype = str(body.get("institute_type") or institute.institute_type).upper()
    institute.institute_type = itype if itype in INSTITUTE_TYPES else institute.institute_type
    gstin, pan = _validate_tax(body.get("gstin") or "", body.get("pan_number") or "")
    if "gstin" in body:
        institute.gstin = gstin
    if "pan_number" in body:
        institute.pan_number = pan
    db.flush()
    return institute


def _normalize_brand_name(raw: object) -> str:
    text = " ".join(str(raw or "").split())
    return text[:80]


def _normalize_logo_url(raw: object, institute_id: uuid.UUID | None = None) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    if institute_id is not None and institute_logo_service.is_own_upload_url(institute_id, text):
        return text  # this campus's own uploaded logo
    parsed = urlparse(text)
    if len(text) > 512 or parsed.scheme != "https" or not parsed.netloc or any(ch.isspace() for ch in text):
        raise AppError("LOGO_URL_INVALID", "Logo URL must be an https address.", 422)
    return text


def _normalize_favicon_url(raw: object, institute_id: uuid.UUID) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    if institute_logo_service.is_own_upload_url(institute_id, text, "favicon"):
        return text
    parsed = urlparse(text)
    if len(text) > 512 or parsed.scheme != "https" or not parsed.netloc or any(ch.isspace() for ch in text):
        raise AppError("FAVICON_URL_INVALID", "Favicon URL must be an https address.", 422)
    return text


def _normalize_site_text(raw: object, limit: int) -> str:
    return " ".join(str(raw or "").split())[:limit]


def _normalize_banner_url(raw: object, institute_id: uuid.UUID) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    if institute_logo_service.is_own_upload_url(institute_id, text, "banner"):
        return text
    # The banner is used as a CSS background, so quotes and parentheses stay forbidden.
    if (len(text) > 512 or any(ch.isspace() for ch in text) or any(ch in text for ch in "\"'()\\<>")
            or ".." in text):
        raise AppError(
            "BANNER_URL_INVALID",
            "Banner image must be an https address, an uploaded banner, or a site path like /gallery/photo.jpg.",
            422,
        )
    if text.startswith("/api/institute/banner/"):
        raise AppError(
            "BANNER_URL_INVALID",
            "Banner image must be an https address, an uploaded banner, or a site path like /gallery/photo.jpg.",
            422,
        )
    if text.startswith("/api/"):
        return text
    if text.startswith("/") and not text.startswith("//"):
        return text
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.netloc:
        raise AppError(
            "BANNER_URL_INVALID",
            "Banner image must be an https address, an uploaded banner, or a site path like /gallery/photo.jpg.",
            422,
        )
    return text


def _normalize_site_image_url(raw: object) -> str:
    """https, /api/ media, or same-origin public asset path (e.g. /interview-prep.jpg)."""
    text = str(raw or "").strip()
    if not text:
        return ""
    if any(ch.isspace() for ch in text) or len(text) > 512 or any(ch in text for ch in "\"'()\\<>"):
        raise AppError(
            "SITE_IMAGE_URL_INVALID",
            "Image must be an https, /api media, or site path like /photo.jpg.",
            422,
        )
    if text.startswith("/api/"):
        return text
    # Public Vite assets under frontend/public — single leading slash, no protocol-relative //.
    if text.startswith("/") and not text.startswith("//") and ".." not in text:
        return text
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.netloc:
        raise AppError(
            "SITE_IMAGE_URL_INVALID",
            "Image must be an https, /api media, or site path like /photo.jpg.",
            422,
        )
    return text


def _normalize_cta_url(raw: object) -> str:
    text = str(raw or "").strip()
    if not text or text in ("http://", "https://"):
        return ""
    if len(text) > 512 or any(ch.isspace() for ch in text):
        raise AppError(
            "CTA_URL_INVALID",
            "Button link must be an https address or an in-app path like /login, /register, or /contact.",
            422,
        )
    if text in SITE_CTA_PATHS:
        return text
    # Allow other safe same-site paths (/courses/slug, /blog/post, /#join, …).
    if text.startswith("/") and not text.startswith("//") and ".." not in text:
        return text
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.netloc:
        raise AppError(
            "CTA_URL_INVALID",
            "Button link must be an https address or an in-app path like /login, /register, or /contact.",
            422,
        )
    return text


def _normalize_smtp_host(raw: object) -> str:
    text = str(raw or "").strip().lower()
    if not text:
        return ""
    if len(text) > 255 or any(ch.isspace() for ch in text) or "@" in text or "/" in text:
        raise AppError("SMTP_HOST_INVALID", "Enter the mail server hostname, such as smtp.college.edu.in.", 422)
    return text


def _normalize_smtp_from(raw: object) -> str:
    text = str(raw or "").strip().lower()
    if not text:
        return ""
    if len(text) > 320 or SUPPORT_EMAIL_RE.match(text) is None:
        raise AppError("SMTP_FROM_INVALID", "Enter a valid From address for candidate emails.", 422)
    return text


def _normalize_support_email(raw: object) -> str:
    text = str(raw or "").strip().lower()
    if not text:
        return ""
    if len(text) > 320 or SUPPORT_EMAIL_RE.match(text) is None:
        raise AppError("SUPPORT_EMAIL_INVALID", "Enter a valid support email.", 422)
    return text


LOCAL_ONLY_SUFFIXES = (".test", ".localhost", ".local")


def _url(hostname: str | None) -> str | None:
    """https everywhere, except platform names in a local-only zone (applyxai.test), which have
    no certificate. That is the only place http is produced; production never reaches it."""
    text = str(hostname or "").strip().lower()
    if not text:
        return None
    from backend.app.services import domain_names

    zone = domain_names.PLATFORM_ZONE
    local = zone.endswith(LOCAL_ONLY_SUFFIXES) and (text == zone or text.endswith(f".{zone}"))
    return f"{'http' if local else 'https'}://{text}"


# Which address slot each registered domain type fills on the settings page.
_SLOT_BY_TYPE = {
    "platform_subdomain": "subdomain",
    "custom_subdomain": "custom_subdomain",
    "custom_apex": "custom_domain",
}


def _campus_slots(db: Session, institute: Institute) -> dict[str, tuple[str, InstituteDomain | None]]:
    """slot -> (hostname, registered row or None). A name typed into settings that has no row yet
    still fills its slot, as a request."""
    rows = db.scalars(
        select(InstituteDomain).where(
            InstituteDomain.institute_id == institute.id,
            InstituteDomain.released_at.is_(None),
            InstituteDomain.removed_at.is_(None),
        )
    ).all()
    chosen: dict[str, InstituteDomain] = {}
    for row in rows:
        key = row.domain_type.value
        current = chosen.get(key)
        if current is None or (row.is_primary, row.is_active) > (current.is_primary, current.is_active):
            chosen[key] = row
    slots: dict[str, tuple[str, InstituteDomain | None]] = {
        _SLOT_BY_TYPE[key]: (row.hostname, row) for key, row in chosen.items() if key in _SLOT_BY_TYPE
    }
    from backend.app.services.domain_names import normalize_hostname

    stored = institute.settings or {}
    for setting in ("custom_domain", "custom_subdomain"):
        requested = str(stored.get(setting) or "").strip()
        if not requested:
            continue
        try:
            parsed = normalize_hostname(requested)
        except AppError:
            continue
        slot = _SLOT_BY_TYPE.get(parsed.domain_type.value)
        if slot is not None and slot not in slots:
            slots[slot] = (parsed.hostname, None)
    return slots


def campus_links(db: Session, institute: Institute) -> dict:
    """The three white-label addresses. A missing hostname stays null."""
    slots = _campus_slots(db, institute)
    return {slot: _url(slots[slot][0]) if slot in slots else None
            for slot in ("subdomain", "custom_subdomain", "custom_domain")}


def _domain_status(row: InstituteDomain | None, institute: Institute) -> tuple[str, str]:
    """A short code plus the sentence the settings page shows beside the address."""
    if row is None:
        return "requested", "Requested. Save settings to register it"
    if row.suspended_at is not None or row.routing_status.value == "suspended":
        return "suspended", "Suspended"
    if row.is_active:
        if institute.status != InstituteStatus.ACTIVE:
            return "waiting_approval", "Waiting for campus approval"
        return "active", "Active"
    if row.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        return "pending", "Reserved. Not serving yet"
    verification = row.verification_status.value
    if verification in ("pending", "verification_pending", "expired", "failed", "revoked"):
        return "pending_verification", "Awaiting DNS verification"
    return "verified", "Verified. Waiting for routing and SSL"


def campus_domains(db: Session, institute: Institute) -> dict:
    """Subdomain, custom subdomain and custom domain with their state. A slot with no name is null,
    which the page shows as "Not added"."""
    slots = _campus_slots(db, institute)
    out: dict[str, dict | None] = {}
    for slot in ("subdomain", "custom_subdomain", "custom_domain"):
        if slot not in slots:
            out[slot] = None
            continue
        hostname, row = slots[slot]
        status, label = _domain_status(row, institute)
        out[slot] = {
            "hostname": hostname,
            "url": _url(hostname),
            "status": status,
            "status_label": label,
            "verification_status": row.verification_status.value if row else None,
            "routing_status": row.routing_status.value if row else None,
            "ssl_status": row.ssl_status.value if row else None,
            "is_active": bool(row.is_active) if row else False,
            "is_primary": bool(row.is_primary) if row else False,
        }
    return out


def white_label_of(institute: Institute | None, *, for_managed_student: bool = False) -> dict | None:
    """Public campus brand. Students and institute staff receive this on the session.

    Managed seat students always get an enabled brand (institute name + logo) so the
    candidate app is white-labelled automatically; institute staff still respect the
    white_label_enabled toggle.
    """
    if institute is None:
        return None
    settings = {**DEFAULT_SETTINGS, **(institute.settings or {})}
    enabled = bool(settings.get("white_label_enabled")) or for_managed_student
    stored_name = _normalize_brand_name(settings.get("brand_name"))
    logo = str(settings.get("logo_url") or "")
    return {
        "enabled": enabled,
        "brand_name": (stored_name or institute.name) if enabled else stored_name,
        "logo_url": logo,
        # Seat students always hide ApplyXAI chrome; staff keep their toggle.
        "hide_platform_name": True if for_managed_student else bool(settings.get("hide_platform_name")),
        "support_email": str(settings.get("support_email") or ""),
    }


def site_layout_of(institute: Institute | None) -> str:
    if institute is None:
        return "classic"
    layout = str((institute.settings or {}).get("site_layout") or "classic")
    return layout if layout in SITE_LAYOUTS else "classic"


def frontend_theme_of(institute: Institute | None) -> str | None:
    if institute is None:
        return None
    theme = str((institute.settings or {}).get("frontend_theme") or "ocean")
    return theme if theme in FRONTEND_THEMES else "ocean"


_ACCENT_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _normalize_frontend_accent(raw: object) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    if not _ACCENT_HEX.match(text):
        raise AppError("ACCENT_INVALID", "Custom colour must be a hex value like #2563eb.", 422)
    if len(text) == 4:
        text = f"#{text[1]*2}{text[2]*2}{text[3]*2}"
    return text.lower()


def frontend_accent_of(institute: Institute | None) -> str:
    if institute is None:
        return ""
    try:
        return _normalize_frontend_accent((institute.settings or {}).get("frontend_accent") or "")
    except AppError:
        return ""


def _normalize_custom_domain(raw: object) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    from backend.app.services.domain_names import normalize_hostname

    parsed = normalize_hostname(text)
    if parsed.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        raise AppError(
            "NOT_CUSTOM_DOMAIN",
            "Enter a domain your campus owns. ApplyXAI assigns platform subdomains.",
            422,
        )
    return parsed.hostname


def _normalize_custom_subdomain(raw: object) -> str:
    """A name under a domain the campus owns, such as students.college.edu.in."""
    text = str(raw or "").strip()
    if not text:
        return ""
    from backend.app.services.domain_names import normalize_hostname

    parsed = normalize_hostname(text)
    if parsed.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        raise AppError(
            "NOT_CUSTOM_DOMAIN",
            "Enter a subdomain of a domain your campus owns. ApplyXAI assigns platform subdomains.",
            422,
        )
    if parsed.domain_type != DomainType.CUSTOM_SUBDOMAIN:
        raise AppError(
            "NOT_CUSTOM_SUBDOMAIN",
            "A custom subdomain has a prefix, such as students.college.edu.in. Use Custom domain for college.edu.in.",
            422,
        )
    return parsed.hostname


def _request_custom_domain(db: Session, institute: Institute, actor: User, hostname: str) -> None:
    existing = db.scalar(
        select(InstituteDomain).where(
            InstituteDomain.hostname == hostname,
            InstituteDomain.released_at.is_(None),
        )
    )
    if existing is not None:
        if existing.institute_id != institute.id:
            raise AppError("HOSTNAME_RESERVED", "This hostname is already reserved.", 409)
        return
    from backend.app.services import domain_service

    domain_service.register_domain(db, actor, institute.id, hostname)


def save_settings(db: Session, institute: Institute, body: dict, actor: User | None = None) -> Institute:
    previous_domain = str((institute.settings or {}).get("custom_domain") or "")
    previous_subdomain = str((institute.settings or {}).get("custom_subdomain") or "")
    current = {**DEFAULT_SETTINGS, **(institute.settings or {})}
    if "timezone" in body and body["timezone"]:
        current["timezone"] = str(body["timezone"])[:64]
    for key in ("notify_invites", "notify_acceptances", "notify_low_seats"):
        if key in body:
            current[key] = bool(body[key])
    if "low_seat_threshold" in body:
        current["low_seat_threshold"] = max(1, min(50, int(body["low_seat_threshold"])))
    if "invite_expiry_days" in body:
        current["invite_expiry_days"] = max(1, min(30, int(body["invite_expiry_days"])))
    if "invite_note" in body:
        current["invite_note"] = str(body["invite_note"] or "")[:500]
    if "frontend_theme" in body and body["frontend_theme"]:
        theme = str(body["frontend_theme"])
        if theme not in FRONTEND_THEMES:
            raise AppError("THEME_UNKNOWN", "Choose one of the campus themes.", 422)
        current["frontend_theme"] = theme
    if "frontend_accent" in body:
        current["frontend_accent"] = _normalize_frontend_accent(body.get("frontend_accent"))
    if "site_layout" in body and body["site_layout"]:
        layout = str(body["site_layout"])
        if layout not in SITE_LAYOUTS:
            raise AppError("LAYOUT_UNKNOWN", "Choose one of the home page layouts.", 422)
        current["site_layout"] = layout
    if "custom_domain" in body:
        current["custom_domain"] = _normalize_custom_domain(body.get("custom_domain"))
    if "custom_subdomain" in body:
        current["custom_subdomain"] = _normalize_custom_subdomain(body.get("custom_subdomain"))
    if "white_label_enabled" in body:
        current["white_label_enabled"] = bool(body["white_label_enabled"])
    if "brand_name" in body:
        current["brand_name"] = _normalize_brand_name(body.get("brand_name"))
    if "logo_url" in body:
        previous_logo = str(current.get("logo_url") or "")
        current["logo_url"] = _normalize_logo_url(body.get("logo_url"), institute.id)
        if previous_logo and previous_logo != current["logo_url"] \
                and institute_logo_service.is_own_upload_url(institute.id, previous_logo) \
                and not institute_logo_service.is_own_upload_url(institute.id, current["logo_url"]):
            institute_logo_service.delete_logo(institute)
    if "favicon_url" in body:
        previous_favicon = str(current.get("favicon_url") or "")
        current["favicon_url"] = _normalize_favicon_url(body.get("favicon_url"), institute.id)
        if previous_favicon and previous_favicon != current["favicon_url"] \
                and institute_logo_service.is_own_upload_url(institute.id, previous_favicon, "favicon") \
                and not institute_logo_service.is_own_upload_url(institute.id, current["favicon_url"], "favicon"):
            institute_logo_service.delete_image(institute, "favicon")  # the uploaded file is no longer used
    if "site_seo_title" in body:
        current["site_seo_title"] = _normalize_site_text(body.get("site_seo_title"), SITE_SEO_TITLE_MAX)
    if "site_headline" in body:
        current["site_headline"] = _normalize_site_text(body.get("site_headline"), SITE_HEADLINE_MAX)
    if "site_tagline" in body:
        current["site_tagline"] = _normalize_site_text(body.get("site_tagline"), SITE_TAGLINE_MAX)
    if "site_cta_label" in body:
        current["site_cta_label"] = _normalize_site_text(body.get("site_cta_label"), SITE_CTA_LABEL_MAX)
    if "site_cta_url" in body:
        current["site_cta_url"] = _normalize_cta_url(body.get("site_cta_url"))
    for key, limit in SITE_PAGE_TEXT_LIMITS.items():
        if key in body:
            current[key] = _normalize_site_text(body.get(key), limit)
    if "site_contact_email" in body:
        current["site_contact_email"] = _normalize_support_email(body.get("site_contact_email"))
    if "site_contact_map_url" in body:
        current["site_contact_map_url"] = _normalize_cta_url(body.get("site_contact_map_url"))
    for n in (1, 2, 3):
        image_key = f"site_advantage_{n}_image"
        if image_key in body:
            current[image_key] = _normalize_site_image_url(body.get(image_key))
    if "site_sections_enabled" in body:
        from backend.app.core.campus_site_sections import normalize_sections_enabled
        current["site_sections_enabled"] = normalize_sections_enabled(body.get("site_sections_enabled"))
    if "site_section_layouts" in body:
        from backend.app.core.campus_site_sections import normalize_section_layouts
        current["site_section_layouts"] = normalize_section_layouts(body.get("site_section_layouts"))
    if "site_gallery_item_ids" in body:
        from backend.app.core.campus_site_sections import normalize_gallery_item_ids
        current["site_gallery_item_ids"] = normalize_gallery_item_ids(body.get("site_gallery_item_ids"))
    if "site_section_home_counts" in body:
        from backend.app.core.campus_site_sections import normalize_section_home_counts
        current["site_section_home_counts"] = normalize_section_home_counts(body.get("site_section_home_counts"))
    if "site_placements" in body:
        from backend.app.core.campus_site_sections import normalize_site_placements
        current["site_placements"] = normalize_site_placements(body.get("site_placements"))
    if "site_reviews" in body:
        from backend.app.core.campus_site_sections import normalize_site_reviews
        current["site_reviews"] = normalize_site_reviews(body.get("site_reviews"))
    if "site_features" in body:
        from backend.app.core.campus_site_sections import normalize_site_features
        current["site_features"] = normalize_site_features(body.get("site_features"))
    if "site_how_steps" in body:
        from backend.app.core.campus_site_sections import normalize_site_how_steps
        current["site_how_steps"] = normalize_site_how_steps(body.get("site_how_steps"))
    if "site_interview_mock_points" in body:
        from backend.app.core.campus_site_sections import normalize_interview_points
        current["site_interview_mock_points"] = normalize_interview_points(body.get("site_interview_mock_points"))
    if "site_interview_live_points" in body:
        from backend.app.core.campus_site_sections import normalize_interview_points
        current["site_interview_live_points"] = normalize_interview_points(body.get("site_interview_live_points"))
    if "site_interview_highlights" in body:
        from backend.app.core.campus_site_sections import normalize_site_interview_highlights
        current["site_interview_highlights"] = normalize_site_interview_highlights(body.get("site_interview_highlights"))
    if "site_interview_image" in body:
        current["site_interview_image"] = _normalize_site_image_url(body.get("site_interview_image"))
    if "site_about_image" in body:
        current["site_about_image"] = _normalize_site_image_url(body.get("site_about_image"))
    if "site_about_story_image" in body:
        current["site_about_story_image"] = _normalize_site_image_url(body.get("site_about_story_image"))
    if "site_about_cta_url" in body:
        current["site_about_cta_url"] = _normalize_cta_url(body.get("site_about_cta_url"))
    if "site_about_highlights" in body:
        from backend.app.core.campus_site_sections import normalize_about_highlights
        current["site_about_highlights"] = normalize_about_highlights(body.get("site_about_highlights"))
    if "site_about_stats" in body:
        from backend.app.core.campus_site_sections import normalize_about_stats
        current["site_about_stats"] = normalize_about_stats(body.get("site_about_stats"))
    if "site_topbar_enabled" in body:
        current["site_topbar_enabled"] = bool(body.get("site_topbar_enabled"))
    if "site_topbar_show_phone" in body:
        current["site_topbar_show_phone"] = bool(body.get("site_topbar_show_phone"))
    if "site_topbar_show_email" in body:
        current["site_topbar_show_email"] = bool(body.get("site_topbar_show_email"))
    if "site_topbar_show_hours" in body:
        current["site_topbar_show_hours"] = bool(body.get("site_topbar_show_hours"))
    if "site_topbar_show_social" in body:
        current["site_topbar_show_social"] = bool(body.get("site_topbar_show_social"))
    if "site_social_links" in body:
        from backend.app.core.campus_site_sections import normalize_site_social_links
        current["site_social_links"] = normalize_site_social_links(body.get("site_social_links"))
    if "site_menu" in body:
        from backend.app.core.campus_site_sections import normalize_site_menu
        current["site_menu"] = normalize_site_menu(body.get("site_menu"))
    if "social_apps" in body and isinstance(body.get("social_apps"), dict):
        from backend.app.services.platform_settings_service import encrypt_secret
        apps_in = dict(body.get("social_apps") or {})
        apps_out = dict(current.get("social_apps") or {}) if isinstance(current.get("social_apps"), dict) else {}
        for network, cfg in apps_in.items():
            if not isinstance(cfg, dict):
                continue
            key = str(network).strip().lower()[:40]
            prev = dict(apps_out.get(key) or {})
            next_cfg = {
                "client_id": str(cfg.get("client_id") if cfg.get("client_id") is not None else prev.get("client_id") or "")[:200],
                "redirect_uri": str(cfg.get("redirect_uri") if cfg.get("redirect_uri") is not None else prev.get("redirect_uri") or "")[:500],
            }
            secret = str(cfg.get("client_secret") or "").strip()
            if secret:
                next_cfg["client_secret_encrypted"] = encrypt_secret(secret)
            elif prev.get("client_secret_encrypted"):
                next_cfg["client_secret_encrypted"] = prev["client_secret_encrypted"]
            next_cfg["client_secret_configured"] = bool(next_cfg.get("client_secret_encrypted"))
            apps_out[key] = next_cfg
        current["social_apps"] = apps_out
    if "social_sandbox" in body:
        current["social_sandbox"] = bool(body.get("social_sandbox"))
    if "site_banner_url" in body:
        previous_banner = str(current.get("site_banner_url") or "")
        current["site_banner_url"] = _normalize_banner_url(body.get("site_banner_url"), institute.id)
        if previous_banner and previous_banner != current["site_banner_url"] \
                and institute_logo_service.is_own_upload_url(institute.id, previous_banner, "banner") \
                and not institute_logo_service.is_own_upload_url(institute.id, current["site_banner_url"], "banner"):
            institute_logo_service.delete_image(institute, "banner")
    if "hide_platform_name" in body:
        current["hide_platform_name"] = bool(body["hide_platform_name"])
    if "support_email" in body:
        current["support_email"] = _normalize_support_email(body.get("support_email"))
    if "smtp_enabled" in body:
        current["smtp_enabled"] = bool(body["smtp_enabled"])
    if "smtp_host" in body:
        current["smtp_host"] = _normalize_smtp_host(body.get("smtp_host"))
    if "smtp_port" in body and body["smtp_port"] is not None:
        current["smtp_port"] = max(1, min(65535, int(body["smtp_port"])))
    if "smtp_username" in body:
        current["smtp_username"] = str(body.get("smtp_username") or "").strip()[:320]
    if "smtp_from_address" in body:
        current["smtp_from_address"] = _normalize_smtp_from(body.get("smtp_from_address"))
    if body.get("smtp_password"):
        from backend.app.services.platform_settings_service import encrypt_secret

        current["smtp_password_encrypted"] = encrypt_secret(str(body["smtp_password"]))
    institute.settings = current
    db.flush()
    for requested, previous in ((current["custom_domain"], previous_domain),
                                (current["custom_subdomain"], previous_subdomain)):
        if actor is not None and requested and requested != previous:
            _request_custom_domain(db, institute, actor, requested)
    return institute


def placement_report(db: Session, institute: Institute) -> dict:
    """Placement pipeline for active campus students, from their applications.

    ApplyXAI tracks applications submitted on a student's behalf; it does not
    record employer offers or hires, so nothing here claims a student was
    placed. Every count comes from ``applications`` joined to ``jobs`` for
    students with an active assignment at this institute.
    """
    assignments = db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.status.in_((AssignmentStatus.ACTIVE, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE)),
            InstituteAssignment.student_user_id.is_not(None),
        ).order_by(InstituteAssignment.created_at.asc())
    ).all()
    # One row per student account, in assignment order.
    seen: set = set()
    unique_assignments = []
    for row in assignments:
        if row.student_user_id in seen:
            continue
        seen.add(row.student_user_id)
        unique_assignments.append(row)
    user_ids = [row.student_user_id for row in unique_assignments]
    activity = student_activity(db, institute.id)

    by_status = {s.value: 0 for s in ApplicationStatus}
    per_user: dict = {uid: {s.value: 0 for s in ApplicationStatus} for uid in user_ids}
    if user_ids:
        for user_id, status, n in db.execute(
            select(Application.user_id, Application.status, func.count())
            .where(Application.user_id.in_(user_ids))
            .group_by(Application.user_id, Application.status)
        ):
            key = status.value if hasattr(status, "value") else status
            by_status[key] = n
            per_user[user_id][key] = n

    # Auto-apply pipeline: queued/running are in-flight auto-applies, mail-apply is separate.
    try:
        from backend.app.models import ApplicationEmailLog as _MailLog
        mail_by_user = {}
        if user_ids:
            for uid, n in db.execute(select(_MailLog.candidate_user_id, func.count()).where(_MailLog.candidate_user_id.in_(user_ids), _MailLog.status.in_(("sent", "queued"))).group_by(_MailLog.candidate_user_id)).all():
                mail_by_user[uid] = n
    except Exception:
        mail_by_user = {}
    students = []
    for row in unique_assignments:
        counts = per_user.get(row.student_user_id, {})
        applied = counts.get(ApplicationStatus.APPLIED.value, 0) + counts.get(ApplicationStatus.QUEUED.value, 0) + counts.get(ApplicationStatus.RUNNING.value, 0) + mail_by_user.get(row.student_user_id, 0)
        failed = counts.get(ApplicationStatus.FAILED.value, 0)
        searched = sum(counts.values()) + mail_by_user.get(row.student_user_id, 0)
        out = assignment_out(row, db)
        students.append({
            "assignment_id": str(row.id),
            "student_user_id": str(row.student_user_id),
            "name": out.get("candidate_name") or row.candidate_email,
            "email": row.candidate_email,
            "searched": searched,
            "applied": applied,
            "failed": failed,
            "skipped": counts.get(ApplicationStatus.SKIPPED.value, 0),
            "external": counts.get(ApplicationStatus.EXTERNAL.value, 0),
            "success_rate": round(applied / (applied + failed), 4) if applied + failed else None,
        })
    students.sort(key=lambda s: (-s["applied"], -s["searched"], s["name"].lower()))

    top_companies = []
    if user_ids:
        for company, applied, distinct_students in db.execute(
            select(Job.company, func.count(), func.count(func.distinct(Application.user_id)))
            .join(Application, Application.job_id == Job.id)
            .where(
                Application.user_id.in_(user_ids),
                Application.status == ApplicationStatus.APPLIED,
                Job.company != "",
            )
            .group_by(Job.company)
            .order_by(func.count().desc(), Job.company.asc())
            .limit(10)
        ):
            top_companies.append({"company": company, "applied": applied, "students": distinct_students})

    recent_applications = []
    if user_ids:
        rows = db.execute(
            select(Application, Job)
            .join(Job, Job.id == Application.job_id)
            .where(Application.user_id.in_(user_ids))
            .order_by(Application.updated_at.desc(), Application.id.desc())
            .limit(10)
        ).all()
        names = {row.student_user_id: assignment_out(row, db).get("candidate_name") or row.candidate_email
                 for row in unique_assignments}
        emails = {row.student_user_id: row.candidate_email for row in unique_assignments}
        for application, job in rows:
            recent_applications.append({
                "id": str(application.id),
                "student_name": names.get(application.user_id) or "",
                "student_email": emails.get(application.user_id) or "",
                "job_title": job.title,
                "company": job.company,
                "status": application.status.value if hasattr(application.status, "value") else application.status,
                "applied_at": _iso(application.applied_at),
                "updated_at": _iso(application.updated_at),
            })

    applied = by_status[ApplicationStatus.APPLIED.value] + by_status.get("queued", 0) + by_status.get("running", 0) + sum(mail_by_user.values())
    return {
        "students": len(unique_assignments),
        "students_with_applications": sum(1 for s in students if s["searched"] > 0),
        "students_applied": sum(1 for s in students if s["applied"] > 0),
        "applications_by_status": by_status,
        "searched": activity["searched"],
        "applied": applied,
        "failed": by_status[ApplicationStatus.FAILED.value],
        "skipped": by_status[ApplicationStatus.SKIPPED.value],
        "success_rate": activity["success_rate"],
        "average_applications_per_student": round(applied / len(unique_assignments), 2) if unique_assignments else 0,
        "daily": activity["daily"],
        "top_companies": top_companies,
        "per_student": students,
        "recent_applications": recent_applications,
    }


def reports(db: Session, institute: Institute) -> dict:
    by_status = {s.value: 0 for s in AssignmentStatus}
    for status, n in db.execute(
        select(InstituteAssignment.status, func.count()).where(InstituteAssignment.institute_id == institute.id)
        .group_by(InstituteAssignment.status)
    ):
        by_status[status.value if hasattr(status, "value") else status] = n
    return {
        "seats": seat_counts(db, institute.id),
        "assignments_by_status": by_status,
        "placement": placement_report(db, institute),
    }


_ENQUIRY_STOPWORDS = frozenset({
    "a", "an", "and", "for", "in", "of", "on", "or", "the", "to", "with", "year", "years",
    "job", "jobs", "role", "roles", "profile", "opening", "openings", "candidate", "student",
})


def _enquiry_tokens(query: str) -> list[str]:
    raw = re.findall(r"[A-Za-z0-9+#.]{2,}", (query or "").lower())
    tokens = [t for t in raw if t not in _ENQUIRY_STOPWORDS]
    # Keep order, drop duplicates.
    seen: set[str] = set()
    out: list[str] = []
    for token in tokens:
        if token not in seen:
            seen.add(token)
            out.append(token)
    return out[:12]


def _institute_student_ids(db: Session, institute: Institute) -> list:
    """All campus students who ever had an assignment (including released)."""
    rows = db.scalars(
        select(InstituteAssignment.student_user_id).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.student_user_id.is_not(None),
        )
    ).all()
    seen: set = set()
    out = []
    for uid in rows:
        if uid in seen:
            continue
        seen.add(uid)
        out.append(uid)
    return out


def _salary_package(amount: int | None, currency: str) -> dict | None:
    if amount is None or amount <= 0:
        return None
    cur = (currency or "INR").upper() or "INR"
    # Job salaries are stored as whole currency units (not paise/cents).
    label = f"{cur} {amount:,}"
    if cur == "INR" and amount >= 100_000:
        lpa = amount / 100_000
        label = f"₹{lpa:.1f} LPA".replace(".0 LPA", " LPA")
    return {"amount": amount, "currency": cur, "label": label}


def enquiry_market_search(db: Session, institute: Institute, query: str) -> dict:
    """Campus enquiry helper: market signal from past student job searches/applications.

    Institutes type a profile like \"java fresher 2026\" and see how many matching jobs
    campus students already found, how many applications went out, top companies, and
    the highest package seen on those roles. This is historical campus data — not a live board scrape.
    """
    q = (query or "").strip()
    if len(q) < 2:
        raise AppError("VALIDATION", "Enter a role or skill to search, for example “Java fresher 2026”.", 422)
    if len(q) > 160:
        raise AppError("VALIDATION", "Keep the enquiry under 160 characters.", 422)
    tokens = _enquiry_tokens(q)
    if not tokens:
        raise AppError("VALIDATION", "Enter a clearer role or skill to search.", 422)

    user_ids = _institute_student_ids(db, institute)
    empty = {
        "query": q,
        "tokens": tokens,
        "students_searched": len(user_ids),
        "jobs_available": 0,
        "applications_submitted": 0,
        "students_applied": 0,
        "max_package": None,
        "salary_samples": 0,
        "top_companies": [],
        "top_titles": [],
        "sample_jobs": [],
        "recorded_placements": [],
        "note": "No campus students yet. Add students and run job searches to build this market view.",
    }
    if not user_ids:
        return empty

    # Jobs campus students already touched (applications or match scores).
    app_job_ids = {
        jid for (jid,) in db.execute(
            select(Application.job_id).where(Application.user_id.in_(user_ids)).distinct()
        ).all()
    }
    match_job_ids = {
        jid for (jid,) in db.execute(
            select(JobMatch.job_id).where(JobMatch.user_id.in_(user_ids)).distinct()
        ).all()
    }
    known_ids = app_job_ids | match_job_ids
    if not known_ids:
        return {
            **empty,
            "note": "Campus students have not searched or applied yet. Run searches first, then try this enquiry again.",
        }

    token_filters = []
    for t in tokens:
        like = f"%{t}%"
        token_filters.append(
            or_(
                Job.title.ilike(like),
                Job.company.ilike(like),
                Job.description.ilike(like),
                cast(Job.required_skills, String).ilike(like),
            )
        )
    matched_jobs = db.scalars(
        select(Job).where(Job.id.in_(known_ids), or_(*token_filters)).order_by(Job.updated_at.desc()).limit(300)
    ).all()
    matched_ids = [job.id for job in matched_jobs]

    applications_submitted = 0
    students_applied = 0
    if matched_ids:
        applications_submitted = db.scalar(
            select(func.count()).select_from(Application).where(
                Application.user_id.in_(user_ids),
                Application.job_id.in_(matched_ids),
                Application.status == ApplicationStatus.APPLIED,
            )
        ) or 0
        students_applied = db.scalar(
            select(func.count(func.distinct(Application.user_id))).where(
                Application.user_id.in_(user_ids),
                Application.job_id.in_(matched_ids),
                Application.status == ApplicationStatus.APPLIED,
            )
        ) or 0

    company_counts: dict[str, dict] = {}
    title_counts: dict[str, int] = {}
    max_package = None
    salary_samples = 0
    for job in matched_jobs:
        company = (job.company or "").strip() or "Unknown company"
        bucket = company_counts.setdefault(company, {"company": company, "jobs": 0, "applied": 0})
        bucket["jobs"] += 1
        title = (job.title or "").strip()
        if title:
            title_counts[title] = title_counts.get(title, 0) + 1
        pkg = _salary_package(job.salary_max or job.salary_min, job.salary_currency or "INR")
        if pkg:
            salary_samples += 1
            if max_package is None or pkg["amount"] > max_package["amount"]:
                max_package = pkg

    applied_by_company = {}
    if matched_ids:
        for company, n in db.execute(
            select(Job.company, func.count())
            .join(Application, Application.job_id == Job.id)
            .where(
                Application.user_id.in_(user_ids),
                Application.job_id.in_(matched_ids),
                Application.status == ApplicationStatus.APPLIED,
                Job.company != "",
            )
            .group_by(Job.company)
        ).all():
            applied_by_company[(company or "").strip()] = n
    for company, bucket in company_counts.items():
        bucket["applied"] = applied_by_company.get(company, 0)

    top_companies = sorted(company_counts.values(), key=lambda row: (-row["jobs"], -row["applied"], row["company"].lower()))[:8]
    top_titles = [
        {"title": title, "jobs": count}
        for title, count in sorted(title_counts.items(), key=lambda item: (-item[1], item[0].lower()))[:8]
    ]

    # Per matched job: how many campus applications / discoveries.
    app_stats = {}
    if matched_ids:
        for jid, touched, applied in db.execute(
            select(
                Application.job_id,
                func.count(),
                func.coalesce(func.sum(case((Application.status == ApplicationStatus.APPLIED, 1), else_=0)), 0),
            )
            .where(Application.user_id.in_(user_ids), Application.job_id.in_(matched_ids))
            .group_by(Application.job_id)
        ).all():
            app_stats[jid] = {"touched": touched, "applied": applied}

    sample_jobs = []
    for job in matched_jobs[:12]:
        stats = app_stats.get(job.id, {"touched": 0, "applied": 0})
        pkg = _salary_package(job.salary_max or job.salary_min, job.salary_currency or "INR")
        sample_jobs.append({
            "id": str(job.id),
            "title": job.title,
            "company": job.company or "",
            "platform": job.platform or "",
            "location": ", ".join(part for part in (job.city, job.country, job.location) if part) or "",
            "package": pkg,
            "students_touched": int(stats["touched"] or 0),
            "applications_submitted": int(stats["applied"] or 0),
        })

    settings = institute.settings if isinstance(institute.settings, dict) else {}
    recorded = []
    hay = " ".join(tokens)
    for index in (1, 2, 3):
        role = str(settings.get(f"site_placement_{index}_role") or "").strip()
        company = str(settings.get(f"site_placement_{index}_company") or "").strip()
        student = str(settings.get(f"site_placement_{index}_student") or "").strip()
        year = str(settings.get(f"site_placement_{index}_year") or "").strip()
        if not (role or company):
            continue
        blob = f"{role} {company} {student} {year}".lower()
        if any(token in blob for token in tokens) or not hay:
            recorded.append({"role": role, "company": company, "student": student, "year": year})

    note = (
        "Figures come from jobs campus students already searched or applied to. "
        "They are not a live scrape of every board."
    )
    if not matched_jobs:
        note = (
            f"No past campus jobs matched “{q}”. Try a broader skill or title, "
            "or run more student job searches first."
        )

    return {
        "query": q,
        "tokens": tokens,
        "students_searched": len(user_ids),
        "jobs_available": len(matched_jobs),
        "applications_submitted": applications_submitted,
        "students_applied": students_applied,
        "max_package": max_package,
        "salary_samples": salary_samples,
        "top_companies": top_companies,
        "top_titles": top_titles,
        "sample_jobs": sample_jobs,
        "recorded_placements": recorded,
        "note": note,
    }


def grant_plan(db: Session, institute: Institute, plan_code: str, months: int) -> Subscription:
    from backend.app.core.campus_modules import is_campus_saas_plan

    plan = billing_service.get_plan(db, plan_code)
    if getattr(plan, "kind", PlanKind.PERSONAL) != PlanKind.INSTITUTE and PLAN_LIMITS.get(plan.code, {}).get("kind") != "institute":
        raise AppError("NOT_INSTITUTE_PLAN", "Choose a campus seat plan.", 422)
    now = _now()
    for old in db.scalars(select(Subscription).where(
        Subscription.institute_id == institute.id,
        Subscription.status.in_(billing_service.ENTITLED),
    )).all():
        # Only end overlapping SaaS (or all institute) entitlements of the same family.
        old_plan = old.plan
        if is_campus_saas_plan(plan.code):
            if old_plan and is_campus_saas_plan(old_plan.code):
                old.status, old.current_period_end = SubscriptionStatus.CANCELLED, now
        else:
            old.status, old.current_period_end = SubscriptionStatus.CANCELLED, now
    admin_user_id = institute.claimed_by_user_id
    if admin_user_id is None:
        member = db.scalar(select(InstituteMember).where(InstituteMember.institute_id == institute.id)
                           .order_by(InstituteMember.created_at.asc()))
        admin_user_id = member.user_id if member else None
    if admin_user_id is None:
        raise AppError("NO_ADMIN", "This institute has no admin user.", 400)
    # Campus SaaS is yearly: months=12 → 365 days.
    if is_campus_saas_plan(plan.code):
        period = timedelta(days=365) if months >= 12 else timedelta(days=max(1, 30 * months))
    else:
        period = timedelta(days=30 * months)
    sub = Subscription(
        user_id=admin_user_id,
        institute_id=institute.id,
        plan_id=plan.id,
        plan=plan,
        status=SubscriptionStatus.ACTIVE,
        provider="admin",
        current_period_start=now,
        current_period_end=now + period,
        cancel_at_period_end=True,
    )
    db.add(sub)
    db.flush()
    if not is_campus_saas_plan(plan.code):
        ensure_seats_for_subscription(db, sub)
    return sub


def list_institutes(db: Session, params: PageParams, q: str | None = None, status: InstituteStatus | None = None) -> dict:
    stmt = select(Institute).order_by(Institute.created_at.desc())
    if status is not None:
        stmt = stmt.where(Institute.status == status)
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Institute.name).like(like), func.lower(Institute.email).like(like)))
    rows, total = paginate(db, stmt, params)
    return page_response([institute_out(db, r) for r in rows], total, params)


def get_institute(db: Session, institute_id: uuid.UUID) -> Institute:
    institute = db.get(Institute, institute_id)
    if institute is None:
        raise AppError("NOT_FOUND", "Institute not found.", 404)
    return institute


def admin_user(db: Session, institute: Institute) -> User | None:
    if institute.claimed_by_user_id:
        return db.get(User, institute.claimed_by_user_id)
    member = db.scalar(select(InstituteMember).where(
        InstituteMember.institute_id == institute.id, InstituteMember.role == InstituteMemberRole.ADMIN,
    ).order_by(InstituteMember.created_at.asc()))
    return db.get(User, member.user_id) if member else None


def _safe_public_logo(raw: object) -> str:
    logo = str(raw or "").strip()
    if logo.startswith("/api/institute/logo/") or logo.startswith("https://"):
        return logo
    return ""


def campus_login_brand(institute: Institute | None) -> dict | None:
    """Training-center identity for candidate login: name, logo, theme, hide ApplyXAI chrome."""
    if institute is None or institute.status == InstituteStatus.CLOSED:
        return None
    brand = white_label_of(institute, for_managed_student=True) or {}
    stored = {**DEFAULT_SETTINGS, **(institute.settings or {})}
    logo = _safe_public_logo(brand.get("logo_url") or stored.get("logo_url"))
    name = str(brand.get("brand_name") or institute.name or "").strip() or institute.name
    return {
        "display_name": name,
        "logo_url": logo,
        "theme": frontend_theme_of(institute) or "ocean",
        "theme_accent": frontend_accent_of(institute),
        "support_email": str(brand.get("support_email") or "").strip(),
        "hide_platform_name": True,
        "institute_type": institute.institute_type or "",
    }


def campus_login_brand_for_email(db: Session, raw_email: str) -> dict | None:
    """Public login brand when the email belongs to an open campus seat. None when unknown."""
    from backend.app.services.auth_service import normalize_email

    email = normalize_email(raw_email or "")
    if not email or "@" not in email:
        return None
    assignment = db.scalar(
        select(InstituteAssignment)
        .where(
            InstituteAssignment.candidate_email == email,
            InstituteAssignment.status.in_((*OPEN_ASSIGNMENT_STATUSES, AssignmentStatus.SUSPENDED)),
        )
        .order_by(InstituteAssignment.created_at.desc())
    )
    if assignment is None:
        return None
    institute = db.get(Institute, assignment.institute_id)
    brand = campus_login_brand(institute)
    if brand is None:
        return None
    hostname = ""
    if institute is not None:
        for slot in campus_domains(db, institute).values():
            if isinstance(slot, dict) and slot.get("hostname"):
                hostname = str(slot["hostname"])
                break
    brand["hostname"] = hostname
    return brand


def _public_campus_locations(
    db: Session,
    institute: Institute,
    *,
    contact_address: str = "",
    contact_phone: str = "",
) -> list[dict]:
    """Active campus branches for the public site. Falls back to contact address when none exist."""
    from backend.app.models.campus_os import InstituteLocation

    rows = db.scalars(
        select(InstituteLocation)
        .where(
            InstituteLocation.institute_id == institute.id,
            InstituteLocation.status == "active",
        )
        .order_by(InstituteLocation.is_primary.desc(), InstituteLocation.name)
    ).all()
    items = [
        {
            "id": str(row.id),
            "name": (row.name or "").strip(),
            "address_line": (row.address_line or "").strip(),
            "city": (row.city or "").strip(),
            "state": (row.state or "").strip(),
            "postal_code": (row.postal_code or "").strip(),
            "phone": (row.phone or "").strip(),
            "is_primary": bool(row.is_primary),
        }
        for row in rows
    ]
    if items:
        return items
    if not contact_address and not contact_phone:
        return []
    return [
        {
            "id": "contact",
            "name": "Campus office",
            "address_line": contact_address,
            "city": "",
            "state": "",
            "postal_code": "",
            "phone": contact_phone,
            "is_primary": True,
        }
    ]


def institute_for_public_host(db: Session, raw_host: str) -> tuple[Institute, object]:
    """Resolve the campus institute + hostname resolution for a public host."""
    from backend.app.core.config import settings as app_settings
    from backend.app.services.hostname_resolver import (
        DATABASE_FAILURE,
        INSTITUTE_INACTIVE,
        NOT_SERVING,
        SERVING,
        UNVERIFIED,
        resolve_hostname,
    )

    resolution = resolve_hostname(db, raw_host or "", app_settings)
    if resolution.outcome == DATABASE_FAILURE:
        raise AppError("UNAVAILABLE", "This campus site is temporarily unavailable.", 503)
    visible = {SERVING, NOT_SERVING, UNVERIFIED, INSTITUTE_INACTIVE}
    if resolution.outcome not in visible or not resolution.institute_id:
        raise AppError("NOT_FOUND", "This address is not a campus.", 404)
    institute = db.get(Institute, uuid.UUID(resolution.institute_id))
    if institute is None or institute.status == InstituteStatus.CLOSED:
        raise AppError("NOT_FOUND", "This address is not a campus.", 404)
    return institute, resolution


def public_campus(db: Session, raw_host: str) -> dict:
    """Brochure for the institute on this hostname. No seats, billing, or settings blob."""
    institute, resolution = institute_for_public_host(db, raw_host)
    brand = white_label_of(institute) or {}
    enabled = bool(brand.get("enabled"))
    brand_name = str(brand.get("brand_name") or "").strip()
    # Campus hosts always show the training-center logo when one is configured.
    login = campus_login_brand(institute) or {}
    logo = _safe_public_logo(brand.get("logo_url")) or str(login.get("logo_url") or "")
    stored = {**DEFAULT_SETTINGS, **(institute.settings or {})}
    favicon = str(stored.get("favicon_url") or "").strip()
    if not (favicon.startswith("/api/institute/favicon/") or favicon.startswith("https://")):
        favicon = ""
    banner = str(stored.get("site_banner_url") or "").strip()
    banner_ok = (
        banner.startswith("/api/institute/banner/")
        or banner.startswith("https://")
        or banner.startswith("/api/")
        or (banner.startswith("/") and not banner.startswith("//") and ".." not in banner)
    )
    if (not banner_ok or any(ch.isspace() for ch in banner) or any(ch in banner for ch in "\"'()\\<>")):
        banner = ""
    cta_label = str(stored.get("site_cta_label") or "").strip()
    cta_url = str(stored.get("site_cta_url") or "").strip()
    from backend.app.core.campus_site_sections import (
        normalize_gallery_item_ids,
        normalize_interview_points,
        normalize_section_home_counts,
        normalize_section_layouts,
        normalize_sections_enabled,
        normalize_site_features,
        normalize_site_how_steps,
        normalize_site_interview_highlights,
        normalize_about_highlights,
        normalize_about_stats,
        normalize_site_menu,
        normalize_site_social_links,
        normalize_site_placements,
        normalize_site_reviews,
    )
    home_counts = normalize_section_home_counts(stored.get("site_section_home_counts"))
    about_image = str(stored.get("site_about_image") or "").strip()
    if not (about_image.startswith("/api/") or about_image.startswith("https://") or about_image.startswith("/")):
        about_image = ""
    about_story_image = str(stored.get("site_about_story_image") or "").strip()
    if not (
        about_story_image.startswith("/api/")
        or about_story_image.startswith("https://")
        or about_story_image.startswith("/")
    ):
        about_story_image = ""
    filled_features = normalize_site_features(stored.get("site_features"), legacy_stored=stored)
    filled_how_steps = normalize_site_how_steps(stored.get("site_how_steps"), legacy_stored=stored)
    interview_image = str(stored.get("site_interview_image") or "").strip()
    if not (
        interview_image.startswith("/api/")
        or interview_image.startswith("https://")
        or (interview_image.startswith("/") and not interview_image.startswith("//") and ".." not in interview_image)
    ):
        interview_image = ""
    interview_mock_points = normalize_interview_points(stored.get("site_interview_mock_points"))
    interview_live_points = normalize_interview_points(stored.get("site_interview_live_points"))
    interview_highlights = normalize_site_interview_highlights(
        stored.get("site_interview_highlights"), legacy_stored=stored,
    )
    advantages = [
        {
            "title": str(stored.get(f"site_advantage_{n}_title") or "").strip(),
            "body": str(stored.get(f"site_advantage_{n}_body") or "").strip(),
            "image": str(stored.get(f"site_advantage_{n}_image") or "").strip(),
        }
        for n in (1, 2, 3)
    ]
    filled_placements = normalize_site_placements(stored.get("site_placements"), legacy_stored=stored)
    filled_reviews = normalize_site_reviews(stored.get("site_reviews"), legacy_stored=stored)
    steps = [str(stored.get(f"site_step_{n}") or "").strip() for n in (1, 2, 3)]
    filled_advantages = [row for row in advantages if row["title"] or row["body"]]
    filled_steps = [step for step in steps if step]
    from backend.app.services import campus_entitlements_service as campus_entitlements
    ent = campus_entitlements.entitlements_payload(db, institute)
    premium = int(ent.get("institute_tier_rank") or 0) >= 1
    return {
        "seo_title": str(stored.get("site_seo_title") or "").strip(),
        "headline": str(stored.get("site_headline") or "").strip(),
        "tagline": str(stored.get("site_tagline") or "").strip(),
        "banner_url": banner,
        "cta_label": cta_label,
        "cta_url": cta_url if cta_label else "",
        "premium": premium,
        "courses_title": str(stored.get("site_courses_title") or stored.get("site_highlights_title") or "").strip(),
        "courses_intro": str(stored.get("site_courses_intro") or "").strip(),
        "gallery_title": str(stored.get("site_gallery_title") or "").strip(),
        "gallery_intro": str(stored.get("site_gallery_intro") or "").strip(),
        "gallery_item_ids": normalize_gallery_item_ids(stored.get("site_gallery_item_ids")),
        "sections_enabled": normalize_sections_enabled(stored.get("site_sections_enabled")),
        "section_layouts": normalize_section_layouts(stored.get("site_section_layouts")),
        "section_home_counts": home_counts,
        "features_title": str(stored.get("site_features_title") or "").strip(),
        "features_eyebrow": str(stored.get("site_features_eyebrow") or "").strip(),
        "features_body": str(stored.get("site_features_body") or "").strip(),
        "features": filled_features,
        "how_title": str(stored.get("site_how_title") or "").strip(),
        "how_eyebrow": str(stored.get("site_how_eyebrow") or "").strip(),
        "how_body": str(stored.get("site_how_body") or "").strip(),
        "how_steps": filled_how_steps,
        "interview_title": str(stored.get("site_interview_title") or "").strip(),
        "interview_eyebrow": str(stored.get("site_interview_eyebrow") or "").strip(),
        "interview_body": str(stored.get("site_interview_body") or "").strip(),
        "interview_image": interview_image,
        "interview_visual_label": str(stored.get("site_interview_visual_label") or "").strip(),
        "interview_mock_title": str(stored.get("site_interview_mock_title") or "").strip(),
        "interview_mock_body": str(stored.get("site_interview_mock_body") or "").strip(),
        "interview_mock_points": interview_mock_points,
        "interview_live_title": str(stored.get("site_interview_live_title") or "").strip(),
        "interview_live_body": str(stored.get("site_interview_live_body") or "").strip(),
        "interview_live_points": interview_live_points,
        "interview_highlights": interview_highlights,
        "highlights_title": str(stored.get("site_highlights_title") or "").strip(),
        "highlights": [
            {"title": str(stored.get(f"site_highlight_{n}_title") or "").strip(),
             "body": str(stored.get(f"site_highlight_{n}_body") or "").strip()}
            for n in (1, 2, 3)
        ],
        "advantages_title": str(stored.get("site_advantages_title") or "").strip(),
        "advantages_body": str(stored.get("site_advantages_body") or "").strip(),
        "advantages": filled_advantages,
        "placements_title": str(stored.get("site_placements_title") or "").strip(),
        "placements": filled_placements,
        "placements_intro": str(stored.get("site_placements_intro") or "").strip(),
        "reviews_title": str(stored.get("site_reviews_title") or "").strip(),
        "reviews": filled_reviews,
        "reviews_intro": str(stored.get("site_reviews_intro") or "").strip(),
        "steps_title": str(stored.get("site_steps_title") or "").strip(),
        "steps": filled_steps[: home_counts.get("join", 3)],
        "contact_title": str(stored.get("site_contact_title") or "").strip(),
        "contact_note": str(stored.get("site_contact_note") or "").strip(),
        "contact_email": str(stored.get("site_contact_email") or "").strip()
            or str(brand.get("support_email") or login.get("support_email") or "").strip(),
        "contact_phone": str(stored.get("site_contact_phone") or "").strip() or (institute.phone or "").strip(),
        "contact_address": str(stored.get("site_contact_address") or "").strip(),
        "contact_hours": str(stored.get("site_contact_hours") or "").strip(),
        "contact_cta_label": str(stored.get("site_contact_cta_label") or "").strip(),
        "contact_map_url": str(stored.get("site_contact_map_url") or "").strip(),
        "locations": _public_campus_locations(
            db,
            institute,
            contact_address=str(stored.get("site_contact_address") or "").strip(),
            contact_phone=str(stored.get("site_contact_phone") or "").strip() or (institute.phone or "").strip(),
        ),
        "copyright": str(stored.get("site_copyright") or "").strip(),
        "about_title": str(stored.get("site_about_title") or "").strip(),
        "about_eyebrow": str(stored.get("site_about_eyebrow") or "").strip(),
        "about_body": str(stored.get("site_about_body") or "").strip(),
        "about_mission": str(stored.get("site_about_mission") or "").strip(),
        "about_vision": str(stored.get("site_about_vision") or "").strip(),
        "about_image": about_image,
        "about_highlights_title": str(stored.get("site_about_highlights_title") or "").strip(),
        "about_highlights": normalize_about_highlights(stored.get("site_about_highlights")),
        "about_stats": normalize_about_stats(stored.get("site_about_stats")),
        "about_story_title": str(stored.get("site_about_story_title") or "").strip(),
        "about_story_body": str(stored.get("site_about_story_body") or "").strip(),
        "about_story_image": about_story_image,
        "about_cta_label": str(stored.get("site_about_cta_label") or "").strip(),
        "about_cta_url": str(stored.get("site_about_cta_url") or "").strip(),
        "about_cta_body": str(stored.get("site_about_cta_body") or "").strip(),
        "topbar_enabled": bool(stored.get("site_topbar_enabled", True)),
        "topbar_note": str(stored.get("site_topbar_note") or "").strip(),
        "topbar_show_phone": bool(stored.get("site_topbar_show_phone", True)),
        "topbar_show_email": bool(stored.get("site_topbar_show_email", True)),
        "topbar_show_hours": bool(stored.get("site_topbar_show_hours", True)),
        "topbar_show_social": bool(stored.get("site_topbar_show_social", True)),
        "social_links": normalize_site_social_links(stored.get("site_social_links")),
        "menu": normalize_site_menu(stored.get("site_menu")),
        "name": institute.name,
        "display_name": brand_name if enabled and brand_name else institute.name,
        "institute_type": institute.institute_type,
        "status": institute.status.value,
        "hostname": resolution.hostname or "",
        "theme": frontend_theme_of(institute) or "ocean",
        "theme_accent": frontend_accent_of(institute),
        "layout": site_layout_of(institute),
        "logo_url": logo,
        "favicon_url": favicon,
        "support_email": str(brand.get("support_email") or login.get("support_email") or "").strip(),
        "phone": (institute.phone or "").strip(),
        "hide_platform_name": True if login else bool(brand.get("hide_platform_name")),
        "setup_pending": institute.status == InstituteStatus.PENDING,
        "suspended": institute.status == InstituteStatus.SUSPENDED,
        "login_brand": login,
    }


_CAMPUS_LOGIN_STATUSES = (
    AssignmentStatus.INVITED, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE,
    AssignmentStatus.ACTIVE, AssignmentStatus.SUSPENDED,
)


def campus_login_guard(db: Session, raw_host: str, user: User) -> None:
    """On a campus address, only that campus's staff, students and invited emails may sign in.

    The platform site and unknown hosts are not restricted here. Platform admins can always sign in.
    """
    from backend.app.core.config import settings as app_settings
    from backend.app.services.hostname_resolver import (
        INSTITUTE_INACTIVE, NOT_SERVING, SERVING, UNVERIFIED, resolve_hostname,
    )

    resolution = resolve_hostname(db, raw_host or "", app_settings)
    if resolution.outcome not in {SERVING, NOT_SERVING, UNVERIFIED, INSTITUTE_INACTIVE} or not resolution.institute_id:
        return
    if user.is_admin:
        return
    institute_id = uuid.UUID(resolution.institute_id)
    institute = db.get(Institute, institute_id)
    if institute is None:
        return
    if institute.claimed_by_user_id == user.id:
        return
    member = db.scalar(select(InstituteMember.id).where(
        InstituteMember.institute_id == institute_id,
        InstituteMember.user_id == user.id,
        InstituteMember.status == "active",
    ))
    if member is not None:
        return
    assignment = db.scalar(select(InstituteAssignment.id).where(
        InstituteAssignment.institute_id == institute_id,
        InstituteAssignment.status.in_(_CAMPUS_LOGIN_STATUSES),
        or_(InstituteAssignment.student_user_id == user.id,
            func.lower(InstituteAssignment.candidate_email) == (user.email or "").strip().lower()),
    ))
    if assignment is not None:
        return
    raise AppError(
        "CAMPUS_ACCESS_DENIED",
        f"This account is not part of {institute.name}. Ask the campus for an invitation, "
        "or sign in on the main ApplyXAI site.",
        403,
    )


def active_assignment_for_user(db: Session, user_id: uuid.UUID) -> InstituteAssignment | None:
    now = _now()
    return db.scalar(
        select(InstituteAssignment)
        .join(InstituteSeat, InstituteSeat.id == InstituteAssignment.seat_id)
        .join(Subscription, Subscription.id == InstituteSeat.subscription_id)
        .where(
            InstituteAssignment.student_user_id == user_id,
            InstituteAssignment.status == AssignmentStatus.ACTIVE,
            InstituteSeat.status == SeatStatus.ASSIGNED,
            Subscription.status.in_(billing_service.ENTITLED),
            or_(Subscription.current_period_end.is_(None), Subscription.current_period_end > now),
        )
        .order_by(InstituteAssignment.accepted_at.desc())
    )


def _payment_ids(institute_id: uuid.UUID):
    return (select(Payment.id).join(Subscription, Payment.subscription_id == Subscription.id)
            .where(Subscription.institute_id == institute_id))


def list_payments(db: Session, institute: Institute, params) -> dict:
    from backend.app.core.pagination import paginate, page_response
    from backend.app.services import billing_service

    stmt = (select(Payment).join(Subscription, Payment.subscription_id == Subscription.id)
            .where(Subscription.institute_id == institute.id).order_by(Payment.created_at.desc(), Payment.id))
    rows, total = paginate(db, stmt, params)
    return page_response([billing_service.payment_out(p) for p in rows], total, params)


def list_invoices(db: Session, institute: Institute, params) -> dict:
    from backend.app.core.pagination import paginate, page_response
    from backend.app.models import TaxInvoice
    from backend.app.services import gst_service

    stmt = (select(TaxInvoice).where(TaxInvoice.payment_id.in_(_payment_ids(institute.id)))
            .order_by(TaxInvoice.created_at.desc()))
    rows, total = paginate(db, stmt, params)
    return page_response([gst_service.tax_invoice_out(r) for r in rows], total, params)


def get_invoice(db: Session, institute: Institute, invoice_id: uuid.UUID):
    from backend.app.models import TaxInvoice

    row = db.scalar(select(TaxInvoice).where(TaxInvoice.id == invoice_id, TaxInvoice.payment_id.in_(_payment_ids(institute.id))))
    if row is None:
        raise AppError("NOT_FOUND", "Invoice not found.", 404)
    return row


_CONTACT_STATUSES = ("new", "read", "archived")
_PHONE_RE = re.compile(r"^[\d\s+\-().]{7,40}$")


def contact_request_out(row: InstituteContactRequest) -> dict:
    return {
        "id": str(row.id),
        "institute_id": str(row.institute_id),
        "name": row.name,
        "email": row.email,
        "phone": row.phone,
        "subject": row.subject,
        "message": row.message,
        "status": row.status,
        "hostname": row.hostname,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def create_public_contact_request(
    db: Session,
    institute: Institute,
    *,
    name: str,
    email: str,
    phone: str = "",
    subject: str = "",
    message: str = "",
    hostname: str = "",
    source_ip: str = "",
) -> dict:
    """Store a public campus contact form submission for this institute only."""
    if institute.status == InstituteStatus.CLOSED:
        raise AppError("NOT_FOUND", "This campus is not accepting messages.", 404)
    from backend.app.services.auth_service import normalize_email

    clean_name = " ".join(str(name or "").split()).strip()
    if len(clean_name) < 2:
        raise AppError("VALIDATION", "Enter your name.", 422)
    clean_email = normalize_email(str(email or ""))
    if not clean_email or SUPPORT_EMAIL_RE.match(clean_email) is None:
        raise AppError("VALIDATION", "Enter a valid email address.", 422)
    clean_phone = str(phone or "").strip()
    if clean_phone and _PHONE_RE.match(clean_phone) is None:
        raise AppError("VALIDATION", "Enter a valid phone number, or leave it blank.", 422)
    clean_subject = " ".join(str(subject or "").split()).strip()
    clean_message = str(message or "").strip()
    if len(clean_message) < 10:
        raise AppError("VALIDATION", "Write a short message (at least 10 characters).", 422)
    if len(clean_message) > 4000:
        raise AppError("VALIDATION", "Keep the message under 4000 characters.", 422)

    row = InstituteContactRequest(
        institute_id=institute.id,
        name=clean_name[:120],
        email=clean_email[:320],
        phone=clean_phone[:40],
        subject=(clean_subject or "Campus enquiry")[:160],
        message=clean_message[:4000],
        status="new",
        hostname=str(hostname or "")[:253],
        source_ip=str(source_ip or "")[:64],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return contact_request_out(row)


def list_contact_requests(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    status: str | None = None,
    q: str | None = None,
) -> dict:
    from sqlalchemy import or_

    stmt = (
        select(InstituteContactRequest)
        .where(InstituteContactRequest.institute_id == institute.id)
        .order_by(InstituteContactRequest.created_at.desc(), InstituteContactRequest.id.desc())
    )
    if status:
        if status not in _CONTACT_STATUSES:
            raise AppError("VALIDATION", "Unknown status filter.", 422)
        stmt = stmt.where(InstituteContactRequest.status == status)
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            InstituteContactRequest.name.ilike(pattern),
            InstituteContactRequest.email.ilike(pattern),
            InstituteContactRequest.phone.ilike(pattern),
            InstituteContactRequest.message.ilike(pattern),
        ))
    rows, total = paginate(db, stmt, params)
    return page_response([contact_request_out(row) for row in rows], total, params)


def update_contact_request_status(
    db: Session,
    institute: Institute,
    request_id: uuid.UUID,
    status: str,
) -> dict:
    if status not in _CONTACT_STATUSES:
        raise AppError("VALIDATION", "Status must be new, read, or archived.", 422)
    row = db.scalar(
        select(InstituteContactRequest).where(
            InstituteContactRequest.id == request_id,
            InstituteContactRequest.institute_id == institute.id,
        )
    )
    if row is None:
        raise AppError("NOT_FOUND", "Contact request not found.", 404)
    row.status = status
    db.commit()
    db.refresh(row)
    return contact_request_out(row)


def contact_request_counts(db: Session, institute: Institute) -> dict:
    rows = db.execute(
        select(InstituteContactRequest.status, func.count())
        .where(InstituteContactRequest.institute_id == institute.id)
        .group_by(InstituteContactRequest.status)
    ).all()
    counts = {status: 0 for status in _CONTACT_STATUSES}
    for status, count in rows:
        if status in counts:
            counts[status] = int(count)
    counts["total"] = sum(counts.values())
    return counts


def _institute_student_user_ids(db: Session, institute: Institute) -> list:
    rows = db.scalars(
        select(InstituteAssignment.student_user_id).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.student_user_id.is_not(None),
        )
    ).all()
    return [uid for uid in rows if uid]


def list_institute_applications(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
) -> dict:
    from sqlalchemy import or_

    from backend.app.models import Application, Job, User

    user_ids = _institute_student_user_ids(db, institute)
    if not user_ids:
        return page_response([], 0, params)
    assignment_by_user = {
        row.student_user_id: row.id
        for row in db.scalars(
            select(InstituteAssignment).where(
                InstituteAssignment.institute_id == institute.id,
                InstituteAssignment.student_user_id.in_(user_ids),
            )
        ).all()
        if row.student_user_id
    }
    stmt = (
        select(Application, Job, User)
        .join(Job, Job.id == Application.job_id)
        .join(User, User.id == Application.user_id)
        .where(Application.user_id.in_(user_ids))
    )
    if status:
        stmt = stmt.where(Application.status == status)
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            Job.title.ilike(pattern),
            Job.company.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
        ))
    stmt = stmt.order_by(Application.updated_at.desc(), Application.id.desc())
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = []
    for application, job, user in rows:
        st = application.status.value if hasattr(application.status, "value") else str(application.status)
        student_name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
        assignment_id = assignment_by_user.get(application.user_id)
        items.append({
            "id": str(application.id),
            "status": st,
            "job_title": job.title if job else "",
            "company": job.company if job else "",
            "location": job.location if job else "",
            "job_url": (job.job_url or job.application_url or "") if job else "",
            "student_name": student_name,
            "student_email": getattr(user, "email", "") or "",
            "student_user_id": str(application.user_id),
            "assignment_id": str(assignment_id) if assignment_id else None,
            "failure_reason": getattr(application, "failure_reason", "") or "",
            "applied_at": application.applied_at.isoformat() if application.applied_at else None,
            "updated_at": application.updated_at.isoformat() if application.updated_at else None,
        })
    return page_response(items, int(total), params)


def delete_institute_application(db: Session, institute: Institute, application_id: uuid.UUID) -> dict:
    from backend.app.models import Application

    user_ids = set(_institute_student_user_ids(db, institute))
    row = db.get(Application, application_id)
    if row is None or row.user_id not in user_ids:
        raise AppError("NOT_FOUND", "Application not found.", 404)
    db.delete(row)
    db.flush()
    return {"deleted": str(application_id)}


def bulk_delete_institute_applications(db: Session, institute: Institute, ids: list) -> dict:
    deleted = 0
    for raw in ids[:100]:
        try:
            delete_institute_application(db, institute, uuid.UUID(str(raw)))
            deleted += 1
        except Exception:
            continue
    return {"deleted": deleted}


def list_institute_interviews(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
) -> dict:
    from sqlalchemy import or_

    from backend.app.models import CandidateInterview, User

    user_ids = _institute_student_user_ids(db, institute)
    if not user_ids:
        return page_response([], 0, params)
    assignment_by_user = {
        row.student_user_id: row.id
        for row in db.scalars(
            select(InstituteAssignment).where(
                InstituteAssignment.institute_id == institute.id,
                InstituteAssignment.student_user_id.in_(user_ids),
            )
        ).all()
        if row.student_user_id
    }
    stmt = (
        select(CandidateInterview, User)
        .join(User, User.id == CandidateInterview.user_id)
        .where(CandidateInterview.user_id.in_(user_ids))
    )
    if status:
        stmt = stmt.where(CandidateInterview.status == status)
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            CandidateInterview.job_title.ilike(pattern),
            CandidateInterview.company.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
        ))
    stmt = stmt.order_by(CandidateInterview.scheduled_at.desc().nullslast(), CandidateInterview.created_at.desc())
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = []
    for row, user in rows:
        student_name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
        assignment_id = assignment_by_user.get(row.user_id)
        items.append({
            "id": str(row.id),
            "status": row.status,
            "job_title": row.job_title,
            "company": row.company,
            "mode": row.mode,
            "round_name": row.round_name,
            "scheduled_at": row.scheduled_at.isoformat() if row.scheduled_at else None,
            "student_name": student_name,
            "student_email": getattr(user, "email", "") or "",
            "student_user_id": str(row.user_id),
            "assignment_id": str(assignment_id) if assignment_id else None,
        })
    return page_response(items, int(total), params)


def list_institute_offers(
    db: Session,
    institute: Institute,
    params: PageParams,
    *,
    q: str | None = None,
    status: str | None = None,
) -> dict:
    from sqlalchemy import or_

    from backend.app.models import CandidateOffer, User

    user_ids = _institute_student_user_ids(db, institute)
    if not user_ids:
        return page_response([], 0, params)
    assignment_by_user = {
        row.student_user_id: row.id
        for row in db.scalars(
            select(InstituteAssignment).where(
                InstituteAssignment.institute_id == institute.id,
                InstituteAssignment.student_user_id.in_(user_ids),
            )
        ).all()
        if row.student_user_id
    }
    stmt = (
        select(CandidateOffer, User)
        .join(User, User.id == CandidateOffer.user_id)
        .where(CandidateOffer.user_id.in_(user_ids))
    )
    if status:
        stmt = stmt.where(CandidateOffer.status == status)
    needle = (q or "").strip()
    if needle:
        pattern = f"%{needle}%"
        stmt = stmt.where(or_(
            CandidateOffer.job_title.ilike(pattern),
            CandidateOffer.company.ilike(pattern),
            User.email.ilike(pattern),
            User.first_name.ilike(pattern),
            User.last_name.ilike(pattern),
        ))
    stmt = stmt.order_by(CandidateOffer.created_at.desc())
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    items = []
    for row, user in rows:
        student_name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
        assignment_id = assignment_by_user.get(row.user_id)
        items.append({
            "id": str(row.id),
            "status": row.status,
            "job_title": row.job_title,
            "company": row.company,
            "compensation": row.compensation,
            "student_name": student_name,
            "student_email": getattr(user, "email", "") or "",
            "student_user_id": str(row.user_id),
            "assignment_id": str(assignment_id) if assignment_id else None,
            "offered_on": row.offered_on.isoformat() if row.offered_on else None,
        })
    return page_response(items, int(total), params)


def delete_institute_interview(db: Session, institute: Institute, interview_id: uuid.UUID) -> dict:
    from backend.app.models import CandidateInterview

    user_ids = set(_institute_student_user_ids(db, institute))
    row = db.get(CandidateInterview, interview_id)
    if row is None or row.user_id not in user_ids:
        raise AppError("NOT_FOUND", "Interview not found.", 404)
    db.delete(row)
    db.flush()
    return {"deleted": str(interview_id)}


def get_institute_offer(db: Session, institute: Institute, offer_id: uuid.UUID) -> dict:
    from backend.app.models import CandidateOffer, User

    user_ids = set(_institute_student_user_ids(db, institute))
    row = db.get(CandidateOffer, offer_id)
    if row is None or row.user_id not in user_ids:
        raise AppError("NOT_FOUND", "Offer not found.", 404)
    user = db.get(User, row.user_id)
    student_name = ""
    student_email = ""
    student_phone = ""
    if user is not None:
        student_name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
        student_email = getattr(user, "email", "") or ""
        profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
        if profile is not None:
            student_phone = profile.phone or ""
    assignment = db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.student_user_id == row.user_id,
        ).limit(1)
    ).first()
    return {
        "id": str(row.id),
        "status": row.status,
        "job_title": row.job_title or "",
        "company": row.company or "",
        "compensation": row.compensation or "",
        "offered_on": row.offered_on.isoformat() if row.offered_on else None,
        "joining_on": row.joining_on.isoformat() if row.joining_on else None,
        "notes": row.notes or "",
        "application_id": str(row.application_id) if row.application_id else None,
        "student_name": student_name,
        "student_email": student_email,
        "student_phone": student_phone,
        "student_user_id": str(row.user_id),
        "assignment_id": str(assignment.id) if assignment else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def delete_institute_offer(db: Session, institute: Institute, offer_id: uuid.UUID) -> dict:
    from backend.app.models import CandidateOffer

    user_ids = set(_institute_student_user_ids(db, institute))
    row = db.get(CandidateOffer, offer_id)
    if row is None or row.user_id not in user_ids:
        raise AppError("NOT_FOUND", "Offer not found.", 404)
    db.delete(row)
    db.flush()
    return {"deleted": str(offer_id)}


def bulk_delete_institute_interviews(db: Session, institute: Institute, ids: list) -> dict:
    deleted = 0
    for raw in ids[:100]:
        try:
            delete_institute_interview(db, institute, uuid.UUID(str(raw)))
            deleted += 1
        except Exception:
            continue
    return {"deleted": deleted}


def bulk_delete_institute_offers(db: Session, institute: Institute, ids: list) -> dict:
    deleted = 0
    for raw in ids[:100]:
        try:
            delete_institute_offer(db, institute, uuid.UUID(str(raw)))
            deleted += 1
        except Exception:
            continue
    return {"deleted": deleted}
