"""Human internal employee APIs — /api/staff/* (not /api/internal/*)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import require_platform_host, require_staff_member, require_staff_permission
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import StaffMember, User
from backend.app.schemas.monetization import StaffCandidateSummaryOut, StaffMeOut
from backend.app.services import job_match, staff_service

router = APIRouter(prefix="/staff", tags=["staff"], dependencies=[Depends(require_platform_host)])

_READ = require_staff_permission("candidates.assigned.read")


@router.get("/me")
def staff_me(ctx: tuple[User, StaffMember] = Depends(require_staff_member)):
    user, member = ctx
    return ok(
        StaffMeOut(
            workspace="internal_agent",
            role=member.role.value,
            permissions=sorted(staff_service.effective_permissions(member)),
        ).model_dump(mode="json")
    )


@router.get("/candidates")
def list_candidates(
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    rows = staff_service.list_assigned_candidates(db, user.id)
    items = []
    for row in rows:
        candidate = db.get(User, row.candidate_user_id)
        if candidate is None:
            continue
        items.append(
            StaffCandidateSummaryOut(
                id=candidate.id,
                email=candidate.email,
                first_name=candidate.first_name,
                last_name=candidate.last_name,
                assignment_scope=row.scope.value,
            ).model_dump(mode="json")
        )
    return ok({"items": items})


@router.get("/candidates/{candidate_id}")
def candidate_detail(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    data = staff_service.candidate_summary(db, user.id, candidate_id)
    return ok(
        StaffCandidateSummaryOut(
            id=data["id"],
            email=data["email"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            assignment_scope=data["assignment_scope"],
        ).model_dump(mode="json")
    )


@router.get("/candidates/{candidate_id}/matches")
def candidate_matches(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    return ok({"items": job_match.list_matches(db, candidate_id)})
