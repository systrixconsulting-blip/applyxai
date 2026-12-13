"""Resolve the signed-in user's workspace from membership, not a users.role column."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Institute, InstituteMember, InstituteStatus, Partner, PartnerStatus, User


def workspace_for(db: Session, user: User) -> dict:
    from backend.app.services import staff_service

    if user.is_admin:
        return {
            "workspace": "admin",
            "institute_id": None,
            "partner_id": None,
            "institute_status": None,
            "partner_status": None,
        }

    if staff_service.active_membership(db, user.id) is not None:
        return {
            "workspace": "internal_agent",
            "institute_id": None,
            "partner_id": None,
            "institute_status": None,
            "partner_status": None,
        }

    member = db.execute(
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
    if member is not None:
        _membership, institute = member
        return {
            "workspace": "institute",
            "institute_id": institute.id,
            "partner_id": None,
            "institute_status": institute.status.value,
            "partner_status": None,
        }

    partner = db.scalar(select(Partner).where(Partner.user_id == user.id))
    if partner is not None and partner.status != PartnerStatus.CLOSED:
        return {
            "workspace": "partner",
            "institute_id": None,
            "partner_id": partner.id,
            "institute_status": None,
            "partner_status": partner.status.value,
        }

    return {
        "workspace": "app",
        "institute_id": None,
        "partner_id": None,
        "institute_status": None,
        "partner_status": None,
    }


def user_payload(db: Session, user: User) -> dict:
    from backend.app.schemas.auth import UserOut
    from backend.app.services import institute_service

    base = UserOut.model_validate(user).model_dump(mode="json")
    ws = workspace_for(db, user)
    institute_uuid = ws["institute_id"]
    if ws["institute_id"] is not None:
        ws["institute_id"] = str(ws["institute_id"])
    if ws["partner_id"] is not None:
        ws["partner_id"] = str(ws["partner_id"])
    base.update(ws)
    if ws["workspace"] == "internal_agent":
        from backend.app.services import staff_service
        member = staff_service.active_membership(db, user.id)
        if member is not None:
            base["staff_role"] = member.role.value
            base["staff_permissions"] = sorted(staff_service.effective_permissions(member))
    # Campus seat students keep workspace "app" but personal billing is institute-managed.
    theme_institute = None
    if ws["workspace"] == "app":
        campus = institute_service.managed_institute_for_user(db, user.id)
        roster_campus = campus or institute_service.roster_institute_for_user(db, user.id)
        base["institute_managed"] = campus is not None
        base["institute_chat_available"] = roster_campus is not None
        base["institute_name"] = (campus or roster_campus).name if (campus or roster_campus) is not None else None
        theme_institute = campus or roster_campus
    else:
        base["institute_managed"] = False
        base["institute_chat_available"] = False
        base["institute_name"] = None
        if ws["workspace"] == "institute" and institute_uuid is not None:
            theme_institute = db.get(Institute, institute_uuid)
    base["frontend_theme"] = institute_service.frontend_theme_of(theme_institute)
    base["frontend_accent"] = institute_service.frontend_accent_of(theme_institute) or None
    managed = bool(base.get("institute_managed"))
    base["white_label"] = institute_service.white_label_of(
        theme_institute, for_managed_student=managed and ws["workspace"] == "app",
    )
    # Campus OS tier + module flags (Free when no SaaS sub / expired — data retained).
    from backend.app.services import campus_entitlements_service as campus_entitlements
    campus_institute = theme_institute
    if ws["workspace"] == "institute" and institute_uuid is not None and campus_institute is None:
        campus_institute = db.get(Institute, institute_uuid)
    entitlements = campus_entitlements.entitlements_payload(db, campus_institute)
    base.update(entitlements)
    return base
