from __future__ import annotations

from backend.app.core.pagination import PageParams
from backend.app.services import admin_service, company_directory_service as directory
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)
from backend.tests.test_job_verification import _job, no_network  # noqa: F401  (autouse fixture)


def test_record_details_fills_blanks_but_never_overwrites(db):
    directory.record_details(db, "Barri Financial Group", website="https://barrigroup.example", location="Bangalore")
    directory.record_details(db, "Barri Financial Group", website="https://other.example", location="Mumbai", about="A financial group.")
    profile = directory.get_profile(db, "Barri Financial Group")
    db.commit()
    assert profile.website == "https://barrigroup.example" and profile.location == "Bangalore"
    assert profile.about == "A financial group."


def test_own_site_rejects_job_boards_and_social(db):
    assert directory.own_site_from_url("https://www.linkedin.com/company/x") == ""
    assert directory.own_site_from_url("https://www.naukri.com/x") == ""
    assert directory.own_site_from_url("https://careers.barrifinance.com/jobs") == "https://careers.barrifinance.com"


def test_company_listing_carries_website_and_location(db):
    _job(db, title="Data Engineer", company="Barri Financial Group", location="Bangalore Urban, Karnataka, India")
    db.commit()
    directory.record_details(db, "Barri Financial Group", website="https://barrigroup.example", location="Bangalore")
    db.commit()
    data = admin_service.list_companies(db, PageParams(1, 50), q="barri")
    assert data["total"] == 1
    row = data["items"][0]
    assert row["website"] == "https://barrigroup.example" and row["location"] == "Bangalore"


def test_job_detail_uses_the_directory_website(alice, db):  # noqa: F811
    from backend.app.services import pipeline_service

    job = _job(db, title="Data Engineer", company="Barri Financial Group")
    db.commit()
    directory.record_details(db, "Barri Financial Group", website="https://barrigroup.example")
    db.commit()
    fields = pipeline_service.posting_fields(db, job)
    assert fields["employer_website"] == "https://barrigroup.example"


def test_import_companies_from_jobs_adds_each_employer_once(db):
    _job(db, title="Data Engineer", company="Barri Financial Group", location="Bangalore")
    _job(db, title="Analyst", company="Barri Financial Group", location="Bangalore")
    _job(db, title="Dev", company="Acme Labs", location="Pune")
    db.commit()
    first = admin_service.import_companies_from_jobs(db, include_job_sources=False)
    assert first["from_jobs"]["found"] == 2 and first["from_jobs"]["created"] == 2
    assert directory.get_profile(db, "Acme Labs").location == "Pune"
    again = admin_service.import_companies_from_jobs(db, include_job_sources=False)
    assert again["created"] == 0 and again["from_jobs"]["created"] == 0


def test_import_companies_from_job_sources_adds_career_page_employers(db):
    from backend.app.models import JobSource
    from backend.app.services import job_discovery

    source = job_discovery.register_feed(
        db,
        key="co-mlympix",
        name="MLYMPIX careers",
        feed_url="https://mlympix.example/careers",
        access_method="browser_search",
    )
    source.settings = {
        "corporate_website": "https://mlympix.example",
        "industry": "Software",
        "target_cities": "Bengaluru",
    }
    source.authorized_url = "https://mlympix.example/careers"
    db.commit()

    out = admin_service.import_companies_from_job_sources(db)
    assert out["created"] == 1
    profile = directory.get_profile(db, "MLYMPIX")
    assert profile is not None
    assert profile.website == "https://mlympix.example"
    assert profile.location == "Bengaluru"
    again = admin_service.import_companies_from_job_sources(db)
    assert again["created"] == 0 and again["updated"] >= 1


def test_bulk_hr_profiling_queues_unprofiled_companies(db, monkeypatch):
    import pytest

    from backend.app.core.errors import AppError

    directory.get_or_create_profile(db, "MLYMPIX")
    _job(db, title="Engineer", company="Acme Labs", location="Pune")
    db.commit()

    monkeypatch.setattr(
        "backend.app.services.platform_settings_service.get_effective_firecrawl_api_key",
        lambda _db: "",
    )
    with pytest.raises(AppError) as raised:
        admin_service.enrich_companies_bulk(db, limit=5)
    assert raised.value.code == "FIRECRAWL_DISABLED"

    scheduled: list[str] = []

    def fake_bulk(_db, names, *, force=False):
        scheduled.extend(names)
        return {"queued": list(names), "skipped_ready": 0, "skipped_running": 0}

    monkeypatch.setattr(
        "backend.app.services.platform_settings_service.get_effective_firecrawl_api_key",
        lambda _db: "fc-test",
    )
    monkeypatch.setattr(
        "backend.app.services.company_directory_service.schedule_enrichment_bulk",
        fake_bulk,
    )
    monkeypatch.setattr(directory, "_firecrawl_ready", lambda _db: True)

    out = admin_service.enrich_companies_bulk(db, limit=None, background=False)
    assert out["queued"] >= 1
    assert out["scanned"] >= out["queued"]
    assert scheduled
    assert "Queued HR profiling" in out["message"]

    started = admin_service.enrich_companies_bulk(db, limit=None, background=True)
    assert started["background"] is True
    assert "background" in started["message"].lower()


def test_company_detail_includes_directory_location_trust_and_portals(db):
    from datetime import datetime, timezone

    from backend.app.models.portal import CompanyTrust, EmployerPortal
    from backend.app.services.job_discovery import company_key

    directory.record_details(
        db, "MLYMPIX", website="https://mlympix.example", location="Bengaluru", industry="Software company",
        about="Imported from software-company-in-bengaluru-karnataka-india.csv",
    )
    key = company_key("MLYMPIX")
    db.add(CompanyTrust(
        company_key=key, company_name="MLYMPIX", company_domain="mlympix.example",
        verdict="review", trust_score=40, summary="Needs a closer look.", checked_at=datetime.now(timezone.utc),
    ))
    db.add(EmployerPortal(
        host="careers.mlympix.example", company_key=key, company_name="MLYMPIX",
        ats_type="greenhouse", career_url="https://careers.mlympix.example", status="discovered",
    ))
    db.commit()

    detail = admin_service.company_detail(db, "MLYMPIX")
    assert detail["company"] == "MLYMPIX"
    assert detail["location"] == "Bengaluru"
    assert detail["website"] == "https://mlympix.example"
    assert detail["industry"] == "Software company"
    assert detail["trust"]["verdict"] == "review" and detail["trust"]["trust_score"] == 40
    assert len(detail["portals"]) == 1 and detail["portals"][0]["host"] == "careers.mlympix.example"
