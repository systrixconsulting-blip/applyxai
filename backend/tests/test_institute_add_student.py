"""Adding a student directly: the institute records the candidate and sets the login."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.security import hash_password
from backend.app.models import (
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
    User,
    UserProfile,
)
from backend.app.services import domain_names, institute_service
from backend.tests.conftest import PASSWORD, csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)
DETAILS = {
    "gender": "female", "date_of_birth": "2004-05-17", "street": "12 Lake Road", "city": "Pune",
    "state": "Maharashtra", "postal_code": "411001", "course": "BCA", "batch": "2024-27",
    "roll_number": "BCA-0142", "qualification": "Higher secondary", "field_of_study": "Science",
    "institution": "St Mary's College", "passing_year": "2024", "guardian_name": "Ravi Kulkarni",
    "guardian_phone": "+91 98765 43210",
}


def _campus(app, db):
    user = User(email="dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active"))
    db.commit()
    institute_service.grant_plan(db, institute, "campus_it_fresher", 1)
    db.commit()
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": user.email, "password": PASSWORD}).status_code == 200
    return client, institute


def _add(client, **body):
    payload = {"name": "Asha Kulkarni", "phone": "9876543210", "email": "asha@example.com", **body}
    return client.post("/api/institute/students/invite", json=payload, headers=csrf_headers(client))


def test_institute_sets_the_password_and_the_candidate_is_emailed_the_login(app, db, outbox):
    client, institute = _campus(app, db)
    response = _add(client, password="Harbor#Asha2026", details=DETAILS)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["account_created"] is True
    assert data["assignment"]["details"]["roll_number"] == "BCA-0142"
    assert data["assignment"]["details"]["date_of_birth"] == "2004-05-17"

    mail = next(e for e in outbox.sent if e.to == "asha@example.com")
    assert "asha@example.com" in mail.body and "Harbor#Asha2026" in mail.body

    student = TestClient(app, raise_server_exceptions=False)
    assert student.post("/api/auth/login", json={"email": "asha@example.com", "password": "Harbor#Asha2026"}).status_code == 200


def test_a_generated_password_is_used_when_none_is_set(app, db, outbox):
    client, _institute = _campus(app, db)
    assert _add(client).status_code == 200
    mail = next(e for e in outbox.sent if e.to == "asha@example.com")
    password = next(line.split("Password:", 1)[1].strip() for line in mail.body.splitlines() if "Password:" in line)
    assert len(password) >= 10
    student = TestClient(app, raise_server_exceptions=False)
    assert student.post("/api/auth/login", json={"email": "asha@example.com", "password": password}).status_code == 200


def test_the_new_account_starts_with_what_the_campus_recorded(app, db):
    client, _institute = _campus(app, db)
    assert _add(client, password="Harbor#Asha2026", details=DETAILS).status_code == 200
    user = db.scalar(select(User).where(User.email == "asha@example.com"))
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
    assert (user.first_name, user.last_name) == ("Asha", "Kulkarni")
    assert profile.phone == "9876543210"
    assert profile.master_data["personal"]["city"] == "Pune"
    assert profile.master_data["personal"]["gender"] == "female"
    assert profile.education[0]["school"] == "St Mary's College"
    assert profile.education[0]["end_year"] == "2024"
    assert profile.preferred_locations == ["Pune"]


def test_an_existing_account_keeps_its_own_password(app, db, outbox):
    client, _institute = _campus(app, db)
    db.add(User(email="asha@example.com", password_hash=hash_password(PASSWORD), is_verified=True))
    db.commit()
    response = _add(client, password="Harbor#Asha2026", details={"course": "BCA"})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["account_created"] is False
    assert response.json()["data"]["assignment"]["details"] == {"course": "BCA"}
    assert not any("Harbor#Asha2026" in e.body for e in outbox.sent)
    student = TestClient(app, raise_server_exceptions=False)
    assert student.post("/api/auth/login", json={"email": "asha@example.com", "password": PASSWORD}).status_code == 200
    assert student.post("/api/auth/logout", headers=csrf_headers(student)).status_code in (200, 204, 403)


@pytest.mark.parametrize("password", ["short", "aaaaaaaaaaaa", " leading-space-1"])
def test_weak_passwords_are_refused(app, db, password):
    client, _institute = _campus(app, db)
    assert _add(client, password=password).status_code == 422


def test_student_fee_includes_gst_and_a_ten_percent_advance(app, db):
    client, _institute = _campus(app, db)
    response = _add(client, details={"fee_category": "it_up_to_5"})
    assert response.status_code == 200, response.text
    details = response.json()["data"]["assignment"]["details"]
    assert details["fee_rupees"] == "150000"
    assert details["gst_rupees"] == "27000"
    assert details["total_rupees"] == "177000"
    assert details["advance_rupees"] == "17700"
    refused = _add(client, email="other@example.com", details={"fee_category": "intern"})
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "INVALID_DETAILS"


@pytest.mark.parametrize("details,message", [
    ({"date_of_birth": "2999-01-01"}, "date of birth"),
    ({"date_of_birth": "17/05/2004"}, "YYYY-MM-DD"),
    ({"gender": "robot"}, "gender"),
    ({"passing_year": "20x4"}, "passing year"),
    ({"guardian_phone": "abc"}, "guardian phone"),
])
def test_bad_candidate_details_are_refused_with_a_reason(app, db, details, message):
    client, _institute = _campus(app, db)
    response = _add(client, details=details)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_DETAILS"
    assert message in response.json()["error"]["message"]
    assert db.scalar(select(User).where(User.email == "asha@example.com")) is None


def test_the_email_points_at_the_campus_address_when_it_is_serving(app, db, outbox):
    client, institute = _campus(app, db)
    hostname = f"harbor.{domain_names.PLATFORM_ZONE}"
    db.add(InstituteDomain(
        institute_id=institute.id, hostname=hostname, domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.NOT_REQUIRED, is_active=True, is_primary=True, verified_at=NOW, activated_at=NOW,
    ))
    db.commit()
    assert _add(client, password="Harbor#Asha2026").status_code == 200
    mail = next(e for e in outbox.sent if e.to == "asha@example.com")
    assert f"{hostname}/login" in mail.body


def test_a_student_added_this_way_can_sign_in_on_the_campus_address(app, db):
    client, institute = _campus(app, db)
    db.add(InstituteDomain(
        institute_id=institute.id, hostname="harbor.edu.in", domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFIED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=True, verified_at=NOW, activated_at=NOW,
    ))
    db.commit()
    assert _add(client, password="Harbor#Asha2026").status_code == 200
    on_campus = TestClient(app, base_url="http://harbor.edu.in", raise_server_exceptions=False)
    assert on_campus.post("/api/auth/login", json={"email": "asha@example.com", "password": "Harbor#Asha2026"}).status_code == 200
    stranger = User(email="other@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(stranger)
    db.commit()
    blocked = TestClient(app, base_url="http://harbor.edu.in", raise_server_exceptions=False)
    assert blocked.post("/api/auth/login", json={"email": "other@example.com", "password": PASSWORD}).status_code == 403


def test_the_detail_view_shows_what_was_recorded(app, db):
    client, institute = _campus(app, db)
    added = _add(client, password="Harbor#Asha2026", details=DETAILS).json()["data"]["assignment"]
    detail = client.get(f"/api/institute/students/{added['id']}").json()["data"]["assignment"]
    assert detail["details"]["course"] == "BCA" and detail["details"]["guardian_name"] == "Ravi Kulkarni"
    assert db.scalar(select(InstituteAssignment).where(InstituteAssignment.candidate_email == "asha@example.com")).details["city"] == "Pune"
