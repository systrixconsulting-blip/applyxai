from unittest.mock import patch

import pytest

from backend.app.services import company_directory_service, company_web_profiler


@pytest.fixture
def db_session(db):
    return db


def test_enrich_merges_contacts_from_web_profiler(db_session):
    profile = company_directory_service.get_or_create_profile(db_session, "Jobgether")
    company_directory_service.record_details(
        db_session,
        "Jobgether",
        website="https://jobgether.example",
        schedule_followups=False,
    )
    db_session.commit()

    fake = company_web_profiler.ProfilerResult(
        pages=[
            company_web_profiler.PageDoc(
                url="https://jobgether.example/careers",
                title="Careers",
                text="Contact hr@jobgether.com for roles. Recruiter Jane Doe · jane.doe@jobgether.com · +1 555 010 9999",
                kind="website",
            )
        ],
        contacts=[
            {
                "name": "Jane Doe",
                "email": "jane.doe@jobgether.com",
                "phone": "+1 555 010 9999",
                "role": "Recruiter",
                "link": "",
                "sources": [{"url": "https://jobgether.example/careers", "title": "Careers"}],
            },
            {
                "name": "",
                "email": "hr@jobgether.com",
                "phone": "",
                "role": "",
                "link": "",
                "sources": [{"url": "https://jobgether.example/careers", "title": "Careers"}],
            },
        ],
        source_pages=[{"url": "https://jobgether.example/careers", "title": "Careers"}],
        job_links=[],
        warnings=[],
        website="https://jobgether.example",
        about="",
        location="",
    )

    with patch.object(company_web_profiler, "run", return_value=fake):
        with patch(
            "backend.app.services.company_intelligence.extract_intelligence",
            return_value={"basic": {}, "locations": {}, "careers": {}, "ats": {}, "coverage": {"filled": 0, "total": 10}},
        ):
            company_directory_service.enrich_profile(db_session, "Jobgether")
    db_session.commit()

    assert profile.status == "ready"
    emails = {c.get("email") for c in profile.contacts}
    assert "hr@jobgether.com" in emails or "jane.doe@jobgether.com" in emails
    assert profile.source_pages
