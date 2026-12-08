"""Tests for the simplified 3-step flow: institute bulk upload + auto-assignment to an Internal Agent."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.security import hash_password
from backend.app.models import (
    Institute,
    InstituteMember,
    InstituteStatus,
    StaffAssignmentStatus,
    StaffCandidateAssignment,
    StaffMember,
    StaffMemberRole,
    StaffMemberStatus,
    User,
)
from backend.app.services import institute_service
from backend.tests.conftest import PASSWORD, csrf_headers


def _make_institute_and_agents(app, db, make_user):
    inst_client = make_user("inst.admin@example.com", client=TestClient(app, raise_server_exceptions=False))
    inst_user = db.scalar(select(User).where(User.email == "inst.admin@example.com"))
    inst = Institute(name="ABC Coaching", email="abc@example.com", status=InstituteStatus.ACTIVE)
    db.add(inst)
    db.flush()
    db.add(InstituteMember(institute_id=inst.id, user_id=inst_user.id, role="admin"))

    a1 = User(email="agent1@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    a2 = User(email="agent2@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    db.add_all([a1, a2])
    db.flush()
    db.add_all([
        StaffMember(user_id=a1.id, role=StaffMemberRole.INTERNAL_AGENT, status=StaffMemberStatus.ACTIVE),
        StaffMember(user_id=a2.id, role=StaffMemberRole.INTERNAL_AGENT, status=StaffMemberStatus.ACTIVE),
    ])
    db.commit()
    return inst_client, inst, inst_user, a1, a2


def test_institute_upload_auto_assigns_internal_agent_round_robin(app, db, make_user):
    inst_client, inst, inst_user, a1, a2 = _make_institute_and_agents(app, db, make_user)

    csv_bytes = (
        "name,email,phone\n"
        "Alice One,alice.one@example.com,9876543210\n"
        "Bob Two,bob.two@example.com,9876543211\n"
        "Bad Row,not-an-email,12\n"
    ).encode("utf-8")

    resp = inst_client.post(
        "/api/institute/students/bulk",
        files={"file": ("students.csv", csv_bytes, "text/csv")},
        headers=csrf_headers(inst_client),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["created"] == 2
    assert data["skipped"] == 1

    u1 = db.scalar(select(User).where(User.email == "alice.one@example.com"))
    u2 = db.scalar(select(User).where(User.email == "bob.two@example.com"))
    s1 = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == u1.id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    s2 = db.scalar(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == u2.id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ))
    assert s1 is not None and s2 is not None
    # Round-robin load balancing assigns one candidate to each agent.
    assert {s1.staff_user_id, s2.staff_user_id} == {a1.id, a2.id}
