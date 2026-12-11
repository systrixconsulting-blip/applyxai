"""No-registration company sources: JD-tailored resume + auto-apply path helpers."""

from backend.app.core.database import SessionLocal
from backend.app.models import Job
from backend.app.services import application_preparation_service as prep
from backend.app.services import job_brief_service, job_source_instructions


def test_company_career_platform_does_not_require_board_login(db):
    assert job_source_instructions.board_login_required_for_platform(db, "naukri") is True
    assert job_source_instructions.board_login_required_for_platform(db, "linkedin") is True
    assert job_source_instructions.board_login_required_for_platform(db, "co-acme-corp") is False
    tip = job_source_instructions.instructions_for_platform(db, "co-acme-corp")
    assert tip["registration_category"] == "not_required"
    assert "portal" in tip["apply_modes"] or "mail" in tip["apply_modes"]


def test_jd_package_reorders_skills_and_marks_tailored(db, make_user):
    from backend.app.models import UserProfile
    from sqlalchemy import select

    client = make_user("jd-tailor@example.com")
    user = client.user if hasattr(client, "user") else None
    if user is None:
        from backend.app.models import User
        user = db.scalar(select(User).where(User.email == "jd-tailor@example.com"))
    profile = UserProfile(
        user_id=user.id,
        skills=["Cooking", "Python", "Django", "Excel"],
        summary="Engineer with Python and Django experience.",
    )
    db.add(profile)
    job = Job(
        platform="co-example",
        external_id="jd1",
        title="Python Developer",
        company="Example",
        description="We need Python and Django for our API team.",
        required_skills=["Python", "Django"],
        listing_status="active",
        job_url="https://example.com/careers/1",
    )
    db.add(job)
    db.commit()
    package, provider, live = prep._package(db, profile, job)
    assert package["jd_tailored"] is True
    assert package["relevant_skills"][:2] == ["Python", "Django"]
    text = prep._resume_text(profile, job, None, user=user, package=package)
    assert "Python" in text and "Target role: Python Developer" in text


def test_hiring_email_and_board_login_helpers(db):
    job = Job(
        platform="co-mailco",
        external_id="m1",
        title="Engineer",
        company="MailCo",
        published_contacts=[{"email": "jobs@mailco.example"}],
        application_url="mailto:hr@mailco.example",
        listing_status="active",
        job_url="https://mailco.example/jobs/1",
    )
    assert job_brief_service._hiring_email(job) == "jobs@mailco.example"
    assert job_brief_service._board_login_required(db, job) is False


def test_no_registration_source_is_ready_to_apply_without_login(db, make_user):
    """When registration is not required, vault login is not a gate — apply uses job URL path."""
    from backend.app.services import job_login_service, job_source_instructions

    tip = {
        **job_source_instructions.DEFAULT_CAREER_PAGE,
        "login_required_to_search": False,
        "login_required_to_apply": False,
    }
    view = job_login_service._view(
        "co-open-careers",
        "Open Careers",
        None,
        include_username=False,
        include_site_urls=False,
        custom=False,
        instructions=tip,
    )
    assert view["registration_required"] is False
    assert view["registration_category"] == "not_required"
    assert view["ready_to_apply"] is True
    assert view["auto_signup_supported"] is False
    assert view["added"] is False
