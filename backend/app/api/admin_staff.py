"""Super Admin: grant internal staff membership and candidate assignments."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import StaffAssignmentScope, StaffAssignmentStatus, StaffCandidateAssignment, StaffMemberRole, User
from backend.app.schemas.monetization import StaffAssignmentCreateIn, StaffMembershipCreateIn
from backend.app.services import admin_service, staff_service

router = APIRouter(prefix="/admin/staff", tags=["admin"], dependencies=[Depends(require_admin)])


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
