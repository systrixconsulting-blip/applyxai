"""Phase 6 edge diagnostics. Every DNS and certificate result in this file is mocked.

Nothing here queries Hostinger, orders an ACME certificate, or reloads nginx.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import Settings, get_settings
from backend.app.core.errors import AppError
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
from backend.app.services import domain_service, edge_service
from backend.app.services.edge_dns import (
    APEX_CNAME,
    CONFLICT,
    MATCHES_EDGE,
    MISSING,
    NOT_CONFIGURED,
    WRONG_TARGET,
    DnsRecord,
    MapDnsLookup,
    UnconfiguredDnsPublisher,
    diagnose,
    wildcard_plan,
)
from backend.app.services.edge_proxy import allowlist, assert_installable, render
from backend.app.services.edge_tls import CertificateObservation, UnconfiguredAcmeClient, covers
from backend.app.services.hostname_resolver import SERVING, UNKNOWN, resolve_hostname
from backend.tests.conftest import csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)
EDGE = "32.237.22.143"


def _settings() -> Settings:
    return Settings(_env_file=None, EDGE_IPV4=EDGE, DNS_PROVIDER="test", ACME_PROVIDER="test")


def _actor(db) -> tuple[User, Institute]:
    admin = User(email="boss@example.com", password_hash="hash", is_admin=True)
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([admin, institute])
    db.flush()
    return admin, institute


def _domain(institute: Institute, hostname: str, **overrides) -> InstituteDomain:
    values = dict(
        institute_id=institute.id,
        hostname=hostname,
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.PENDING,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
        is_active=False,
    )
    values.update(overrides)
    return InstituteDomain(**values)


def test_wildcard_plan_is_not_published_and_preserves_existing_records():
    plan = wildcard_plan(_settings())
    assert plan["publish"] is False
    assert plan["change"] == {"name": "*.applyxai.com", "type": "A", "value": EDGE}
    assert "applyxai.com A" in plan["preserve"]
    assert "www.applyxai.com CNAME" in plan["preserve"]
    assert "applyxai.com MX" in plan["preserve"]
    assert "applyxai.com TXT" in plan["preserve"]
    with pytest.raises(AppError) as caught:
        UnconfiguredDnsPublisher().publish("*.applyxai.com", "A", EDGE)
    assert caught.value.code == "DNS_PROVIDER_NOT_CONFIGURED"


def test_platform_custom_apex_and_custom_subdomain_dns_targets():
    settings = _settings()
    platform = diagnose(
        "abc.applyxai.com",
        [DnsRecord("A", EDGE)],
        settings,
        DomainType.PLATFORM_SUBDOMAIN,
    )
    apex = diagnose("college.edu.in", [DnsRecord("A", EDGE)], settings, DomainType.CUSTOM_APEX)
    nested = diagnose(
        "careers.college.edu.in",
        [DnsRecord("CNAME", "applyxai.com")],
        settings,
        DomainType.CUSTOM_SUBDOMAIN,
    )
    assert platform.outcome == apex.outcome == nested.outcome == MATCHES_EDGE
    assert platform.points_at_edge and apex.points_at_edge and nested.points_at_edge


def test_invalid_conflicting_and_apex_cname_records_do_not_match():
    settings = _settings()
    missing = diagnose("college.edu.in", [DnsRecord("TXT", "applyxai-verification=token")], settings, DomainType.CUSTOM_APEX)
    wrong = diagnose("college.edu.in", [DnsRecord("A", "198.51.100.10")], settings, DomainType.CUSTOM_APEX)
    conflict = diagnose(
        "college.edu.in",
        [DnsRecord("A", EDGE), DnsRecord("A", "198.51.100.10")],
        settings,
        DomainType.CUSTOM_APEX,
    )
    mixed = diagnose(
        "careers.college.edu.in",
        [DnsRecord("CNAME", "applyxai.com"), DnsRecord("A", EDGE)],
        settings,
        DomainType.CUSTOM_SUBDOMAIN,
    )
    apex_cname = diagnose(
        "company.com", [DnsRecord("CNAME", "applyxai.com")], settings, DomainType.CUSTOM_APEX,
    )
    foreign = diagnose(
        "placements.company.com",
        [DnsRecord("CNAME", "elsewhere.example")],
        settings,
        DomainType.CUSTOM_SUBDOMAIN,
    )
    assert missing.outcome == MISSING
    assert wrong.outcome == WRONG_TARGET
    assert conflict.outcome == CONFLICT
    assert mixed.outcome == CONFLICT
    assert apex_cname.outcome == APEX_CNAME
    assert foreign.outcome == WRONG_TARGET
    assert not any(item.points_at_edge for item in (missing, wrong, conflict, mixed, apex_cname, foreign))


def test_unconfigured_edge_does_not_change_routing(db):
    admin, institute = _actor(db)
    domain = _domain(institute, "college.edu.in")
    db.add(domain)
    db.commit()
    observed = edge_service.observe_dns(
        db, admin, institute.id, domain.id,
        MapDnsLookup({"college.edu.in": [DnsRecord("A", EDGE)]}),
        Settings(_env_file=None),
    )
    assert observed["outcome"] == NOT_CONFIGURED
    assert observed["changed"] is False
    assert observed["live_query"] is False
    assert observed["routing_status"] == "not_configured"
    assert observed["verification_status"] == "pending"
    assert observed["is_active"] is False


def test_matching_dns_can_mark_routing_ready_without_verification_or_activation(db):
    admin, institute = _actor(db)
    domain = _domain(institute, "college.edu.in")
    db.add(domain)
    db.commit()
    observed = edge_service.observe_dns(
        db, admin, institute.id, domain.id,
        MapDnsLookup({"college.edu.in": [DnsRecord("A", EDGE)]}),
        _settings(),
    )
    assert observed["outcome"] == MATCHES_EDGE
    assert observed["routing_status"] == "ready"
    assert observed["verification_status"] == "pending"
    assert observed["ssl_status"] == "pending"
    assert observed["is_active"] is False
    with pytest.raises(AppError) as caught:
        domain_service.activate_domain(db, admin, institute.id, domain.id)
    assert caught.value.code == "NOT_VERIFIED"


def test_bad_dns_on_a_serving_domain_clears_serving_and_keeps_history(db):
    admin, institute = _actor(db)
    domain = _domain(
        institute, "company.com",
        verification_status=DomainVerificationStatus.VERIFIED,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
        is_primary=True,
        verified_at=NOW,
        activated_at=NOW,
    )
    alias = _domain(
        institute, "harbor.applyxai.com",
        domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
        verified_at=NOW,
        activated_at=NOW,
    )
    db.add_all([domain, alias])
    db.commit()
    observed = edge_service.observe_dns(
        db, admin, institute.id, domain.id,
        MapDnsLookup({"company.com": [DnsRecord("A", "198.51.100.10")]}),
        _settings(),
    )
    assert observed["routing_status"] == "failed"
    assert observed["is_active"] is False
    saved = db.get(InstituteDomain, domain.id)
    alias_row = db.get(InstituteDomain, alias.id)
    assert saved.hostname == "company.com"
    assert alias_row.is_primary is True
    assert alias_row.is_active is True


def test_suspended_and_removed_domains_are_not_marked_ready(db):
    admin, institute = _actor(db)
    suspended = _domain(institute, "paused.edu", suspended_at=NOW, routing_status=DomainRoutingStatus.SUSPENDED)
    removed = _domain(institute, "gone.edu", removed_at=NOW, reuse_after=NOW)
    db.add_all([suspended, removed])
    db.commit()
    lookup = MapDnsLookup({
        "paused.edu": [DnsRecord("A", EDGE)],
        "gone.edu": [DnsRecord("A", EDGE)],
    })
    paused = edge_service.observe_dns(db, admin, institute.id, suspended.id, lookup, _settings())
    gone = edge_service.observe_dns(db, admin, institute.id, removed.id, lookup, _settings())
    assert paused["changed"] is False
    assert paused["routing_status"] == "suspended"
    assert gone["changed"] is False
    assert gone["is_active"] is False


def test_certificate_coverage_renewal_and_expiry_are_mocked(db):
    admin, institute = _actor(db)
    custom = _domain(institute, "careers.college.edu.in", domain_type=DomainType.CUSTOM_SUBDOMAIN)
    platform = _domain(
        institute, "abc.applyxai.com",
        domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
        is_primary=True,
    )
    db.add_all([custom, platform])
    db.commit()
    assert covers("abc.applyxai.com", ("applyxai.com", "*.applyxai.com"))
    assert covers("xyz.applyxai.com", ("*.applyxai.com",))
    assert not covers("staff.campus.applyxai.com", ("*.applyxai.com",))
    assert not covers("college.edu.in", ("*.applyxai.com", "applyxai.com"))
    assert covers("careers.college.edu.in", ("careers.college.edu.in",))
    with pytest.raises(AppError) as issued:
        UnconfiguredAcmeClient().issue(("careers.college.edu.in",))
    assert issued.value.code == "ACME_PROVIDER_NOT_CONFIGURED"
    with pytest.raises(AppError):
        edge_service.record_certificate(
            db, admin, institute.id, custom.id,
            CertificateObservation(
                ("careers.college.edu.in",), "test", NOW, NOW + timedelta(days=30),
                True, True, key_material="-----BEGIN PRIVATE KEY-----\nsecret",
            ),
            now=NOW,
        )
    observed = edge_service.record_certificate(
        db, admin, institute.id, custom.id,
        CertificateObservation(
            ("careers.college.edu.in",), "mocked-ca", NOW, NOW + timedelta(days=10),
            True, True,
        ),
        now=NOW,
    )
    assert observed["ssl_status"] == "active"
    assert observed["certificate_status"] == "renewal_pending"
    assert observed["is_active"] is False
    reviewed = edge_service.review_stored_certificate(db, admin, institute.id, custom.id, now=NOW)
    assert reviewed["outcome"] == "renewal_due"
    assert reviewed["ssl_status"] == "active"
    assert reviewed["is_active"] is False
    expired = edge_service.record_certificate(
        db, admin, institute.id, platform.id,
        CertificateObservation(("*.applyxai.com", "applyxai.com"), "mocked-ca", NOW - timedelta(days=40), NOW - timedelta(days=1), True, True),
        now=NOW,
    )
    assert expired["ssl_status"] == "expired"
    assert expired["is_active"] is False
    saved = db.get(InstituteDomain, platform.id)
    assert saved.is_primary is False


def test_edge_config_rejects_wildcard_install_and_preserves_apex_controls():
    prepared = render(wildcard_certificate_ready=False)
    assert "server_name *.applyxai.com" not in prepared
    assert "includeSubDomains" in prepared
    assert "server_name applyxai.com www.applyxai.com" in prepared
    assert "proxy_pass" not in prepared
    assert "listen 8000" not in prepared
    with pytest.raises(AppError) as blocked:
        assert_installable(wildcard_certificate_ready=False)
    assert blocked.value.code == "WILDCARD_CERTIFICATE_REQUIRED"
    enabled = render(wildcard_certificate_ready=True)
    assert "server_name *.applyxai.com" in enabled
    assert "proxy_set_header X-Forwarded-Host $host" in enabled
    assert "proxy_pass http://127.0.0.1:8000" in enabled
    assert "listen 8000" not in enabled
    assert "default_server" in enabled
    assert "ssl_reject_handshake on" in enabled
    assert "includeSubDomains" in enabled
    assert "return 404" in enabled
    assert "$applyxai_reserved_host = 1" in enabled
    assert "map $host $applyxai_reserved_host" in enabled
    assert "applyxai-host-allowlist.conf" not in enabled
    assert "$applyxai_tenant_host" not in enabled
    assert "return 444" not in enabled.split("server_name *.applyxai.com")[1].split("location /api/")[0]
    from pathlib import Path
    from backend.app.services.domain_names import RESERVED_LABELS
    edge = Path(__file__).resolve().parents[2] / "scripts" / "nginx" / "applyxai-edge.conf"
    live = edge.read_text(encoding="utf-8")
    assert "map $host $applyxai_reserved_host" in live
    assert "$applyxai_reserved_host = 1" in live
    assert "if ($applyxai_reserved_host = 1)" in live
    assert "$applyxai_tenant_host = 0" not in live
    assert "applyxai-host-allowlist.conf" not in live
    assert "proxy_pass http://127.0.0.1:8000" in live
    for label in RESERVED_LABELS:
        assert label in enabled.split("map $host $applyxai_reserved_host", 1)[1].split("}", 1)[0]
        assert label in live.split("map $host $applyxai_reserved_host", 1)[1].split("}", 1)[0]
    names = allowlist(["abc.applyxai.com", "college.edu.in", "careers.college.edu.in"])
    assert names == "abc.applyxai.com 1;\ncollege.edu.in 1;\ncareers.college.edu.in 1;\n"
    with pytest.raises(AppError):
        allowlist(["api.applyxai.com"])
    with pytest.raises(AppError):
        allowlist(["staff.campus.applyxai.com"])
    with pytest.raises(AppError):
        allowlist(["*.applyxai.com"])


def test_http_routes_do_not_publish_dns_or_issue_a_certificate(app, db, make_user):
    client = make_user("boss@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "boss@example.com"))
    user.is_admin = True
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add(institute)
    db.flush()
    domain = _domain(institute, "college.edu.in")
    db.add(domain)
    db.commit()
    headers = csrf_headers(client)
    plan = client.get("/api/admin/edge/wildcard-plan", headers=headers)
    install = client.post("/api/admin/edge/install-check", headers=headers)
    dns = client.post(f"/api/admin/institutes/{institute.id}/domains/{domain.id}/dns-check", headers=headers)
    issued = client.post(f"/api/admin/institutes/{institute.id}/domains/{domain.id}/certificate-issue", headers=headers)
    assert plan.status_code == 200
    assert plan.json()["data"]["publish"] is False
    assert install.status_code == 409
    assert install.json()["error"]["code"] == "WILDCARD_CERTIFICATE_REQUIRED"
    assert dns.status_code == 200
    assert dns.json()["data"]["outcome"] == NOT_CONFIGURED
    assert dns.json()["data"]["live_query"] is False
    assert issued.status_code == 503
    assert issued.json()["error"]["code"] == "ACME_PROVIDER_NOT_CONFIGURED"
    db.refresh(domain)
    assert domain.verification_status == DomainVerificationStatus.PENDING
    assert domain.is_active is False


def test_resolver_and_forwarded_host_behavior_stay_observation_only(app, db):
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add(institute)
    db.flush()
    db.add(_domain(
        institute, "college.edu.in",
        verification_status=DomainVerificationStatus.VERIFIED,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
        verified_at=NOW,
        activated_at=NOW,
    ))
    db.commit()
    settings = get_settings()
    assert resolve_hostname(db, "college.edu.in", settings).outcome == SERVING
    assert resolve_hostname(db, "unknown.example", settings).outcome == UNKNOWN
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(
        "http://college.edu.in/api/health",
        headers={"X-Forwarded-Host": "evil.example", "Authorization": "Bearer secret-token"},
    )
    assert response.status_code == 200
    assert "secret-token" not in response.text
    assert Settings(_env_file=None).trusted_proxy_ips == ["127.0.0.1", "::1"]
    assert "*" not in settings.trusted_proxy_ips
    with pytest.raises(Exception):
        Settings(
            _env_file=None, APP_ENV="production", SECRET_KEY="x" * 40, JWT_SECRET="x" * 40,
            DATABASE_URL="postgresql+psycopg://u:p@db/applyxai", PAYMENT_PROVIDER="razorpay",
            SMTP_HOST="smtp.example.com", RATE_LIMIT_STORAGE_URL="redis://redis:6379/1",
            PAYMENT_KEY_ID="k", PAYMENT_SECRET="s", PAYMENT_WEBHOOK_SECRET="w",
            TRUSTED_PROXY_IPS="*",
        )


def test_logs_omit_certificate_and_verification_secrets(db, caplog):
    caplog.set_level("INFO", logger="applyxai.edge")
    admin, institute = _actor(db)
    domain = _domain(institute, "college.edu.in")
    db.add(domain)
    db.commit()
    edge_service.observe_dns(
        db, admin, institute.id, domain.id,
        MapDnsLookup({"college.edu.in": [DnsRecord("TXT", "applyxai-verification=leak-marker")]}),
        _settings(),
    )
    blob = " ".join(record.getMessage() + " " + repr(record.__dict__) for record in caplog.records)
    assert "leak-marker" not in blob
    assert "PRIVATE KEY" not in blob
    assert "applyxai-verification" not in blob
