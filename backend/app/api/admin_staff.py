"""Super Admin: grant internal staff membership and candidate assignments."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import (
    StaffAssignmentScope, StaffAssignmentStatus, StaffCandidateAssignment, StaffMember, StaffMemberRole,
    StaffMemberStatus, User,
)
from backend.app.schemas.monetization import StaffAssignmentCreateIn, StaffMembershipCreateIn
from backend.app.services import admin_service, staff_service

router = APIRouter(
    prefix="/admin/staff",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


def _utc_iso(value):
    return value.isoformat() if value is not None else None


@router.get("/memberships")
def list_memberships(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(StaffMember).order_by(StaffMember.created_at.desc())).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_({r.user_id for r in rows}))).all()} if rows else {}
    return ok({"items": [
        {
            "id": str(r.id), "user_id": str(r.user_id), "email": users[r.user_id].email if r.user_id in users else "",
            "role": r.role.value, "status": r.status.value, "department": r.department or "",
            "created_at": _utc_iso(r.created_at),
        }
        for r in rows
    ]})


@router.get("/assignments")
def list_assignments(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    rows = db.scalars(select(StaffCandidateAssignment).order_by(StaffCandidateAssignment.created_at.desc()).limit(200)).all()
    ids = {r.staff_user_id for r in rows} | {r.candidate_user_id for r in rows}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids))).all()} if ids else {}
    return ok({"items": [
        {
            "id": str(r.id), "staff_user_id": str(r.staff_user_id),
            "staff_email": users[r.staff_user_id].email if r.staff_user_id in users else "",
            "candidate_user_id": str(r.candidate_user_id),
            "candidate_email": users[r.candidate_user_id].email if r.candidate_user_id in users else "",
            "scope": r.scope.value, "status": r.status.value,
            "valid_from": _utc_iso(r.valid_from), "valid_until": _utc_iso(r.valid_until),
            "created_at": _utc_iso(r.created_at),
        }
        for r in rows
    ]})


@router.delete("/memberships/{membership_id}")
def revoke_membership(membership_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(StaffMember, membership_id)
    if row is None:
        raise AppError("NOT_FOUND", "Membership not found.", 404)
    row.status = StaffMemberStatus.SUSPENDED
    admin_service._audit(db, admin, "staff.membership.revoke", target=db.get(User, row.user_id), id=str(row.id))
    db.commit()
    return ok({"id": str(row.id), "status": row.status.value})


@router.delete("/assignments/{assignment_id}")
def revoke_assignment(assignment_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(StaffCandidateAssignment, assignment_id)
    if row is None:
        raise AppError("NOT_FOUND", "Assignment not found.", 404)
    row.status = StaffAssignmentStatus.REVOKED
    admin_service._audit(db, admin, "staff.assignment.revoke", target=db.get(User, row.candidate_user_id), id=str(row.id))
    db.commit()
    return ok({"id": str(row.id), "status": row.status.value})


@router.post("/memberships")
def create_staff_membership(body: StaffMembershipCreateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, body.user_id)
    if user is None:
        raise AppError("NOT_FOUND", "User not found.", 404)
    role = StaffMemberRole(body.role)
    member = staff_service.create_membership(db, user, role=role, department=body.department or "")
    admin_service._audit(db, admin, "staff.membership.create", target=user, role=role.value)
    db.commit()
    return ok({"id": str(member.id), "user_id": str(user.id), "role": member.role.value})


@router.post("/assignments")
def create_assignment(body: StaffAssignmentCreateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    staff = db.get(User, body.staff_user_id)
    candidate = db.get(User, body.candidate_user_id)
    if staff is None:
        raise AppError("NOT_FOUND", "Staff user not found.", 404)
    if candidate is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)
    if staff_service.active_membership(db, staff.id) is None:
        raise AppError("VALIDATION", "User is not an active staff member.", 422)
    row = StaffCandidateAssignment(
        staff_user_id=staff.id,
        candidate_user_id=candidate.id,
        scope=StaffAssignmentScope(body.scope),
        assigned_by_user_id=admin.id,
        valid_from=datetime.now(timezone.utc),
        status=StaffAssignmentStatus.ACTIVE,
    )
    db.add(row)
    admin_service._audit(db, admin, "staff.assignment.create", target=candidate, scope=body.scope)
    db.commit()
    return ok({"id": str(row.id)})
