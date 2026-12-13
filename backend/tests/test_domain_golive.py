"""Campus domain go-live: preferred labels, live resolvers (mapped), allowlist, activate gate."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from backend.app.core.config import settings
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
from backend.app.services import domain_golive_service, edge_allowlist_service, institute_service
from backend.app.services import institute_subdomain_service as subdomains
from backend.app.services.domain_dns import MapTxtResolver
from backend.app.services.edge_dns import DnsRecord, MapDnsLookup


@pytest.fixture
def auto(monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", True)
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "EDGE_IPV4", "52.63.211.116")
    monkeypatch.setenv("APPLYXAI_SKIP_NGINX_RELOAD", "1")


def _admin_institute(db, name="Harbor College") -> tuple[User, Institute]:
    user = User(email=f"{abs(hash(name))}@example.com", password_hash="hash")
    db.add(user)
    db.flush()
    institute = institute_service.register(
        db, user, name=name, contact_name="Contact", status=InstituteStatus.ACTIVE,
        preferred_subdomain="demo-campus",
    )
    db.commit()
    return user, institute


def test_preferred_subdomain_is_used_when_free(db, auto):
    _user, institute = _admin_institute(db)
    domain = db.scalar(
        select(InstituteDomain).where(InstituteDomain.institute_id == institute.id)
    )
    assert domain is not None
    assert domain.hostname == "demo-campus.applyxai.com"


def test_preferred_label_available_reports_taken(db, auto):
    _admin_institute(db)
    check = subdomains.preferred_label_available(db, "demo-campus")
    assert check["available"] is False
    assert check["reason"] == "taken"
    free = subdomains.preferred_label_available(db, "fresh-campus")
    assert free["available"] is True


def test_production_serves_immediately_when_wildcard_ready(db, auto, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "WILDCARD_EDGE_READY", True)
    user = User(email="prod@example.com", password_hash="hash")
    db.add(user)
    db.flush()
    institute = institute_service.register(
        db, user, name="Prod College", contact_name="Contact",
        preferred_subdomain="prod-campus", status=InstituteStatus.ACTIVE,
    )
    db.commit()
    domain = db.scalar(
        select(InstituteDomain).where(InstituteDomain.institute_id == institute.id)
    )
    assert domain is not None
    assert domain.is_active
    assert domain.routing_status == DomainRoutingStatus.READY
    assert domain.ssl_status == DomainSslStatus.ACTIVE


def test_activate_platform_when_edge_ready(db, auto, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "WILDCARD_EDGE_READY", False)
    user = User(email="pending@example.com", password_hash="hash")
    db.add(user)
    db.flush()
    institute = institute_service.register(
        db, user, name="Pending College", contact_name="Contact", status=InstituteStatus.ACTIVE,
    )
    db.commit()
    domain = db.scalar(
        select(InstituteDomain).where(InstituteDomain.institute_id == institute.id)
    )
    assert domain is not None and not domain.is_active
    monkeypatch.setattr(settings, "WILDCARD_EDGE_READY", True)
    activated = subdomains.activate_platform_when_edge_ready(db)
    db.commit()
    assert [d.hostname for d in activated] == [domain.hostname]
    db.refresh(domain)
    assert domain.is_active and domain.ssl_status == DomainSslStatus.ACTIVE


def test_allowlist_renderer_exact_hosts(tmp_path, db, auto, monkeypatch):
    monkeypatch.setattr(settings, "EDGE_ALLOWLIST_PATH", str(tmp_path / "allow.conf"))
    monkeypatch.setattr(settings, "EDGE_CUSTOM_VHOST_DIR", str(tmp_path / "custom"))
    monkeypatch.setattr(settings, "EDGE_NGINX_RELOAD_CMD", "")
    _admin_institute(db)
    result = edge_allowlist_service.sync_edge(db, reload=False)
    assert result["ok"] is True
    assert "demo-campus.applyxai.com" in result["hosts"]
    text = (tmp_path / "allow.conf").read_text(encoding="utf-8")
    assert "demo-campus.applyxai.com" in text
    assert text.startswith("# Managed by ApplyXAI - do not edit by hand\n")


def test_sync_edge_marks_reload_failure(tmp_path, db, auto, monkeypatch):
    monkeypatch.setattr(settings, "EDGE_ALLOWLIST_PATH", str(tmp_path / "allow.conf"))
    monkeypatch.setattr(settings, "EDGE_CUSTOM_VHOST_DIR", str(tmp_path / "custom"))
    monkeypatch.setattr(settings, "EDGE_NGINX_RELOAD_CMD", "exit 1")
    monkeypatch.delenv("APPLYXAI_SKIP_NGINX_RELOAD", raising=False)
    _admin_institute(db)
    result = edge_allowlist_service.sync_edge(db, reload=True)
    assert result["ok"] is False
    assert result["reload"]["reloaded"] is False
    assert "demo-campus.applyxai.com" in (tmp_path / "allow.conf").read_text(encoding="utf-8")


def test_go_live_custom_domain_with_map_resolvers(db, auto, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "WILDCARD_EDGE_READY", True)
    monkeypatch.setattr(settings, "EDGE_CERTBOT_ENABLED", False)
    monkeypatch.setattr(settings, "EDGE_ALLOWLIST_PATH", str(tmp_path / "allow.conf"))
    monkeypatch.setattr(settings, "EDGE_CUSTOM_VHOST_DIR", str(tmp_path / "custom"))
    monkeypatch.setattr(settings, "EDGE_NGINX_RELOAD_CMD", "")

    user, institute = _admin_institute(db, "Go Live College")
    domain = InstituteDomain(
        institute_id=institute.id,
        hostname="campus.example.edu",
        domain_type=DomainType.CUSTOM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.PENDING,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
        is_active=False,
    )
    db.add(domain)
    db.commit()

    # First call creates challenge and fails verify without TXT
    empty = MapTxtResolver({})
    first = domain_golive_service.go_live(
        db, user, institute, domain.id, resolver=empty, lookup=MapDnsLookup({}),
    )
    assert first["live"] is False
    assert first["steps"][0]["step"] == "verify"
    assert first["steps"][0]["ok"] is False
    challenge = first.get("challenge") or {}
    value = challenge.get("value") or ""
    host = challenge.get("host") or f"_applyxai-verification.{domain.hostname}"
    assert value.startswith("applyxai-verification=")

    # Retry keeps the same challenge (does not rotate) so published TXT still matches.
    resolver = MapTxtResolver({host: [value]})
    lookup = MapDnsLookup({
        domain.hostname: [DnsRecord("CNAME", "applyxai.com")],
    })
    second = domain_golive_service.go_live(
        db, user, institute, domain.id, resolver=resolver, lookup=lookup,
    )
    assert any(s["step"] == "verify" and s["ok"] for s in second["steps"])
    assert any(s["step"] == "dns" and s["ok"] for s in second["steps"])
    # Without a local LE cert, TLS should block activation
    assert second["live"] is False
    assert any(s["step"] == "tls" and not s["ok"] for s in second["steps"])


def test_edge_public_info_exposes_eip(monkeypatch):
    monkeypatch.setattr(settings, "EDGE_IPV4", "52.63.211.116")
    monkeypatch.setattr(settings, "PLATFORM_ZONE", "applyxai.com")
    info = domain_golive_service.edge_public_info()
    assert info["edge_ipv4"] == "52.63.211.116"
    assert info["cname_target"] == "applyxai.com"
