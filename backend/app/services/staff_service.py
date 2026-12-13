"""Internal staff membership, permissions and candidate assignment checks."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import (
    AssignmentStatus,
    InstituteAssignment,
    OPEN_ASSIGNMENT_STATUSES,
    StaffAssignmentScope,
    StaffAssignmentStatus,
    StaffCandidateAssignment,
    StaffMember,
    StaffMemberRole,
    StaffMemberStatus,
    User,
)

ROLE_PERMISSIONS: dict[StaffMemberRole, frozenset[str]] = {
    StaffMemberRole.INTERNAL_AGENT: frozenset({
        "crm.leads.read",
        "crm.leads.write",
        "crm.accounts.read",
        "candidates.assigned.read",
        "candidates.service_mode.read",
        "candidates.service_mode.write",
        "orders.read",
        "fulfilment.tasks",
    }),
    StaffMemberRole.INTERNAL_AGENT_LEAD: frozenset({
        "crm.leads.read",
        "crm.leads.write",
        "crm.accounts.read",
        "candidates.assigned.read",
        "candidates.service_mode.read",
        "candidates.service_mode.write",
        "orders.read",
        "fulfilment.tasks",
    }),
    StaffMemberRole.INTERNAL_OPS: frozenset({
        "orders.read",
        "fulfilment.tasks",
    }),
}

DEFAULT_DENY = frozenset({
    "billing.price.publish",
    "billing.refund.execute",
    "ledger.post",
    "billing.payout.execute",
    "admin.users.grant_plan",
    "admin.platform.configure",
    "crm.export.bulk",
})


def active_membership(db: Session, user_id: uuid.UUID) -> StaffMember | None:
    return db.scalar(
        select(StaffMember).where(
            StaffMember.user_id == user_id,
            StaffMember.status == StaffMemberStatus.ACTIVE,
        )
    )


def effective_permissions(member: StaffMember) -> set[str]:
    base = set(ROLE_PERMISSIONS.get(member.role, frozenset()))
    overrides = member.permissions or {}
    for code in overrides.get("grants", []) or []:
        if code not in DEFAULT_DENY:
            base.add(str(code))
    for code in overrides.get("denies", []) or []:
        base.discard(str(code))
    return {c for c in base if c not in DEFAULT_DENY}


def require_permission(member: StaffMember, code: str) -> None:
    if code in DEFAULT_DENY or code not in effective_permissions(member):
        raise AppError("FORBIDDEN", "You don't have permission to do that.", 403)


def _campus_assignment_for_candidate(db: Session, candidate_user_id: uuid.UUID) -> InstituteAssignment | None:
    return db.scalar(
        select(InstituteAssignment)
        .where(
            InstituteAssignment.student_user_id == candidate_user_id,
            InstituteAssignment.status.in_((*OPEN_ASSIGNMENT_STATUSES, AssignmentStatus.SUSPENDED)),
        )
        .order_by(InstituteAssignment.accepted_at.desc().nullslast(), InstituteAssignment.created_at.desc())
    )


def candidate_visible_to_agents(db: Session, candidate_user_id: uuid.UUID) -> bool:
    """Campus training-only students stay off internal agent queues. Non-campus candidates stay visible."""
    from backend.app.services.institute_service import is_placement_track

    campus = _campus_assignment_for_candidate(db, candidate_user_id)
    if campus is None:
        return True
    return is_placement_track(campus.details)


def revoke_staff_assignments_for_non_placement_campus_students(db: Session) -> int:
    """One-shot cleanup: drop active agent links for campus training-only students."""
    from backend.app.services.institute_service import is_placement_track

    rows = list(
        db.scalars(
            select(StaffCandidateAssignment).where(
                StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
            )
        )
    )
    revoked = 0
    for row in rows:
        campus = _campus_assignment_for_candidate(db, row.candidate_user_id)
        if campus is None:
            continue
        if is_placement_track(campus.details):
            continue
        row.status = StaffAssignmentStatus.REVOKED
        revoked += 1
    if revoked:
        db.flush()
    return revoked


def assert_candidate_assignment(
    db: Session,
    staff_user_id: uuid.UUID,
    candidate_user_id: uuid.UUID,
    scope: StaffAssignmentScope | None = None,
) -> StaffCandidateAssignment:
    now = datetime.now(timezone.utc)
    row = db.scalar(
        select(StaffCandidateAssignment).where(
            StaffCandidateAssignment.staff_user_id == staff_user_id,
            StaffCandidateAssignment.candidate_user_id == candidate_user_id,
            StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
        )
    )
    if row is None:
        raise AppError("FORBIDDEN", "No assignment for this candidate.", 403)
    if scope is not None and row.scope != scope:
        raise AppError("FORBIDDEN", "Assignment scope does not allow this action.", 403)
    if row.valid_until is not None and row.valid_until < now:
        raise AppError("FORBIDDEN", "Assignment has expired.", 403)
    if not candidate_visible_to_agents(db, candidate_user_id):
        row.status = StaffAssignmentStatus.REVOKED
        db.flush()
        raise AppError("FORBIDDEN", "This campus student is training-only and not on placement.", 403)
    return row


def list_assigned_candidates(db: Session, staff_user_id: uuid.UUID) -> list[StaffCandidateAssignment]:
    rows = list(
        db.scalars(
            select(StaffCandidateAssignment).where(
                StaffCandidateAssignment.staff_user_id == staff_user_id,
                StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
            )
        )
    )
    visible: list[StaffCandidateAssignment] = []
    for row in rows:
        if candidate_visible_to_agents(db, row.candidate_user_id):
            visible.append(row)
        else:
            row.status = StaffAssignmentStatus.REVOKED
    if len(visible) != len(rows):
        db.flush()
    return visible


def create_membership(
    db: Session,
    user: User,
    *,
    role: StaffMemberRole = StaffMemberRole.INTERNAL_AGENT,
    department: str = "",
) -> StaffMember:
    existing = active_membership(db, user.id)
    if existing is not None:
        raise AppError("CONFLICT", "User already has an active staff membership.", 409)
    member = StaffMember(user_id=user.id, role=role, department=department or "")
    db.add(member)
    db.flush()
    return member


def candidate_summary(
    db: Session,
    staff_user_id: uuid.UUID,
    candidate_user_id: uuid.UUID,
) -> dict:
    assert_candidate_assignment(db, staff_user_id, candidate_user_id)
    user = db.get(User, candidate_user_id)
    if user is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)
    assignment = db.scalar(
        select(StaffCandidateAssignment).where(
            StaffCandidateAssignment.staff_user_id == staff_user_id,
            StaffCandidateAssignment.candidate_user_id == candidate_user_id,
            StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
        )
    )
    return candidate_row(db, user, assignment)


def candidate_row(db: Session, user: User, assignment: StaffCandidateAssignment | None) -> dict:
    """What an assigned agent may see about a candidate: identity and profile headline, nothing sensitive."""
    from backend.app.models import UserProfile

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "assignment_scope": assignment.scope.value if assignment else "",
        "is_active": user.is_active,
        "last_login_at": user.last_login_at,
        "joined_at": user.created_at,
        "assigned_at": (assignment.valid_from or assignment.created_at) if assignment else None,
        "assignment_ends_at": assignment.valid_until if assignment else None,
        "headline": profile.headline if profile else "",
        "current_title": profile.current_title if profile else "",
        "current_company": profile.current_company if profile else "",
        "experience_years": profile.experience_years if profile else None,
        "skills": [str(s) for s in (profile.skills or [])][:30] if profile else [],
        "preferred_roles": [str(s) for s in (profile.preferred_roles or [])][:10] if profile else [],
        "preferred_locations": [str(s) for s in (profile.preferred_locations or [])][:10] if profile else [],
    }
