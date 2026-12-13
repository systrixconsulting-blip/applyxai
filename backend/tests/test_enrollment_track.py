"""Training vs placement enrollment track: agent gate, push, idempotency."""

import uuid

from sqlalchemy import select

from backend.app.core.security import hash_password
from backend.app.models import (
    Institute,
    InstituteAssignment,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    StaffAssignmentScope,
    StaffAssignmentStatus,
    StaffCandidateAssignment,
    StaffMember,
    StaffMemberRole,
    StaffMemberStatus,
    User,
)
from backend.app.services import institute_service, staff_service
from backend.app.services.payments.base import RemotePaymentLink
from backend.tests.conftest import PASSWORD


def _campus(db):
    user = User(email="track-dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name="Track Campus", email="track-campus@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active"))
    agent = User(email="track-agent@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(agent)
    db.flush()
    db.add(StaffMember(
        user_id=agent.id,
        role=StaffMemberRole.INTERNAL_AGENT,
        status=StaffMemberStatus.ACTIVE,
        department="placement",
    ))
    db.commit()
    return user, institute, agent


class PaidNullProvider:
    name = "null"

    def create_payment_link(self, **kwargs):
        return RemotePaymentLink(id="null_track_paid", url="", status="paid")


def test_training_invite_skips_agent_assignment(db):
    dean, institute, agent = _campus(db)
    assignment, _pwd = institute_service.invite_candidate(
        db, institute, "trainee@example.com", dean,
        name="Train Only", phone="9876543210",
        details={"enrollment_track": "training", "course": "BCA"},
    )
    db.commit()
    assert assignment.details.get("enrollment_track") == "training"
    assert institute_service.enrollment_track_of(assignment.details) == "training"
    staff = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == assignment.student_user_id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    assert staff is None
    assert staff_service.list_assigned_candidates(db, agent.id) == []


def test_placement_checkout_assigns_agent(db):
    dean, institute, agent = _campus(db)
    result = institute_service.start_student_checkout(
        db, institute, dean, PaidNullProvider(),
        email="place@example.com", name="Place Me", phone="9876543211",
        details={"fee_category": "it_fresher", "enrollment_track": "placement"},
    )
    db.commit()
    assert result["already_paid"] is True
    assignment = db.get(InstituteAssignment, uuid.UUID(result["order"]["assignment_id"]))
    assert assignment is not None
    assert institute_service.is_placement_track(assignment.details)
    staff = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == assignment.student_user_id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    assert staff is not None
    assert staff.staff_user_id == agent.id
    listed = staff_service.list_assigned_candidates(db, agent.id)
    assert any(row.candidate_user_id == assignment.student_user_id for row in listed)


def test_push_to_placement_idempotent(db):
    dean, institute, agent = _campus(db)
    assignment, _pwd = institute_service.invite_candidate(
        db, institute, "pushme@example.com", dean,
        name="Push Me", phone="9876543212",
        details={"enrollment_track": "training"},
    )
    db.commit()
    assert db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == assignment.student_user_id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    )) is None

    first = institute_service.start_placement_push_checkout(
        db, institute, dean, PaidNullProvider(), assignment.id,
        fee_category="non_it_fresher",
    )
    db.commit()
    assert first["already_paid"] is True
    db.refresh(assignment)
    assert institute_service.is_placement_track(assignment.details)
    assert assignment.details.get("placement_pushed_at")
    staff_rows = list(db.scalars(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == assignment.student_user_id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    )))
    assert len(staff_rows) == 1

    try:
        institute_service.start_placement_push_checkout(
            db, institute, dean, PaidNullProvider(), assignment.id,
            fee_category="non_it_fresher",
        )
        assert False, "expected ALREADY_PLACEMENT"
    except Exception as exc:
        assert getattr(exc, "code", None) == "ALREADY_PLACEMENT"


def test_staff_list_hides_legacy_training_with_stale_agent_link(db):
    dean, institute, agent = _campus(db)
    assignment, _pwd = institute_service.invite_candidate(
        db, institute, "legacy@example.com", dean,
        name="Legacy", phone="9876543213",
        details={"enrollment_track": "training"},
    )
    db.flush()
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id,
        candidate_user_id=assignment.student_user_id,
        scope=StaffAssignmentScope.PLACEMENT,
        status=StaffAssignmentStatus.ACTIVE,
        assigned_by_user_id=dean.id,
    ))
    db.commit()
    listed = staff_service.list_assigned_candidates(db, agent.id)
    assert listed == []
    stale = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == assignment.student_user_id,
    ))
    assert stale is not None
    assert stale.status == StaffAssignmentStatus.REVOKED


def test_list_assignments_track_filter(db):
    dean, institute, _agent = _campus(db)
    t, _ = institute_service.invite_candidate(
        db, institute, "t1@example.com", dean, name="T One", phone="9876543214",
        details={"enrollment_track": "training"},
    )
    p_result = institute_service.start_student_checkout(
        db, institute, dean, PaidNullProvider(),
        email="p1@example.com", name="P One", phone="9876543215",
        details={"fee_category": "it_fresher", "enrollment_track": "placement"},
    )
    db.commit()
    from backend.app.core.pagination import PageParams
    training = institute_service.list_assignments(
        db, institute, PageParams(page=1, page_size=50), track="training",
    )
    placement = institute_service.list_assignments(
        db, institute, PageParams(page=1, page_size=50), track="placement",
    )
    training_ids = {row["id"] for row in training["items"]}
    placement_ids = {row["id"] for row in placement["items"]}
    assert str(t.id) in training_ids
    assert str(t.id) not in placement_ids
    assert p_result["order"]["assignment_id"] in placement_ids
    assert p_result["order"]["assignment_id"] not in training_ids
