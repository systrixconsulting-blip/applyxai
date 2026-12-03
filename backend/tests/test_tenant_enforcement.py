"""Tenant enforcement. The flag is on only inside this module.

These tests use the in-memory database and the Phase 5 resolver. They do not
prove live DNS or PostgreSQL row security.
"""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.config import settings
from backend.app.core.cookies import INSTITUTE_COOKIE
from backend.app.models import (
    AssignmentStatus,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteAssignment,
    InstituteDomain,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    Resume,
    StaffAssignmentScope,
    StaffAssignmentStatus,
    StaffCandidateAssignment,
    StaffMember,
    StaffMemberRole,
    User,
)
from backend.app.services import institute_service, resume_service, staff_service
from backend.tests.conftest import PASSWORD, csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)
EDGE = "203.0.113.10"


@pytest.fixture
def enforced(monkeypatch):
    monkeypatch.setattr(settings, "TENANT_ENFORCEMENT", True)


def _user(db, email: str, *, admin: bool = False) -> User:
    user = User(email=email, password_hash="hash", is_admin=admin, is_verified=True)
    db.add(user)
    db.flush()
    return user


def _institute(db, name: str, status: InstituteStatus = InstituteStatus.ACTIVE) -> Institute:
    institute = Institute(name=name, email=f"{name}@example.com", status=status)
    db.add(institute)
    db.flush()
    return institute


def _member(db, institute: Institute, user: User, status: str = "active") -> InstituteMember:
    member = InstituteMember(
        institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status=status,
    )
    db.add(member)
    db.flush()
    return member


def _serving(institute: Institute, hostname: str, **overrides) -> InstituteDomain:
    values = dict(
        institute_id=institute.id, hostname=hostname, domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFIED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=True, verified_at=NOW, activated_at=NOW,
    )
    values.update(overrides)
    return InstituteDomain(**values)


def _assignment(db, institute: Institute, email: str, student: User | None = None) -> InstituteAssignment:
    row = InstituteAssignment(
        institute_id=institute.id, candidate_email=email, student_user_id=None if student is None else student.id,
        status=AssignmentStatus.ACTIVE, accepted_at=NOW,
    )
    db.add(row)
    db.flush()
    return row


def _login(app, db, email: str) -> TestClient:
    client = TestClient(app, raise_server_exceptions=False)
    user = _user(db, email)
    db.commit()
    from backend.app.core.security import hash_password
    user.password_hash = hash_password(PASSWORD)
    db.commit()
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    client.user_id = user.id
    return client


def _call(client: TestClient, method: str, url: str, **kwargs):
    headers = dict(kwargs.pop("headers", {}) or {})
    pairs = [f"{key}={value}" for key, value in client.cookies.items()]
    if pairs:
        headers["Cookie"] = "; ".join(pairs)
    return client.request(method, url, headers=headers, **kwargs)


def _choose(client: TestClient, institute_id) -> None:
    response = client.post(
        "/api/institute/context", json={"institute_id": str(institute_id)}, headers=csrf_headers(client),
    )
    assert response.status_code == 200, response.text
    assert "Domain=" not in response.headers.get("set-cookie", "")


def test_serving_hosts_authorize_only_their_membership(enforced, app, db):
    left = _institute(db, "Harbor")
    right = _institute(db, "North")
    db.add_all([
        _serving(left, "harbor.applyxai.com", domain_type=DomainType.PLATFORM_SUBDOMAIN,
                 verification_status=DomainVerificationStatus.NOT_REQUIRED),
        _serving(right, "north.edu"),
        _serving(right, "careers.north.edu", domain_type=DomainType.CUSTOM_SUBDOMAIN),
    ])
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    _member(db, left, user)
    db.commit()
    platform = _call(client, "GET", "http://harbor.applyxai.com/api/institute/me")
    apex = _call(client, "GET", "http://north.edu/api/institute/me")
    nested = _call(client, "GET", "http://careers.north.edu/api/institute/me")
    assert platform.status_code == 200
    assert platform.json()["data"]["institute"]["id"] == str(left.id)
    assert apex.status_code == 403
    assert nested.status_code == 403
    _member(db, right, user)
    db.commit()
    apex = _call(client, "GET", "http://north.edu/api/institute/me")
    nested = _call(client, "GET", "http://careers.north.edu/api/institute/me")
    assert apex.status_code == nested.status_code == 200
    assert apex.json()["data"]["institute"]["id"] == nested.json()["data"]["institute"]["id"] == str(right.id)


def test_unresolved_hosts_fail_closed(enforced, app, db):
    institute = _institute(db, "Harbor")
    db.add_all([
        _serving(institute, "pending.edu", verification_status=DomainVerificationStatus.PENDING,
                 is_active=False, routing_status=DomainRoutingStatus.NOT_CONFIGURED,
                 ssl_status=DomainSslStatus.PENDING, verified_at=None, activated_at=None),
        _serving(institute, "paused.edu", is_active=False, suspended_at=NOW, routing_status=DomainRoutingStatus.SUSPENDED),
        _serving(institute, "gone.edu", is_active=False, removed_at=NOW, reuse_after=NOW),
        _serving(institute, "free.edu", is_active=False, removed_at=NOW, reuse_after=NOW, released_at=NOW),
    ])
    closed = _institute(db, "Closed", InstituteStatus.SUSPENDED)
    db.add(_serving(closed, "closed.edu"))
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    _member(db, institute, user)
    _member(db, closed, user)
    db.commit()
    for host in ("missing.edu", "pending.edu", "paused.edu", "gone.edu", "free.edu", "closed.edu"):
        response = _call(client, "GET", f"http://{host}/api/institute/me")
        assert response.status_code == 404, host
        assert "Harbor" not in response.text


def test_resolution_failure_does_not_grant_access(enforced, app, db):
    client = _login(app, db, "dean@example.com")

    def broken():
        raise SQLAlchemyError("down")

    app.state.session_factory = broken
    response = _call(client, "GET", "http://college.edu.in/api/institute/me")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "TENANT_UNAVAILABLE"


def test_platform_host_requires_an_explicit_choice_for_two_memberships(enforced, app, db):
    left = _institute(db, "Harbor")
    right = _institute(db, "North")
    db.add(_serving(left, "harbor.edu"))
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    _member(db, left, user)
    _member(db, right, user)
    db.commit()
    waiting = client.get("/api/institute/me")
    assert waiting.status_code == 409
    assert waiting.json()["error"]["code"] == "INSTITUTE_SELECTION_REQUIRED"
    _choose(client, right.id)
    chosen = client.get("/api/institute/me?institute_id=" + str(left.id))
    assert chosen.status_code == 200
    assert chosen.json()["data"]["institute"]["id"] == str(right.id)
    conflict = _call(client, "GET", "http://harbor.edu/api/institute/me")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "INSTITUTE_CONTEXT_CONFLICT"


def test_revoked_and_single_membership(enforced, app, db):
    institute = _institute(db, "Harbor")
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    member = _member(db, institute, user)
    db.commit()
    assert client.get("/api/institute/me").status_code == 200
    member.status = "revoked"
    db.commit()
    assert client.get("/api/institute/me").status_code == 403
    member.status = "inactive"
    db.commit()
    assert client.get("/api/institute/me").status_code == 403


def test_stale_selection_is_not_replaced_with_another_membership(enforced, app, db):
    left = _institute(db, "Harbor")
    right = _institute(db, "North")
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    first = _member(db, left, user)
    _member(db, right, user)
    db.commit()
    _choose(client, left.id)
    first.status = "revoked"
    db.commit()
    response = client.get("/api/institute/me")
    assert response.status_code == 409
    assert str(right.id) not in response.text


def test_candidate_visibility_is_per_assignment(enforced, app, db):
    left = _institute(db, "Harbor")
    right = _institute(db, "North")
    student = _user(db, "sam@example.com")
    own = _assignment(db, left, "sam@example.com", student)
    other = _assignment(db, right, "sam@example.com", student)
    db.add_all([
        _serving(left, "harbor.edu"),
        _serving(right, "north.edu"),
    ])
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    _member(db, left, user)
    _member(db, right, user)
    db.commit()
    listed = _call(client, "GET", "http://harbor.edu/api/institute/students")
    assert listed.status_code == 200
    ids = [item["id"] for item in listed.json()["data"]["items"]]
    assert ids == [str(own.id)]
    assert listed.json()["data"]["total"] == 1
    detail = _call(client, "GET", f"http://harbor.edu/api/institute/students/{own.id}")
    hidden = _call(client, "GET", f"http://harbor.edu/api/institute/students/{other.id}")
    assert detail.status_code == 200
    assert hidden.status_code == 404
    assert "sam@example.com" not in hidden.text or hidden.json()["error"]["code"] == "NOT_FOUND"
    changed = _call(client, "POST", f"http://harbor.edu/api/institute/students/{other.id}/suspend", headers=csrf_headers(client),
    )
    removed = _call(client, "POST", f"http://harbor.edu/api/institute/students/{other.id}/release", headers=csrf_headers(client),
    )
    assert changed.status_code == removed.status_code == 404
    north = _call(client, "GET", "http://north.edu/api/institute/students")
    assert [item["id"] for item in north.json()["data"]["items"]] == [str(other.id)]
    exported = _call(client, "GET", "http://harbor.edu/api/institute/students/export")
    assert exported.status_code != 200
    with pytest.raises(Exception) as mixed:
        institute_service.assignments_for_institute(db, left, [own.id, other.id])
    assert mixed.value.status_code == 404


def test_student_detail_omits_documents_and_credentials(enforced, app, db):
    institute = _institute(db, "Harbor")
    student = _user(db, "sam@example.com")
    resume = Resume(
        user_id=student.id, name="CV", filename="cv.pdf", storage_path="secret/cv.pdf",
        file_type="pdf", file_size=10,
    )
    assignment = _assignment(db, institute, "sam@example.com", student)
    db.add(resume)
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    _member(db, institute, user)
    db.add(_serving(institute, "harbor.edu"))
    db.commit()
    detail = _call(client, "GET", f"http://harbor.edu/api/institute/students/{assignment.id}")
    assert detail.status_code == 200
    assert detail.json()["data"]["candidate"] is None
    assert "secret/cv.pdf" not in detail.text
    assert "password" not in detail.text.lower()
    with pytest.raises(Exception) as denied:
        resume_service.get_resume(db, user, resume.id)
    assert denied.value.status_code == 404


def test_internal_agent_stays_on_assignment_and_off_the_campus_host(enforced, app, db):
    candidate = _user(db, "sam@example.com")
    stranger = _user(db, "other@example.com")
    client = _login(app, db, "agent@example.com")
    agent = db.get(User, client.user_id)
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    link = StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=candidate.id, scope=StaffAssignmentScope.SUPPORT,
        status=StaffAssignmentStatus.ACTIVE,
    )
    db.add(link)
    institute = _institute(db, "Harbor")
    db.add(_serving(institute, "harbor.edu"))
    db.commit()
    assert client.get("/api/staff/me").status_code == 200
    assert client.get("/api/institute/me").status_code == 403
    assert _call(client, "GET", "http://harbor.edu/api/staff/me").status_code == 404
    assert client.get(f"/api/staff/candidates/{candidate.id}").status_code == 200
    denied = client.get(f"/api/staff/candidates/{stranger.id}")
    assert denied.status_code == 403
    link.status = StaffAssignmentStatus.REVOKED
    db.commit()
    assert client.get(f"/api/staff/candidates/{candidate.id}").status_code == 403
    assert client.get("/api/admin/analytics").status_code == 403


def test_super_admin_remains_central_and_is_not_an_institute_member(enforced, app, db):
    institute = _institute(db, "Harbor")
    db.add(_serving(institute, "harbor.edu"))
    client = _login(app, db, "boss@example.com")
    admin = db.get(User, client.user_id)
    admin.is_admin = True
    db.commit()
    assert client.get("/api/admin/analytics").status_code == 200
    assert client.get("/api/institute/me").status_code == 403
    campus = _call(client, "GET", "http://harbor.edu/api/admin/analytics")
    assert campus.status_code == 404
    member = _login(app, db, "dean@example.com")
    user = db.get(User, member.user_id)
    _member(db, institute, user)
    db.commit()
    assert member.get("/api/admin/analytics").status_code == 403


def test_logout_clears_the_host_only_selection_cookie(enforced, app, db):
    institute = _institute(db, "Harbor")
    client = _login(app, db, "dean@example.com")
    user = db.get(User, client.user_id)
    _member(db, institute, user)
    db.commit()
    _choose(client, institute.id)
    response = client.post("/api/auth/logout", headers=csrf_headers(client))
    assert response.status_code == 200
    cleared = response.headers.get("set-cookie", "")
    assert INSTITUTE_COOKIE in cleared
    assert "Domain=" not in cleared
    assert client.get("/api/auth/me").status_code == 401
