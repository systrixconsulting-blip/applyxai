"""Institute enquiry market: openings signal from past campus job searches."""

from fastapi.testclient import TestClient

from backend.app.core.security import hash_password
from backend.app.models import (
    Application,
    ApplicationStatus,
    AssignmentStatus,
    Institute,
    InstituteAssignment,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    Job,
    JobMatch,
    User,
)
from backend.app.services import institute_service
from backend.tests.conftest import PASSWORD


def _campus(db):
    user = User(email="enquiry-dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name="Enquiry Campus", email="enquiry@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active"))
    db.commit()
    return user, institute


def _student(db, institute, email):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    db.add(InstituteAssignment(
        institute_id=institute.id,
        candidate_email=email,
        student_user_id=user.id,
        status=AssignmentStatus.ACTIVE,
    ))
    db.flush()
    return user


def test_enquiry_market_matches_past_campus_jobs(db):
    _dean, institute = _campus(db)
    asha = _student(db, institute, "asha-enquiry@example.com")
    java = Job(
        platform="linkedin", external_id="java-1", title="Java Fresher Developer",
        company="Infosys", salary_max=450000, salary_currency="INR",
        required_skills=["Java", "Spring"],
    )
    python = Job(
        platform="naukri", external_id="py-1", title="Python Backend",
        company="Zoho", salary_max=800000, salary_currency="INR",
    )
    db.add_all([java, python])
    db.flush()
    db.add(Application(user_id=asha.id, job_id=java.id, status=ApplicationStatus.APPLIED))
    db.add(Application(user_id=asha.id, job_id=python.id, status=ApplicationStatus.DISCOVERED))
    db.add(JobMatch(user_id=asha.id, job_id=java.id, score=80, matched_at=java.discovered_at))
    db.commit()

    result = institute_service.enquiry_market_search(db, institute, "java fresher 2026")
    assert result["jobs_available"] >= 1
    assert result["applications_submitted"] == 1
    assert result["students_applied"] == 1
    assert result["max_package"]["amount"] == 450000
    assert any(row["company"] == "Infosys" for row in result["top_companies"])
    assert any("Java" in job["title"] for job in result["sample_jobs"])


def test_enquiry_market_api(app, db):
    dean, _institute = _campus(db)
    asha = _student(db, _institute, "api-enquiry@example.com")
    job = Job(platform="linkedin", external_id="java-api-1", title="Java Developer", company="TCS", salary_max=500000)
    db.add(job)
    db.flush()
    db.add(Application(user_id=asha.id, job_id=job.id, status=ApplicationStatus.APPLIED))
    db.commit()

    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": dean.email, "password": PASSWORD}).status_code == 200
    response = client.get("/api/institute/enquiry-market", params={"q": "java developer"})
    assert response.status_code == 200, response.text
    payload = response.json()["data"]
    assert payload["jobs_available"] >= 1
    assert payload["applications_submitted"] >= 1


def test_public_campus_enquiry_market_api(app, db, monkeypatch):
    _dean, institute = _campus(db)
    asha = _student(db, institute, "public-enquiry@example.com")
    job = Job(platform="linkedin", external_id="java-public-1", title="Java Developer", company="Infosys", salary_max=480000)
    db.add(job)
    db.flush()
    db.add(Application(user_id=asha.id, job_id=job.id, status=ApplicationStatus.APPLIED))
    db.commit()

    class _Resolution:
        outcome = "serving"
        institute_id = str(institute.id)
        hostname = "enquiry-campus.applyxai.test"

    monkeypatch.setattr(
        "backend.app.services.hostname_resolver.resolve_hostname",
        lambda *_args, **_kwargs: _Resolution(),
    )

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(
        "/api/site/campus/enquiry-market",
        params={"q": "java developer"},
        headers={"Host": "enquiry-campus.applyxai.test"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()["data"]
    assert payload["jobs_available"] >= 1
    assert payload["applications_submitted"] >= 1
