"""Observation-only hostname resolution. Responses and sessions stay unchanged."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.config import get_settings
from backend.app.core.errors import AppError, ok
from backend.app.models import (
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteStatus,
    User,
)
from backend.app.services import domain_service, institute_service
from backend.app.services.domain_dns import MapTxtResolver
from backend.app.services.hostname_resolver import (
    DATABASE_FAILURE,
    INSTITUTE_INACTIVE,
    INVALID,
    NOT_SERVING,
    RELEASED,
    REMOVED,
    SERVING,
    SUSPENDED,
    UNKNOWN,
    UNVERIFIED,
    resolve_hostname,
)

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


def _institute(name: str, status: InstituteStatus = InstituteStatus.ACTIVE) -> Institute:
    return Institute(name=name, email=f"{name}@example.com", status=status)


def _domain(institute: Institute, hostname: str, **overrides) -> InstituteDomain:
    values = dict(
        institute_id=institute.id,
        hostname=hostname,
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFIED,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
        is_primary=False,
        verified_at=NOW,
        activated_at=NOW,
    )
    values.update(overrides)
    return InstituteDomain(**values)


def _save(db, institute: Institute, domain: InstituteDomain) -> None:
    db.add(institute)
    db.flush()
    domain.institute_id = institute.id
    db.add(domain)
    db.commit()


@pytest.fixture
def client(app):
    @app.get("/api/_hostname_probe")
    def probe(request: Request):
        item = request.state.hostname_resolution
        return ok({
            "outcome": item.outcome,
            "hostname": item.hostname,
            "domain_id": item.domain_id,
            "institute_id": item.institute_id,
            "serving": item.serving,
            "domain_type": item.domain_type,
        })

    return TestClient(app, raise_server_exceptions=False)


def _probe(client, host: str, **headers):
    response = client.get(f"http://{host}/api/_hostname_probe", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_exact_platform_custom_apex_and_subdomain(db, client):
    institute = _institute("Harbor")
    db.add(institute)
    db.flush()
    db.add_all([
        _domain(
            institute, "harbor.applyxai.com",
            domain_type=DomainType.PLATFORM_SUBDOMAIN,
            verification_status=DomainVerificationStatus.NOT_REQUIRED,
            is_primary=True,
        ),
        _domain(institute, "harbor.edu"),
        _domain(institute, "careers.college.edu.in", domain_type=DomainType.CUSTOM_SUBDOMAIN),
    ])
    db.commit()
    platform = _probe(client, "harbor.applyxai.com")
    apex = _probe(client, "Harbor.EDU")
    nested = _probe(client, "careers.college.edu.in")
    assert platform["outcome"] == SERVING
    assert platform["domain_type"] == "platform_subdomain"
    assert apex["outcome"] == SERVING
    assert apex["hostname"] == "harbor.edu"
    assert nested["outcome"] == SERVING
    assert nested["domain_type"] == "custom_subdomain"
    assert platform["institute_id"] == apex["institute_id"] == nested["institute_id"]


def test_unknown_unverified_suspended_removed_and_released(db, client):
    institute = _institute("Harbor")
    db.add(institute)
    db.flush()
    db.add_all([
        _domain(
            institute, "pending.edu",
            verification_status=DomainVerificationStatus.PENDING,
            is_active=False, routing_status=DomainRoutingStatus.NOT_CONFIGURED,
            ssl_status=DomainSslStatus.PENDING, verified_at=None, activated_at=None,
        ),
        _domain(
            institute, "paused.edu",
            is_active=False, suspended_at=NOW, routing_status=DomainRoutingStatus.SUSPENDED,
        ),
        _domain(
            institute, "gone.edu",
            is_active=False, removed_at=NOW, reuse_after=NOW,
        ),
        _domain(
            institute, "free.edu",
            is_active=False, removed_at=NOW, reuse_after=NOW, released_at=NOW,
        ),
    ])
    db.commit()
    assert _probe(client, "missing.edu")["outcome"] == UNKNOWN
    assert _probe(client, "pending.edu")["outcome"] == UNVERIFIED
    assert _probe(client, "paused.edu")["outcome"] == SUSPENDED
    assert _probe(client, "gone.edu")["outcome"] == REMOVED
    assert _probe(client, "free.edu")["outcome"] == RELEASED
    assert _probe(client, "free.edu")["serving"] is False


def test_not_serving_and_inactive_institute(db, client):
    waiting = _institute("Waiting")
    parked = _institute("Parked", InstituteStatus.SUSPENDED)
    db.add_all([waiting, parked])
    db.flush()
    db.add_all([
        _domain(
            waiting, "waiting.edu",
            is_active=False, routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ),
        _domain(parked, "parked.edu"),
    ])
    db.commit()
    assert _probe(client, "waiting.edu")["outcome"] == NOT_SERVING
    inactive = _probe(client, "parked.edu")
    assert inactive["outcome"] == INSTITUTE_INACTIVE
    assert inactive["serving"] is False


def test_invalid_hostname_and_idna(db, client):
    institute = _institute("Munich")
    db.add(institute)
    db.flush()
    db.add(_domain(institute, "xn--mnchen-3ya.de"))
    db.commit()
    assert resolve_hostname(db, "https://harbor.edu", get_settings()).outcome == INVALID
    assert resolve_hostname(db, "bad_name.edu", get_settings()).outcome == INVALID
    assert resolve_hostname(db, "1.2.3.4", get_settings()).outcome == INVALID
    found = resolve_hostname(db, "münchen.de", get_settings())
    assert found.outcome == SERVING
    assert found.hostname == "xn--mnchen-3ya.de"
    assert _probe(client, "xn--mnchen-3ya.de")["outcome"] == SERVING


def test_suffix_and_substring_do_not_match(db, client):
    institute = _institute("Harbor")
    _save(db, institute, _domain(institute, "harbor.edu"))
    for host in ("not-harbor.edu", "harbor.edu.evil.com", "evilharbor.edu", "www.harbor.edu"):
        assert _probe(client, host)["outcome"] == UNKNOWN


def test_untrusted_forwarded_host_does_not_change_the_match(db, client):
    institute = _institute("Harbor")
    db.add(institute)
    db.flush()
    db.add_all([
        _domain(institute, "harbor.edu", is_primary=True),
        _domain(institute, "other.edu"),
    ])
    db.commit()
    seen = _probe(client, "harbor.edu", **{"x-forwarded-host": "other.edu"})
    assert seen["hostname"] == "harbor.edu"
    assert seen["outcome"] == SERVING


def test_database_failure_is_diagnostic(db):
    class Broken:
        def scalar(self, *_args, **_kwargs):
            raise SQLAlchemyError("down")

    result = resolve_hostname(Broken(), "harbor.edu", get_settings())
    assert result.outcome == DATABASE_FAILURE
    assert result.serving is False
    assert result.hostname == "harbor.edu"


def test_middleware_keeps_unknown_hosts_on_the_existing_path(client):
    health = client.get("http://unknown.example/api/health")
    anonymous = client.get("http://unknown.example/api/auth/me")
    assert health.status_code == 200
    assert health.json()["data"]["status"] == "ok"
    assert anonymous.status_code == 401
    assert "set-cookie" not in {name.lower() for name in health.headers}


def test_middleware_does_not_change_auth_or_membership(client, monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("membership was selected")

    monkeypatch.setattr(institute_service, "membership_for", forbidden)
    on_platform = client.get("http://testserver/api/auth/me")
    on_campus = client.get("http://harbor.edu/api/auth/me")
    assert on_platform.status_code == on_campus.status_code == 401
    assert on_platform.headers.get("set-cookie") == on_campus.headers.get("set-cookie")


def test_localhost_flag_and_production_ignore(db, client, monkeypatch):
    institute = _institute("Campus")
    _save(db, institute, _domain(institute, "campus.localhost"))
    settings = get_settings()
    monkeypatch.setattr(settings, "ALLOW_DEV_LOCALHOST_DOMAINS", False)
    monkeypatch.setattr(settings, "APP_ENV", "development")
    disabled = _probe(client, "campus.localhost")
    assert disabled["outcome"] == INVALID
    assert disabled["serving"] is False
    monkeypatch.setattr(settings, "ALLOW_DEV_LOCALHOST_DOMAINS", True)
    assert _probe(client, "campus.localhost")["outcome"] == SERVING
    assert _probe(client, "other.localhost")["outcome"] == UNKNOWN
    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert _probe(client, "campus.localhost")["outcome"] == INVALID


def test_logs_exclude_secrets_and_use_the_safe_request_id(client, caplog):
    caplog.set_level("INFO", logger="applyxai.hostname")
    response = client.get(
        "http://unknown.example/api/health?token=leak-marker",
        headers={
            "Authorization": "Bearer leak-marker",
            "Cookie": "applyxai_access=leak-marker",
            "X-Request-ID": "req-123",
            "X-Forwarded-Host": "leak-marker.example",
        },
    )
    assert response.status_code == 200
    records = [record for record in caplog.records if record.getMessage() == "tenant_hostname_resolution"]
    assert records
    blob = " ".join(repr(record.__dict__) for record in records)
    assert "leak-marker" not in blob
    assert "applyxai_access" not in blob
    assert records[-1].request_id == "req-123"
    assert records[-1].path == "/api/health"
    assert records[-1].forwarded_host_ignored is True
    assert records[-1].event == "tenant_hostname_resolution"


def _admin(db) -> tuple[User, Institute]:
    admin = User(email="boss@example.com", password_hash="hash", is_admin=True)
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([admin, institute])
    db.flush()
    return admin, institute


def _release_after_cooldown(db, admin, institute, domain_id: uuid.UUID) -> None:
    domain = db.get(InstituteDomain, domain_id)
    too_early = domain.reuse_after - timedelta(seconds=1)
    with pytest.raises(AppError) as caught:
        domain_service.release_domain(db, admin, institute.id, domain_id, now=too_early)
    assert caught.value.code == "COOLDOWN_ACTIVE"
    domain_service.release_domain(
        db, admin, institute.id, domain_id, now=domain.reuse_after + timedelta(seconds=1),
    )


def _retire(db, admin, institute, hostname: str) -> uuid.UUID:
    created = domain_service.register_domain(db, admin, institute.id, hostname)
    domain_id = uuid.UUID(created["id"])
    domain_service.remove_domain(db, admin, institute.id, domain_id, "retire")
    _release_after_cooldown(db, admin, institute, domain_id)
    return domain_id


def _verify_and_activate(db, admin, institute, domain_id: uuid.UUID) -> None:
    challenge = domain_service.create_challenge(db, admin, institute.id, domain_id)
    resolver = MapTxtResolver({challenge["host"]: [challenge["value"]]})
    domain_service.verify_domain(db, admin, institute.id, domain_id, resolver)
    domain = db.get(InstituteDomain, domain_id)
    domain.routing_status = DomainRoutingStatus.READY
    domain.ssl_status = DomainSslStatus.ACTIVE
    db.flush()
    domain_service.activate_domain(db, admin, institute.id, domain_id)


def test_reregistered_hostname_resolves_the_new_row_and_keeps_history(db):
    admin, institute = _admin(db)
    hostname = "again.edu"
    first_id = _retire(db, admin, institute, hostname)
    second_id = _retire(db, admin, institute, hostname)
    current = domain_service.register_domain(db, admin, institute.id, hostname)
    current_id = uuid.UUID(current["id"])
    _verify_and_activate(db, admin, institute, current_id)
    db.commit()

    settings = get_settings()
    first = resolve_hostname(db, hostname, settings)
    second = resolve_hostname(db, hostname, settings)
    assert first == second
    assert first.outcome == SERVING
    assert first.domain_id == str(current_id)
    assert first.domain_id not in {str(first_id), str(second_id)}
    assert first.serving is True

    rows = list(db.scalars(select(InstituteDomain).where(InstituteDomain.hostname == hostname)))
    assert len(rows) == 3
    preserved = {row.id: row for row in rows}
    assert preserved[first_id].released_at is not None
    assert preserved[second_id].released_at is not None
    assert preserved[current_id].released_at is None
    assert preserved[first_id].removed_at is not None
    assert preserved[second_id].removed_at is not None


def test_only_a_released_hostname_resolves_as_released(db):
    admin, institute = _admin(db)
    historical_id = _retire(db, admin, institute, "history.edu")
    db.commit()
    settings = get_settings()
    observed = resolve_hostname(db, "history.edu", settings)
    again = resolve_hostname(db, "history.edu", settings)
    assert observed == again
    assert observed.outcome == RELEASED
    assert observed.domain_id == str(historical_id)
    assert observed.serving is False
    saved = db.get(InstituteDomain, historical_id)
    assert saved.released_at is not None
    assert saved.hostname == "history.edu"


def test_resolver_session_is_closed(app):
    closed = []
    factory = app.state.session_factory

    def tracking():
        session = factory()
        original = session.close

        def close():
            closed.append(1)
            original()

        session.close = close
        return session

    app.state.session_factory = tracking
    response = TestClient(app, raise_server_exceptions=False).get("/api/health")
    assert response.status_code == 200
    assert closed == [1]


def test_middleware_database_failure_still_returns_the_normal_response(app):
    def broken():
        raise SQLAlchemyError("down")

    app.state.session_factory = broken

    @app.get("/api/_hostname_failure")
    def probe(request: Request):
        return ok({"outcome": request.state.hostname_resolution.outcome})

    client = TestClient(app, raise_server_exceptions=False)
    health = client.get("/api/health")
    observed = client.get("/api/_hostname_failure")
    assert health.status_code == 200
    assert observed.status_code == 200
    assert observed.json()["data"]["outcome"] == DATABASE_FAILURE
