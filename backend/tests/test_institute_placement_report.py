"""Institute placement report: applications submitted for campus students."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.app.core.security import hash_password
from backend.app.models import (
    Application,
    ApplicationStatus,
    AssignmentStatus,
    CandidateInterview,
    CandidateOffer,
    Institute,
    InstituteAssignment,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    Job,
    User,
)
from backend.app.services import institute_service
from backend.tests.conftest import PASSWORD

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


def _campus(db):
    user = User(email="dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active"))
    db.commit()
    return user, institute


def _student(db, institute, email, *, status=AssignmentStatus.ACTIVE):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    db.add(InstituteAssignment(
        institute_id=institute.id,
        candidate_email=email,
        student_user_id=user.id,
        status=status,
    ))
    db.flush()
    return user


def _job(db, external_id, title, company):
    job = Job(platform="linkedin", external_id=external_id, title=title, company=company)
    db.add(job)
    db.flush()
    return job


def _application(db, user, job, status, *, applied_at=None):
    db.add(Application(user_id=user.id, job_id=job.id, status=status, applied_at=applied_at))
    db.flush()


def test_placement_report_counts_only_active_students_applications(db):
    _dean, institute = _campus(db)
    asha = _student(db, institute, "asha@example.com")
    sam = _student(db, institute, "sam@example.com")
    released = _student(db, institute, "old@example.com", status=AssignmentStatus.RELEASED)

    acme = _job(db, "ext-acme-1", "Frontend Engineer", "Acme")
    globex = _job(db, "ext-globex-1", "Backend Engineer", "Globex")
    initech = _job(db, "ext-initech-1", "QA Engineer", "Initech")
    umbrella = _job(db, "ext-umbrella-1", "Support Engineer", "Umbrella")

    _application(db, asha, acme, ApplicationStatus.APPLIED, applied_at=NOW)
    _application(db, asha, globex, ApplicationStatus.APPLIED, applied_at=NOW)
    _application(db, asha, initech, ApplicationStatus.FAILED)
    _application(db, asha, umbrella, ApplicationStatus.DISCOVERED)
    # A released student's applications must not leak into the report.
    _application(db, released, acme, ApplicationStatus.APPLIED, applied_at=NOW)
    db.commit()

    placement = institute_service.reports(db, institute)["placement"]

    assert placement["students"] == 2
    assert placement["students_applied"] == 1
    assert placement["students_with_applications"] == 1
    assert placement["applied"] == 2
    assert placement["failed"] == 1
    assert placement["searched"] == 4
    assert placement["success_rate"] == round(2 / 3, 4)
    assert placement["average_applications_per_student"] == 1.0
    assert placement["applications_by_status"]["applied"] == 2
    assert placement["applications_by_status"]["failed"] == 1
    assert placement["applications_by_status"]["discovered"] == 1

    companies = {row["company"]: row for row in placement["top_companies"]}
    assert companies["Acme"] == {"company": "Acme", "applied": 1, "students": 1}
    assert companies["Globex"]["applied"] == 1

    per_student = {row["email"]: row for row in placement["per_student"]}
    assert per_student["asha@example.com"]["applied"] == 2
    assert per_student["asha@example.com"]["searched"] == 4
    assert per_student["sam@example.com"]["applied"] == 0
    assert per_student["sam@example.com"]["success_rate"] is None
    # Most active applicant first.
    assert placement["per_student"][0]["email"] == "asha@example.com"

    recent = placement["recent_applications"]
    assert len(recent) == 4
    assert {row["job_title"] for row in recent} == {
        "Frontend Engineer", "Backend Engineer", "QA Engineer", "Support Engineer",
    }
    assert all(row["student_email"] == "asha@example.com" for row in recent)
    assert all(row["student_email"] != "old@example.com" for row in recent)


def test_placement_report_is_empty_without_students(db):
    _dean, institute = _campus(db)
    placement = institute_service.reports(db, institute)["placement"]
    assert placement["students"] == 0
    assert placement["applied"] == 0
    assert placement["success_rate"] is None
    assert placement["top_companies"] == []
    assert placement["per_student"] == []
    assert placement["recent_applications"] == []
    assert len(placement["daily"]) == 30


def test_reports_endpoint_serves_the_placement_report(app, db):
    dean, institute = _campus(db)
    asha = _student(db, institute, "asha@example.com")
    acme = _job(db, "ext-acme-9", "Frontend Engineer", "Acme")
    _application(db, asha, acme, ApplicationStatus.APPLIED, applied_at=NOW)
    db.commit()

    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": dean.email, "password": PASSWORD}).status_code == 200
    response = client.get("/api/institute/reports")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    # Existing consumers keep working.
    assert "seats" in data and "assignments_by_status" in data
    assert data["placement"]["applied"] == 1
    assert data["placement"]["top_companies"][0]["company"] == "Acme"


def test_dashboard_includes_global_placement_stats(app, db):
    dean, institute = _campus(db)
    asha = _student(db, institute, "asha@example.com")
    _student(db, institute, "sam@example.com")
    acme = _job(db, "ext-acme-dash", "Frontend Engineer", "Acme")
    globex = _job(db, "ext-globex-dash", "Backend Engineer", "Globex")
    _application(db, asha, acme, ApplicationStatus.APPLIED, applied_at=NOW)
    _application(db, asha, globex, ApplicationStatus.DISCOVERED)
    db.add(CandidateInterview(user_id=asha.id, job_title="Frontend Engineer", company="Acme", status="scheduled"))
    db.add(CandidateOffer(user_id=asha.id, job_title="Frontend Engineer", company="Acme", status="offered"))
    db.commit()

    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": dean.email, "password": PASSWORD}).status_code == 200
    response = client.get("/api/institute/dashboard")
    assert response.status_code == 200, response.text
    stats = response.json()["data"]["placement_stats"]
    # Companies + jobs are platform-wide sourced inventory, not campus-only.
    assert stats["companies"] >= 2
    assert stats["jobs"] >= 2
    assert stats["job_sources"] >= 0
    assert stats["candidates"] == 2
    assert stats["applications"] == 1
    assert stats["interviews"] == 1
    assert stats["job_offers"] == 1
