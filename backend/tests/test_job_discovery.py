"""Phase 9 discovery. Feeds are injected. LinkedIn and Naukri are not contacted."""

import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models import (
    Job, JobDiscoveryRun, JobMatch, JobSource, SearchConfig, StaffAssignmentScope, StaffAssignmentStatus,
    StaffCandidateAssignment, StaffMember, StaffMemberRole, User, UserProfile,
)
from backend.app.services import job_discovery, job_match
from backend.tests.conftest import PASSWORD, csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)
FEED = """<?xml version="1.0"?><rss><channel>
<item><guid>role-1</guid><title>Backend Engineer</title><company>Acme</company>
<description>Python Django Postgres</description><link>https://jobs.example.com/role-1?utm_source=feed</link>
<location>Bengaluru, India</location></item>
</channel></rss>"""


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)
    monkeypatch.setattr(settings, "JOB_DISCOVERY_ENABLED", False)
    job_discovery.reset_rate_limits()


def _user(db, email="ada@example.com"):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(user)
    db.flush()
    return user


def _source(db, key="board", enabled=True):
    row = JobSource(
        key=key, name=key, access_method="public_feed", permission_status="operator_recorded",
        authorization_status="approved", robots_decision="allow", enabled=enabled,
        review_due_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
        settings={"feed_url": "https://jobs.example.com/feed.xml"}, capabilities={"discover": True},
    )
    db.add(row)
    db.flush()
    return row


def _listing(**extra):
    raw = {
        "external_id": "role-1",
        "title": "Backend Engineer",
        "company": "Acme",
        "location": "Bengaluru, India",
        "job_url": "https://jobs.example.com/role-1",
        "description": "Python Django Postgres Redis Celery Flask",
        "required_skills": ["Python", "Django"],
        "employment_type": "Full-time",
        "work_setting": "Hybrid",
        "salary_min": 100000,
        "salary_max": 200000,
        "experience_min": 2,
        "experience_max": 5,
    }
    raw.update(extra)
    return raw


def test_normalization_and_blocked_hosts():
    record = job_discovery.normalize_listing(_listing(salary_min="nope", employment_type="Permanent", posted_at="yesterday"))
    assert record["salary_min"] is None
    assert record["employment_type"] == ""
    assert record["work_setting"] == "hybrid"
    assert record["city"] == "Bengaluru"
    assert record["country"] == "India"
    assert record["posted_at"] is None
    assert record["job_url"] == "https://jobs.example.com/role-1"
    assert job_discovery.normalize_url("https://jobs.example.com/role-1/?utm_source=x") == "https://jobs.example.com/role-1"
    assert job_discovery.host_blocked("https://www.linkedin.com/jobs")
    assert job_discovery.host_blocked("https://www.naukri.com/job")
    with pytest.raises(job_discovery.SourceFailure):
        job_discovery.normalize_listing({"title": "", "external_id": "x"})
    rows = job_discovery.parse_feed(FEED)
    assert rows[0]["external_id"] == "role-1"
    with pytest.raises(job_discovery.SourceFailure):
        job_discovery.parse_feed("<rss>")


def test_dedupe_conflict_and_uncertain_review(db):
    source = _source(db)
    other = _source(db, key="other")
    assert job_discovery.ingest_listing(db, source, _listing(), NOW) == "discovered"
    again = job_discovery.ingest_listing(db, source, _listing(title="Backend Engineer II", salary_min=180000), NOW)
    assert again == "updated"
    original = db.scalar(select(Job).where(Job.platform == "board"))
    assert original.title == "Backend Engineer II"
    assert original.salary_min == 180000
    original.salary_min = 100000
    duplicate = job_discovery.ingest_listing(db, other, _listing(external_id="copy", salary_min=900000), NOW)
    assert duplicate == "duplicate"
    db.flush()
    assert original.salary_min == 100000
    assert db.scalar(select(func.count()).select_from(Job).where(Job.listing_status == "duplicate")) == 1
    different = job_discovery.ingest_listing(
        db, other, _listing(external_id="sales", title="Account Executive", company="Acme",
                            description="quota pipeline enterprise sales crm", job_url="https://jobs.example.com/sales"),
        NOW,
    )
    assert different == "discovered"
    review = job_discovery.ingest_listing(
        db, other, _listing(
            external_id="near", title="Backend Engineer", company="Acme Ltd",
            description="Python Django Postgres Redis Celery Kafka",
            job_url="https://jobs.example.com/near",
        ),
        NOW,
    )
    assert review == "discovered"
    near = db.scalar(select(Job).where(Job.external_id == "near"))
    assert near.verification_status == "needs_review"
    assert near.canonical_job_id is None


def test_pipeline_retry_idempotency_expiry_and_recovery(db, monkeypatch):
    monkeypatch.setattr(settings, "JOB_DISCOVERY_CONCURRENCY", 1)
    source = _source(db)
    calls = {"n": 0}

    def flaky(url):
        calls["n"] += 1
        if calls["n"] == 1:
            raise job_discovery.SourceFailure("timeout", "timed out")
        return FEED

    failed = job_discovery.run_source(db, source, idempotency_key="run-0001", fetcher=flaky, now=NOW)
    assert failed.status == "failed"
    assert failed.failure_category == "timeout"
    kept = Job(platform="manual", external_id="keep", title="Keep", company="Acme", listing_status="active")
    db.add(kept)
    db.flush()
    job_discovery.recover_runs(db, NOW + timedelta(seconds=10))
    assert kept.listing_status == "active"
    failed.started_at = NOW - timedelta(minutes=5)
    failed.status = "running"
    assert job_discovery.recover_runs(db, NOW) == 1
    assert failed.failure_category == "timeout"
    assert kept.listing_status == "active"
    job_discovery.reset_rate_limits(db)
    done = job_discovery.run_source(db, source, idempotency_key="run-0002", fetcher=flaky, now=NOW)
    assert done.status == "completed"
    assert done.jobs_discovered == 1
    replay = job_discovery.run_source(db, source, idempotency_key="run-0002", fetcher=flaky, now=NOW)
    assert replay.id == done.id
    assert db.scalar(select(func.count()).select_from(Job).where(Job.platform == "board")) == 1
    expired = job_discovery.ingest_listing(
        db, source, _listing(
            external_id="old", title="Archived Designer", company="Northwind",
            description="print layout typography brand", job_url="https://jobs.example.com/old",
            expires_at="2020-01-01T00:00:00+00:00",
        ),
        NOW,
    )
    assert expired == "expired"
    removed = job_discovery.ingest_listing(
        db, source, _listing(
            external_id="gone", title="Retired Analyst", company="Contoso",
            description="spreadsheet forecasting audit", job_url="https://jobs.example.com/gone", available=False,
        ),
        NOW,
    )
    assert removed == "unavailable"
    source.enabled = False
    disabled = job_discovery.run_source(db, source, idempotency_key="run-0003", fetcher=flaky, now=NOW)
    assert disabled.failure_category == "source_disabled"
    source.enabled = True
    source.rate_limit_per_minute = 1
    job_discovery.reset_rate_limits(db)
    job_discovery.run_source(db, source, idempotency_key="run-0004", fetcher=lambda url: FEED, now=NOW)
    limited = job_discovery.run_source(db, source, idempotency_key="run-0005", fetcher=lambda url: FEED, now=NOW)
    assert limited.failure_category == "rate_limit"
    # Admin "Scrape now" bypasses the per-minute rate window.
    forced = job_discovery.run_source(
        db, source, idempotency_key="run-0005-force", fetcher=lambda url: FEED, now=NOW, force=True,
    )
    assert forced.status == "completed"
    assert forced.failure_category == ""
    busy = JobDiscoveryRun(source_id=source.id, status="running", idempotency_key="run-busy", started_at=NOW)
    source.run_lease_owner = "run-busy"
    source.run_lease_expires_at = NOW + timedelta(minutes=5)
    db.add(busy)
    db.flush()
    with pytest.raises(Exception) as blocked:
        job_discovery.run_source(db, source, idempotency_key="run-0006", fetcher=lambda url: FEED, now=NOW)
    assert blocked.value.status_code == 409
    assert job_discovery.scheduled_discover(db, fetcher=lambda url: FEED) == 0


def test_matching_authorization_and_catalogue(db):
    user = _user(db)
    other = _user(db, "other@example.com")
    db.add(UserProfile(
        user_id=user.id, skills=["Python"], experience_years=3, preferred_locations=["Bengaluru"],
        education=["B.Tech Computer Science"],
    ))
    db.add(SearchConfig(user_id=user.id, location="Bengaluru", salary_min=100000))
    source = _source(db)
    job_discovery.ingest_listing(db, source, _listing(education="B.Tech"), NOW)
    job_discovery.ingest_listing(
        db, source, _listing(external_id="junior", title="Junior Engineer", experience_min=8, experience_max=12,
                             job_url="https://jobs.example.com/junior", required_skills=["Go"], work_setting="Onsite",
                             location="London, UK"),
        NOW,
    )
    assert job_match.refresh_matches(db, user) == 2
    assert job_match.refresh_matches(db, user) == 2
    assert db.scalar(select(func.count()).select_from(JobMatch).where(JobMatch.user_id == user.id)) == 2
    matches = list(db.scalars(select(JobMatch).where(JobMatch.user_id == user.id)))
    assert any(row.matched_skills == ["python"] for row in matches)
    assert any("go" in (row.missing_skills or []) for row in matches)
    assert any(row.experience_compatibility == "mismatch" for row in matches)
    assert all("not a guarantee" in row.explanation for row in matches)
    blank = _user(db, "blank@example.com")
    empty = Job(
        platform="board", external_id="empty", title="Unknown", company="Acme", listing_status="active",
        required_skills=[], description="",
    )
    db.add(empty)
    db.flush()
    explained = job_match.explain_match(None, None, empty)
    assert explained["score"] == 0
    assert explained["experience_compatibility"] == "unknown"
    rows = db.scalars(job_match.catalogue_query(q="Backend", skill="Python")).all()
    assert len(rows) == 1
    assert all(row.canonical_job_id is None for row in rows)
    agent = _user(db, "agent@example.com")
    db.add(StaffMember(user_id=agent.id, role=StaffMemberRole.INTERNAL_AGENT))
    db.flush()
    with pytest.raises(Exception) as denied:
        job_match.refresh_for_staff(db, agent.id, user.id)
    assert denied.value.status_code == 403
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=user.id, scope=StaffAssignmentScope.SUPPORT,
        status=StaffAssignmentStatus.ACTIVE,
    ))
    db.flush()
    assert job_match.refresh_for_staff(db, agent.id, user.id) >= 1
    hidden = job_match.list_matches(db, user.id)[0]
    with pytest.raises(Exception) as missing:
        job_match.get_match(db, other.id, uuid.UUID(str(hidden["id"])))
    assert missing.value.status_code == 404


def test_admin_api_hides_secrets_and_blocks_unauthorized_sources(app, db, make_user, monkeypatch):
    monkeypatch.setattr(job_discovery, "fetch_robots_body", lambda url: "User-agent: *\nDisallow:\n")
    admin = make_user("boss@example.com", client=TestClient(app, raise_server_exceptions=False))
    boss = db.scalar(select(User).where(User.email == "boss@example.com"))
    boss.is_admin = True
    db.commit()
    candidate = make_user("ada@example.com", client=TestClient(app, raise_server_exceptions=False))
    assert candidate.get("/api/admin/job-sources").status_code == 403
    assert admin.post("/api/admin/job-sources", json={
        "key": "linkedin", "name": "LinkedIn", "feed_url": "https://jobs.example.com/feed.xml",
    }, headers=csrf_headers(admin)).status_code == 409
    created = admin.post("/api/admin/job-sources", json={
        "key": "campus", "name": "Campus", "feed_url": "https://jobs.example.com/feed.xml",
    }, headers=csrf_headers(admin))
    assert created.status_code == 200
    assert created.json()["data"]["enabled"] is False
    assert created.json()["data"]["authorization_status"] == "pending"
    assert created.json()["data"]["permission_status"] == "pending_review"
    secret = admin.post("/api/admin/job-sources/campus/credential", json={"secret": "super-secret-value"},
                        headers=csrf_headers(admin))
    assert secret.status_code == 200
    assert "super-secret-value" not in secret.text
    assert secret.json()["data"]["credential_configured"] is True
    listed = admin.get("/api/admin/job-sources")
    assert "super-secret-value" not in listed.text
    assert "ciphertext" not in listed.text
    assert admin.post("/api/admin/job-sources/linkedin/disable", headers=csrf_headers(admin)).status_code == 200
    assert admin.post("/api/admin/job-sources/linkedin/enable", headers=csrf_headers(admin)).status_code == 200
    assert admin.post("/api/admin/job-sources/campus/enable", headers=csrf_headers(admin)).status_code == 409
    approved = admin.post("/api/admin/job-sources/campus/approve", json={
        "permission_basis": "operator supplied a public feed",
        "terms_reference": "feed terms on file",
        "review_due_at": "2027-01-01T00:00:00Z",
    }, headers=csrf_headers(admin))
    assert approved.status_code == 200
    assert approved.json()["data"]["provider_verified"] is False
    assert approved.json()["data"]["permission_status"] == "operator_recorded"
    assert admin.post("/api/admin/job-sources/campus/enable", headers=csrf_headers(admin)).status_code == 200
    health = admin.get("/api/admin/job-sources/health")
    assert health.status_code == 200
    assert health.json()["data"]["discovery_enabled"] is False
    assert candidate.get("/api/jobs/catalogue", params={"page_size": 101}).status_code == 422
    source = db.scalar(select(JobSource).where(JobSource.key == "campus"))
    db.refresh(source)
    job_discovery.run_source(db, source, idempotency_key="api-run-01", fetcher=lambda url: FEED, now=NOW)
    db.commit()
    found = candidate.get("/api/jobs/catalogue", params={"q": "Backend"})
    assert found.status_code == 200
    assert found.json()["data"]["total"] == 1
    refreshed = candidate.post("/api/jobs/matches/refresh", headers=csrf_headers(candidate))
    assert refreshed.status_code == 200
    match_id = candidate.get("/api/jobs/matches").json()["data"]["items"][0]["id"]
    assert admin.get(f"/api/jobs/matches/{match_id}").status_code == 404


def test_builtin_manual_sources_list_all_boards(db):
    rows = job_discovery.list_sources(db)
    by_key = {row["key"]: row for row in rows}
    assert len(job_discovery.MANUAL_JOB_SOURCES) == 34
    assert set(by_key) == {key for key, _name, _url in job_discovery.MANUAL_JOB_SOURCES}
    for key, name, url in job_discovery.MANUAL_JOB_SOURCES:
        row = by_key[key]
        assert row["name"] == name
        assert row["authorized_url"] == url
        assert row["access_method"] == "browser_search"
        assert row["authorization_status"] == "approved"
        assert row["enabled"] is True
        assert row["capabilities"]["search_url"] == url
    assert by_key["linkedin"]["authorized_url"] == "https://www.linkedin.com/jobs/"
    assert by_key["naukri-campus"]["authorized_url"] == "https://www.naukri.com/campus/"
    assert by_key["indeed-india"]["authorized_url"] == "https://in.indeed.com/"
    # Admin can toggle any board off and back on, and seeding preserves the admin's choice.
    job_discovery.set_enabled(db, "indeed-india", False)
    job_discovery.ensure_builtin_sources(db)
    assert db.scalar(select(JobSource).where(JobSource.key == "indeed-india")).enabled is False
    # A built-in board cannot be overwritten as an automated RSS feed.
    with pytest.raises(Exception) as blocked:
        job_discovery.register_feed(db, key="indeed-india", name="Indeed India", feed_url="https://in.indeed.com/feed.xml")
    assert blocked.value.status_code == 409
    assert len(job_discovery.list_sources(db)) == 34


def test_board_scraper_extracts_jsonld_anchors_and_handles_blocks(db):
    from backend.app.services import board_scraper_service

    jsonld_html = """<html><head><script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Python Backend Engineer",
     "hiringOrganization":{"@type":"Organization","name":"Acme India"},
     "jobLocation":{"@type":"Place","address":{"addressLocality":"Bengaluru","addressCountry":"India"}},
     "description":"Python FastAPI Postgres role","url":"https://www.naukri.com/job-listings-123"}
    </script></head><body></body></html>"""
    anchor_html = """<html><body>
    <a href="/jobs/view/servicenow-admin-99">ServiceNow Admin at CloudCorp</a>
    <a href="/jobs/view/itsm-lead-55">ITSM Lead - Bangalore</a>
    <a href="/login">Login</a>
    </body></html>"""
    blocked_html = "<html><title>Just a moment...</title><body>cf-browser-verification</body></html>"

    def fake_fetch(url: str) -> str:
        if "naukri.com" in url:
            return jsonld_html
        if "indeed.com" in url:
            return anchor_html
        return blocked_html

    summary = board_scraper_service.scrape_all_enabled_boards(
        db,
        query="Python Engineer",
        location="Bengaluru",
        source_keys=["naukri", "indeed-india", "shine"],
        fetcher=fake_fetch,
    )
    assert summary["boards_checked"] == 3
    assert summary["boards_succeeded"] == 2
    assert summary["boards_blocked"] == 1
    assert summary["jobs_ingested"] == 3
    assert summary["jobs_found"] == 3
    assert summary["companies"] == ["Acme India", "CloudCorp"]
    assert {e["key"]: e["found"] for e in summary["per_source"]} == {"naukri": 1, "indeed-india": 2, "shine": 0}
    # Every employer the search turned up is saved and listed under admin Companies, applied to or not.
    from backend.app.core.pagination import PageParams
    from backend.app.models import CompanyDirectoryProfile
    from backend.app.services import admin_service

    saved = {p.company_name for p in db.scalars(select(CompanyDirectoryProfile))}
    assert {"Acme India", "CloudCorp"} <= saved
    # A board name or a city is never saved as an employer.
    assert not {"Indeed India", "Bangalore", "Naukri"} & saved
    listed = {row["company"]: row for row in admin_service.list_companies(db, PageParams(page=1, page_size=50))["items"]}
    assert listed["Acme India"]["jobs"] == 1 and listed["CloudCorp"]["jobs"] == 1
    assert not {"Indeed India", "Bangalore"} & set(listed)
    assert [j["title"] for j in admin_service.company_detail(db, "Acme India")["job_list"]] == ["Python Backend Engineer"]
    naukri_src = db.scalar(select(JobSource).where(JobSource.key == "naukri"))
    assert naukri_src.discovered_count >= 1 and naukri_src.last_success_at is not None
    shine_src = db.scalar(select(JobSource).where(JobSource.key == "shine"))
    assert shine_src.failure_count >= 1 and "blocked" in shine_src.last_error.lower()
    # Second run deduplicates existing jobs.
    again = board_scraper_service.scrape_all_enabled_boards(
        db, query="Python Engineer", location="Bengaluru", source_keys=["naukri"], fetcher=fake_fetch,
    )
    assert again["boards_succeeded"] == 1


def test_facebook_source_finds_hiring_posts_through_web_search(db, monkeypatch):
    from backend.app.core.errors import AppError
    from backend.app.services import board_scraper_service as scraper, firecrawl_client

    assert "facebook-jobs" in {key for key, _n, _u in job_discovery.MANUAL_JOB_SOURCES}
    url = job_discovery.build_search_url("facebook-jobs", query="ServiceNow Admin", location="Bangalore")
    assert url.startswith("https://www.facebook.com/search/posts/") and "ServiceNow" in url

    seen_queries: list[str] = []

    def fake_search(query, *, limit=10, db=None):
        seen_queries.append(query)
        return [
            {"url": "https://www.facebook.com/groups/itjobs/posts/123", "title": "ServiceNow Admin hiring in Bangalore | Facebook",
             "description": "We are hiring a ServiceNow Administrator, 3+ years. Apply by DM."},
            {"url": "https://www.facebook.com/somepage/posts/999", "title": "Facebook", "description": "Happy diwali to all"},
            {"url": "https://example.com/not-facebook", "title": "Hiring now", "description": "hiring"},
        ]

    monkeypatch.setattr(firecrawl_client, "search_web", fake_search)
    listings, err = scraper.search_facebook_jobs(db, query="ServiceNow Admin", location="Bangalore")
    assert err == "" and [i["title"] for i in listings] == ["ServiceNow Admin hiring in Bangalore"]
    assert listings[0]["job_url"].endswith("/groups/itjobs/posts/123") and listings[0]["company"] == ""
    assert all(q.startswith("site:facebook.com") and "ServiceNow Admin" in q for q in seen_queries)
    # An employer named in the post title is kept; "We are hiring" and other generic openers are not employers.
    assert scraper._facebook_company("Lancesoft Hiring ServiceNow QA Engineer in Bangalore") == "Lancesoft"
    assert scraper._facebook_company("Job Alert. IBM is hiring. Note: for experienced") == "IBM"
    assert scraper._facebook_company("We are hiring ServiceNow Admin") == ""

    # Through the full scrape the post is ingested as a job under the Facebook source, with no company recorded.
    summary = scraper.scrape_all_enabled_boards(
        db, query="ServiceNow Admin", location="Bangalore", source_keys=["facebook-jobs"], fetcher=lambda u: "",
    )
    entry = summary["per_source"][0]
    assert entry["key"] == "facebook-jobs" and entry["status"] == "ok" and entry["found"] == 1 and entry["ingested"] == 1
    assert db.scalar(select(Job).where(Job.platform == "facebook-jobs")) is not None

    # Without a Firecrawl key the source reports why instead of failing the whole search.
    def no_key(query, *, limit=10, db=None):
        raise AppError("FIRECRAWL_NOT_CONFIGURED", "Add a Firecrawl API key.", 503)

    monkeypatch.setattr(firecrawl_client, "search_web", no_key)
    blocked = scraper.scrape_all_enabled_boards(db, query="x", source_keys=["facebook-jobs"], fetcher=lambda u: "")
    assert blocked["boards_blocked"] == 1 and "Firecrawl" in blocked["per_source"][0]["error"]


def test_local_catalogue_throughput(db):
    source = _source(db)
    started = time.perf_counter()
    for index in range(200):
        job_discovery.ingest_listing(db, source, _listing(
            external_id=f"bulk-{index}", title=f"Role {index}", company=f"Company {index}",
            job_url=f"https://jobs.example.com/bulk-{index}", description=f"unique duties {index}",
        ), NOW)
    db.flush()
    rows, = db.execute(select(func.count()).select_from(Job).where(Job.platform == "board")).one()
    listed = db.scalars(job_match.catalogue_query(q="Role").limit(20)).all()
    elapsed = time.perf_counter() - started
    assert rows == 200
    assert len(listed) == 20
    assert elapsed < 5
