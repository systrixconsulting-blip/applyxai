"""Custom institute roles, permissions, and audit export."""

from __future__ import annotations

import csv
import io
import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.campus_modules import MODULE_AUDIT_EXPORT, MODULE_RBAC
from backend.app.core.errors import AppError
from backend.app.models.campus_os import InstituteAuditEvent, InstituteRole
from backend.app.models.enums import InstituteMemberRole
from backend.app.models.institute import Institute, InstituteMember
from backend.app.models import User
from backend.app.services import campus_entitlements_service as entitlements
from backend.app.services import institute_service

PERMISSION_CATALOG = [
    {"key": "cms.edit", "label": "Edit CMS / site content"},
    {"key": "courses.manage", "label": "Manage courses"},
    {"key": "trainers.manage", "label": "Manage trainers"},
    {"key": "social.publish", "label": "Publish social posts"},
    {"key": "fees.refund", "label": "Refund fees"},
    {"key": "fees.manage", "label": "Manage fees / pay links"},
    {"key": "students.invite", "label": "Invite students"},
    {"key": "media.manage", "label": "Manage media library"},
    {"key": "roles.manage", "label": "Manage roles & team"},
    {"key": "audit.export", "label": "Export audit log"},
    {"key": "settings.manage", "label": "Institute settings"},
    {"key": "messages.reply", "label": "Reply to messages"},
    {"key": "learning.manage", "label": "Live classes / assessments / certificates"},
    {"key": "growth.manage", "label": "Events / enquiries / referrals"},
    {"key": "documents.manage", "label": "Documents & parents"},
]

SYSTEM_ROLE_SEEDS = {
    "Admin": [p["key"] for p in PERMISSION_CATALOG],
    "Staff": [
        "cms.edit", "courses.manage", "trainers.manage", "students.invite", "media.manage",
        "messages.reply", "learning.manage", "growth.manage", "documents.manage", "fees.manage",
    ],
    "Trainer": ["learning.manage", "messages.reply"],
    "Counselor": ["students.invite", "messages.reply", "documents.manage", "growth.manage"],
    "Editor": ["cms.edit", "media.manage", "social.publish"],
    "Accountant": ["fees.manage", "fees.refund", "audit.export"],
}

_ENUM_FALLBACK = {
    InstituteMemberRole.ADMIN: SYSTEM_ROLE_SEEDS["Admin"],
    InstituteMemberRole.STAFF: SYSTEM_ROLE_SEEDS["Staff"],
    InstituteMemberRole.TRAINER: SYSTEM_ROLE_SEEDS["Trainer"],
    InstituteMemberRole.COUNSELOR: SYSTEM_ROLE_SEEDS["Counselor"],
    InstituteMemberRole.EDITOR: SYSTEM_ROLE_SEEDS["Editor"],
    InstituteMemberRole.ACCOUNTANT: SYSTEM_ROLE_SEEDS["Accountant"],
}


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)


def role_out(row: InstituteRole) -> dict:
    return {
        "id": str(row.id),
        "name": row.name,
        "is_system": bool(row.is_system),
        "permissions": list(row.permissions or []),
        "status": row.status,
    }


def ensure_system_roles(db: Session, institute: Institute) -> list[InstituteRole]:
    existing = {
        r.name.lower(): r
        for r in db.scalars(select(InstituteRole).where(InstituteRole.institute_id == institute.id)).all()
    }
    created = []
    for name, perms in SYSTEM_ROLE_SEEDS.items():
        key = name.lower()
        if key in existing:
            continue
        row = InstituteRole(
            institute_id=institute.id,
            name=name,
            is_system=True,
            permissions=list(perms),
            status="active",
        )
        db.add(row)
        created.append(row)
    if created:
        db.flush()
    return list(db.scalars(select(InstituteRole).where(
        InstituteRole.institute_id == institute.id,
        InstituteRole.status == "active",
    ).order_by(InstituteRole.name)).all())


def member_permissions(db: Session, member: InstituteMember) -> set[str]:
    if member.custom_role_id:
        role = db.get(InstituteRole, member.custom_role_id)
        if role is not None and role.status == "active":
            return set(role.permissions or [])
    return set(_ENUM_FALLBACK.get(member.role, []))


def require_permission(db: Session, institute: Institute, member: InstituteMember, permission: str) -> None:
    perms = member_permissions(db, member)
    if permission in perms or "*" in perms:
        return
    # Bootstrap: institute admin enum always allowed until custom roles assigned.
    if member.role == InstituteMemberRole.ADMIN and not member.custom_role_id:
        return
    raise AppError("FORBIDDEN", f"Your role cannot perform '{permission}'.", 403)


def list_roles(db: Session, institute: Institute) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_RBAC)
    rows = ensure_system_roles(db, institute)
    return [role_out(r) for r in rows]


def save_role(db: Session, institute: Institute, body: dict, role_id: uuid.UUID | None = None) -> dict:
    entitlements.assert_module(db, institute, MODULE_RBAC)
    allowed = {p["key"] for p in PERMISSION_CATALOG}
    perms = [str(p) for p in (body.get("permissions") or []) if str(p) in allowed]
    name = str(body.get("name") or "").strip()[:80] or "Custom role"
    if role_id:
        row = db.scalar(select(InstituteRole).where(
            InstituteRole.id == role_id, InstituteRole.institute_id == institute.id))
        if row is None:
            raise AppError("NOT_FOUND", "Role not found.", 404)
        if row.is_system and body.get("name") is not None and name != row.name:
            raise AppError("VALIDATION", "System role names cannot be renamed.", 422)
        if not row.is_system and body.get("name") is not None:
            row.name = name
        row.permissions = perms
        if body.get("status") in ("active", "archived"):
            row.status = str(body["status"])
    else:
        row = InstituteRole(
            institute_id=institute.id,
            name=name,
            is_system=False,
            permissions=perms,
            status="active",
        )
        db.add(row)
    db.flush()
    return role_out(row)


def delete_role(db: Session, institute: Institute, role_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_RBAC)
    row = db.scalar(select(InstituteRole).where(
        InstituteRole.id == role_id, InstituteRole.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Role not found.", 404)
    if row.is_system:
        raise AppError("VALIDATION", "System roles cannot be deleted.", 422)
    for member in db.scalars(select(InstituteMember).where(InstituteMember.custom_role_id == role_id)).all():
        member.custom_role_id = None
    db.delete(row)
    db.flush()
    return {"deleted": str(role_id)}


def list_team(db: Session, institute: Institute) -> list[dict]:
    ensure_system_roles(db, institute)
    members = db.scalars(
        select(InstituteMember).where(InstituteMember.institute_id == institute.id)
        .order_by(InstituteMember.created_at.asc())
    ).all()
    items = []
    for member in members:
        user = db.get(User, member.user_id)
        items.append({
            "id": str(member.id),
            "user_id": str(member.user_id),
            "email": (user.email if user else "") or "",
            "name": f"{(user.first_name if user else '')} {(user.last_name if user else '')}".strip(),
            "role": member.role.value if hasattr(member.role, "value") else str(member.role),
            "custom_role_id": str(member.custom_role_id) if member.custom_role_id else None,
            "permissions": sorted(member_permissions(db, member)),
            "status": member.status,
        })
    return items


def assign_member_role(db: Session, institute: Institute, member_id: uuid.UUID, custom_role_id: str | None) -> dict:
    entitlements.assert_module(db, institute, MODULE_RBAC)
    member = db.scalar(select(InstituteMember).where(
        InstituteMember.id == member_id, InstituteMember.institute_id == institute.id))
    if member is None:
        raise AppError("NOT_FOUND", "Team member not found.", 404)
    if custom_role_id:
        rid = uuid.UUID(str(custom_role_id))
        role = db.scalar(select(InstituteRole).where(
            InstituteRole.id == rid, InstituteRole.institute_id == institute.id))
        if role is None:
            raise AppError("NOT_FOUND", "Role not found.", 404)
        member.custom_role_id = rid
    else:
        member.custom_role_id = None
    db.flush()
    return {"id": str(member.id), "custom_role_id": str(member.custom_role_id) if member.custom_role_id else None}


def invite_staff(db: Session, institute: Institute, body: dict, invited_by: User) -> dict:
    """Create or attach a staff member by email."""
    entitlements.assert_module(db, institute, MODULE_RBAC)
    staff_count = len(db.scalars(select(InstituteMember).where(
        InstituteMember.institute_id == institute.id, InstituteMember.status == "active")).all())
    entitlements.assert_cap(db, institute, "staff_seats_max", staff_count)
    from backend.app.services.auth_service import normalize_email
    from backend.app.core.security import hash_password
    import secrets

    email = normalize_email(str(body.get("email") or ""))
    if not email:
        raise AppError("VALIDATION", "Email is required.", 422)
    role_name = str(body.get("legacy_role") or "staff").strip().lower()
    try:
        legacy = InstituteMemberRole(role_name)
    except ValueError:
        legacy = InstituteMemberRole.STAFF
    user = db.scalar(select(User).where(User.email == email))
    created = False
    temp_password = ""
    if user is None:
        temp_password = secrets.token_urlsafe(10)
        user = User(
            email=email,
            password_hash=hash_password(temp_password),
            first_name=str(body.get("first_name") or "Staff")[:100],
            last_name=str(body.get("last_name") or "")[:100],
            is_verified=True,
        )
        db.add(user)
        db.flush()
        created = True
    existing = db.scalar(select(InstituteMember).where(
        InstituteMember.institute_id == institute.id, InstituteMember.user_id == user.id))
    if existing is not None:
        raise AppError("ALREADY_MEMBER", "That user is already on the team.", 409)
    member = InstituteMember(institute_id=institute.id, user_id=user.id, role=legacy, status="active")
    if body.get("custom_role_id"):
        member.custom_role_id = uuid.UUID(str(body["custom_role_id"]))
    db.add(member)
    db.flush()
    record_audit(db, institute, invited_by.id, "team.invite", target=email, meta={"user_id": str(user.id)})
    return {
        "member_id": str(member.id),
        "user_id": str(user.id),
        "email": email,
        "account_created": created,
        "temp_password": temp_password or None,
    }


def record_audit(
    db: Session,
    institute: Institute,
    actor_user_id: uuid.UUID | None,
    action: str,
    *,
    target: str = "",
    meta: dict | None = None,
) -> None:
    db.add(InstituteAuditEvent(
        institute_id=institute.id,
        actor_user_id=actor_user_id,
        action=str(action)[:80],
        target=str(target)[:160],
        meta=dict(meta or {}),
    ))
    db.flush()


def export_audit(db: Session, institute: Institute, fmt: str = "json") -> tuple[str, str, bytes]:
    entitlements.assert_module(db, institute, MODULE_AUDIT_EXPORT)
    rows = db.scalars(
        select(InstituteAuditEvent).where(InstituteAuditEvent.institute_id == institute.id)
        .order_by(InstituteAuditEvent.created_at.desc()).limit(5000)
    ).all()
    payload = [
        {
            "id": str(r.id),
            "action": r.action,
            "target": r.target,
            "actor_user_id": str(r.actor_user_id) if r.actor_user_id else "",
            "meta": r.meta or {},
            "created_at": r.created_at.isoformat() if r.created_at else "",
        }
        for r in rows
    ]
    fmt = (fmt or "json").lower()
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["id", "action", "target", "actor_user_id", "created_at", "meta"])
        writer.writeheader()
        for row in payload:
            writer.writerow({**row, "meta": json.dumps(row["meta"])})
        data = buf.getvalue().encode("utf-8")
        return "text/csv", "campus-audit.csv", data
    data = json.dumps({"items": payload}, indent=2).encode("utf-8")
    return "application/json", "campus-audit.json", data


def permissions_catalog() -> list[dict]:
    return list(PERMISSION_CATALOG)
