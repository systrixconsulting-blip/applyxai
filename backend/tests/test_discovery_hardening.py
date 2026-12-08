"""Phase 9.1 feed destination checks, approval, leases, and dedupe."""

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from alembic import command
from alembic.config import Config
from pathlib import Path
from sqlalchemy import create_engine, inspect, text

from backend.app.core.database import build_engine
from backend.app.models import Job, JobFieldChange, JobSource
from backend.app.services import job_discovery, job_match
from backend.app.services.outbound_fetch import SourceFailure, address_forbidden, fetch_text
from backend.tests.test_job_discovery import NOW, _listing, _source, _user

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def _open_ok(scheme, ip, port, host, path, timeout):
    return 200, {}, b"<rss></rss>"


def test_private_and_reserved_destinations_are_rejected():
    blocked = [
        "http://127.0.0.1/feed",
        "http://10.1.2.3/feed",
        "http://192.168.1.8/feed",
        "http://172.16.4.4/feed",
        "http://169.254.169.254/latest",
        "http://[::1]/feed",
        "http://[fe80::1]/feed",
        "http://[fc00::1]/feed",
        "http://[fd00:ec2::254]/",
        "https://metadata.google.internal/computeMetadata/",
        "http://jobs.example.com:8080/feed",
        "https://user:secret@jobs.example.com/feed",
        "ftp://jobs.example.com/feed",
    ]
    for url in blocked:
        with pytest.raises(SourceFailure):
            fetch_text(url, resolver=lambda host: ["93.184.216.34"], opener=_open_ok)
    assert address_forbidden("8.8.8.8") is False
    assert address_forbidden("2001:4860:4860::8888") is False
    assert address_forbidden("224.0.0.1") is True
    assert address_forbidden("240.0.0.1") is True
    assert address_forbidden("192.0.2.10") is True


def test_dns_rebinding_and_redirects_use_the_checked_address():
    calls = []

    def resolver(host):
        resolver.count += 1
        if resolver.count > 1:
            return ["127.0.0.1"]
        return ["93.184.216.34"]

    resolver.count = 0

    def opener(scheme, ip, port, host, path, timeout):
        calls.append((ip, path))
        if path == "/feed":
            return 302, {"location": "http://169.254.169.254/latest/meta-data"}, b""
        return 200, {}, b"ok"

    with pytest.raises(SourceFailure):
        fetch_text("https://jobs.example.com/feed", resolver=resolver, opener=opener)
    assert calls == [("93.184.216.34", "/feed")]
    assert resolver.count == 1

    def mixed(host):
        return ["93.184.216.34", "10.0.0.8"]

    with pytest.raises(SourceFailure):
        fetch_text("https://jobs.example.com/feed", resolver=mixed, opener=_open_ok)


def test_oversized_and_malicious_xml_are_rejected():
    def huge(scheme, ip, port, host, path, timeout):
        return 200, {}, b"x" * 1_000_001

    with pytest.raises(SourceFailure):
        fetch_text("https://jobs.example.com/feed", resolver=lambda host: ["93.184.216.34"], opener=huge)
    with pytest.raises(SourceFailure):
        job_discovery.parse_feed("<rss>")
    with pytest.raises(SourceFailure):
        job_discovery.parse_feed('<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><rss>&xxe;</rss>')
    bomb = "<!DOCTYPE bomb [<!ENTITY a 'aaaa'><!ENTITY b '&a;&a;'>]><rss>&b;</rss>"
    with pytest.raises(SourceFailure):
        job_discovery.parse_feed(bomb)


def test_robots_and_unapproved_enablement(db):
    source = _source(db, enabled=False)
    source.authorization_status = "pending"
    source.robots_decision = "unchecked"
    db.flush()
    with pytest.raises(Exception) as denied:
        job_discovery.set_enabled(db, source.key, True, robots_fetcher=lambda url: "User-agent: *\nDisallow:\n")
    assert denied.value.status_code == 409
    job_discovery.approve_source(
        db, source.key, _user(db, "admin-approve@example.com").id,
        permission_basis="operator supplied feed", terms_reference="terms file",
        review_due_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    assert job_discovery.public_source(source)["permission_status"] == "operator_recorded"
    with pytest.raises(Exception) as blocked:
        job_discovery.set_enabled(db, source.key, True, robots_fetcher=lambda url: "User-agent: *\nDisallow: /\n")
    assert blocked.value.status_code == 409
    assert source.robots_decision == "disallow"
    with pytest.raises(Exception):
        job_discovery.set_enabled(
            db, source.key, True,
            robots_fetcher=lambda url: (_ for _ in ()).throw(SourceFailure("source_unavailable", "down")),
        )
    assert source.robots_decision == "unavailable"
    enabled = job_discovery.set_enabled(db, source.key, True, robots_fetcher=lambda url: "User-agent: *\nDisallow:\n")
    assert enabled.enabled is True
    assert enabled.robots_decision == "allow"


def test_cross_process_lease_and_rate_limit(db):
    source = _source(db)
    source.rate_limit_per_minute = 1
    db.flush()
    assert job_discovery._claim_lease(db, source, "worker-a", NOW) is True
    assert job_discovery._claim_lease(db, source, "worker-b", NOW) is False
    job_discovery._release_lease(db, source, "worker-a")
    assert job_discovery._within_rate(db, source, NOW) is True
    assert job_discovery._within_rate(db, source, NOW + timedelta(seconds=1)) is False
    job_discovery.reset_rate_limits(db)
    assert job_discovery._within_rate(db, source, NOW + timedelta(seconds=2)) is True


def test_dedupe_beyond_500_and_field_precedence(db):
    source = _source(db)
    other = _source(db, key="other")
    first = job_discovery.ingest_listing(db, source, _listing(), NOW)
    assert first == "discovered"
    original = db.scalar(__import__("sqlalchemy").select(Job).where(Job.external_id == "role-1"))
    original_title = original.title
    for index in range(600):
        job_discovery.ingest_listing(db, source, _listing(
            external_id=f"filler-{index}", title=f"Filler {index}", company=f"Firm {index}",
            description=f"unrelated duties number {index}", job_url=f"https://jobs.example.com/filler-{index}",
            location="Pune, India",
        ), NOW)
    duplicate = job_discovery.ingest_listing(db, other, _listing(external_id="late-copy"), NOW)
    assert duplicate == "duplicate"
    assert original.canonical_job_id is None
    thinner = dict(_listing(title="Replacement Title", description="", employment_type="", salary_min=1))
    job_discovery.ingest_listing(db, source, thinner, NOW)
    assert original.title == original_title
    kept = db.scalar(
        __import__("sqlalchemy").select(JobFieldChange).where(
            JobFieldChange.field_name == "title", JobFieldChange.action == "kept"
        )
    )
    assert kept is not None


def test_labeled_matching_does_not_treat_incomplete_data_as_confident():
    class Profile:
        skills = ["Python", "Django"]
        experience_years = 4
        preferred_locations = ["Bengaluru"]
        education = ["B.Tech"]

    class Search:
        location = "Bengaluru"
        salary_min = 100000

    class JobRow:
        required_skills = ["Python", "Django"]
        experience_min = 2
        experience_max = 6
        city = "Bengaluru"
        country = "India"
        location = "Bengaluru, India"
        work_setting = "hybrid"
        education = "B.Tech"
        salary_max = 200000

    full = job_match.explain_match(Profile(), Search(), JobRow())
    partial = job_match.explain_match(Profile(), Search(), JobRow())
    partial_job = JobRow()
    partial_job.required_skills = ["Python", "Go"]
    partial = job_match.explain_match(Profile(), Search(), partial_job)
    blank = job_match.explain_match(None, None, JobRow())
    empty_job = JobRow()
    empty_job.required_skills = []
    empty_job.experience_min = None
    empty_job.experience_max = None
    empty_job.city = ""
    empty_job.country = ""
    empty_job.location = ""
    empty_job.work_setting = ""
    empty_job.education = ""
    empty_job.salary_max = None
    unknown = job_match.explain_match(None, None, empty_job)
    labels = [
        full["confidence"] == "compared" and full["score"] > 0 and full["engine_version"] == "baseline-1",
        "go" in partial["missing_skills"] and partial["score"] < full["score"],
        blank["confidence"] == "insufficient" and "not a high-confidence match" in blank["explanation"],
        unknown["score"] == 0 and unknown["comparable_count"] == 0,
    ]
    assert labels == [True, True, True, True]


def test_revision_0044_upgrades_from_0043_without_deleting_jobs(tmp_path):
    # Synthetic minimal schema + stamp/upgrade: keep on disposable SQLite even when
    # TEST_POSTGRES_URL is set for the live matrix (DATETIME DDL is SQLite-specific).
    url = f"sqlite:///{(tmp_path / 'phase91.db').as_posix()}"
    engine = create_engine(url)
    job_id = uuid.uuid4().hex
    user_id = uuid.uuid4().hex
    app_id = uuid.uuid4().hex
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE users (id CHAR(32) PRIMARY KEY, email VARCHAR(320) NOT NULL, "
            "password_hash VARCHAR(255) NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
        ))
        conn.execute(text(
            "CREATE TABLE jobs (id CHAR(32) PRIMARY KEY, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL, "
            "external_id VARCHAR(64) NOT NULL, platform VARCHAR(32) NOT NULL, title VARCHAR(500) NOT NULL, "
            "company VARCHAR(255) NOT NULL, location VARCHAR(255) NOT NULL, job_url VARCHAR(1024) NOT NULL, "
            "description TEXT NOT NULL, published_contacts JSON NOT NULL, discovered_at DATETIME NOT NULL)"
        ))
        conn.execute(text(
            "CREATE TABLE applications (id CHAR(32) PRIMARY KEY, user_id CHAR(32) NOT NULL, job_id CHAR(32) NOT NULL, "
            "status VARCHAR(32) NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
        ))
        conn.execute(text(
            "INSERT INTO users (id, email, password_hash, created_at, updated_at) VALUES (:id, 'ada@example.com', 'hash', :now, :now)"
        ), {"id": user_id, "now": "2026-12-02 00:00:00"})
        conn.execute(text(
            "INSERT INTO jobs (id, created_at, updated_at, external_id, platform, title, company, location, job_url, "
            "description, published_contacts, discovered_at) VALUES (:id, :now, :now, 'keep', 'manual', 'Keep me', "
            "'Acme', 'Pune', '', '', '[]', :now)"
        ), {"id": job_id, "now": "2026-12-02 00:00:00"})
        conn.execute(text(
            "INSERT INTO applications (id, user_id, job_id, status, created_at, updated_at) "
            "VALUES (:id, :user_id, :job_id, 'applied', :now, :now)"
        ), {"id": app_id, "user_id": user_id, "job_id": job_id, "now": "2026-12-02 00:00:00"})
    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["database_url"] = url
    command.stamp(cfg, "0043")
    command.upgrade(cfg, "0044")
    indexes = {item["name"] for item in inspect(engine).get_indexes("jobs")}
    assert "ix_jobs_listing_status" in indexes
    assert "job_sources" in inspect(engine).get_table_names()
    with engine.connect() as conn:
        title = conn.execute(text("SELECT title FROM jobs WHERE external_id = 'keep'")).scalar_one()
        status = conn.execute(text("SELECT status FROM applications WHERE id = :id"), {"id": app_id}).scalar_one()
    assert title == "Keep me"
    assert status == "applied"
    command.upgrade(cfg, "0045")
    assert "job_field_changes" in inspect(engine).get_table_names()
    command.downgrade(cfg, "0043")
    with engine.connect() as conn:
        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(jobs)"))}
        title = conn.execute(text("SELECT title FROM jobs WHERE external_id = 'keep'")).scalar_one()
        apps = conn.execute(text("SELECT COUNT(*) FROM applications")).scalar_one()
    if url.startswith("sqlite"):
        assert "listing_status" not in columns
        assert "company_key" not in columns
    assert title == "Keep me"
    assert apps == 1
    engine.dispose()
