"""Automatic <institute-name>.<PLATFORM_ZONE> subdomain when an institute registers."""

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from backend.app.core.config import Settings, settings
from backend.app.models import (
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteDomainEvent,
    InstituteStatus,
    User,
)
from backend.app.services import domain_names, institute_service
from backend.app.services import institute_subdomain_service as subdomains
from backend.app.services.hostname_resolver import (
    INSTITUTE_INACTIVE,
    NOT_SERVING,
    SERVING,
    resolve_hostname,
)
from backend.tests.test_settings import PRODUCTION_OK


@pytest.fixture
def auto(monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", True)
    monkeypatch.setattr(settings, "APP_ENV", "development")


def _register(db, name: str, email: str | None = None, status=InstituteStatus.ACTIVE) -> Institute:
    user = User(email=email or f"{len(name)}{abs(hash(name))}@example.com", password_hash="hash")
    db.add(user)
    db.flush()
    institute = institute_service.register(db, user, name=name, contact_name="Contact", status=status)
    db.commit()
    return institute


def _domains(db, institute: Institute) -> list[InstituteDomain]:
    return list(db.scalars(select(InstituteDomain).where(InstituteDomain.institute_id == institute.id)))


@pytest.mark.parametrize("name, label", [
    ("Harbor College", "harbor-college"),
    ("  St. Xavier's  Institute of Technology  ", "st-xavier-s-institute-of-technology"),
    ("Université de Montréal", "universite-de-montreal"),
    ("IIT--Bombay!!", "iit-bombay"),
    ("123 Academy", "123-academy"),
    ("学院", "institute"),
    ("", "institute"),
    ("Admin", "admin-institute"),
    ("API", "api-institute"),
])
def test_slugify(name, label):
    assert subdomains.slugify(name) == label


def test_slug_is_a_valid_platform_label_even_when_long():
    label = subdomains.slugify("A" * 300)
    assert len(label) <= subdomains.MAX_LABEL
    normalized = domain_names.normalize_hostname(f"{label}.{domain_names.PLATFORM_ZONE}")
    assert normalized.domain_type == DomainType.PLATFORM_SUBDOMAIN


def test_nothing_is_created_while_the_flag_is_off(db, monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", False)
    institute = _register(db, "Harbor College")
    assert _domains(db, institute) == []


def test_registration_creates_a_serving_primary_subdomain(db, auto):
    institute = _register(db, "Harbor College")
    (domain,) = _domains(db, institute)
    assert domain.hostname == "harbor-college.applyxai.com"
    assert domain.domain_type == DomainType.PLATFORM_SUBDOMAIN
    assert domain.verification_status == DomainVerificationStatus.NOT_REQUIRED
    assert domain.routing_status == DomainRoutingStatus.READY
    assert domain.ssl_status == DomainSslStatus.NOT_REQUIRED
    assert domain.is_active and domain.is_primary
    assert domain.activated_at is not None
    events = [e.event_type for e in db.scalars(
        select(InstituteDomainEvent).where(InstituteDomainEvent.domain_id == domain.id))]
    assert events == [DomainEventType.CREATED, DomainEventType.ACTIVATED, DomainEventType.PRIMARY_SET]


def test_the_new_subdomain_resolves_to_its_institute(db, auto):
    institute = _register(db, "Harbor College")
    found = resolve_hostname(db, "harbor-college.applyxai.com", settings)
    assert found.outcome == SERVING
    assert found.institute_id == str(institute.id)


def test_a_pending_institute_holds_its_name_but_does_not_serve(db, auto):
    institute = _register(db, "Harbor College", status=InstituteStatus.PENDING)
    assert [d.hostname for d in _domains(db, institute)] == ["harbor-college.applyxai.com"]
    assert resolve_hostname(db, "harbor-college.applyxai.com", settings).outcome == INSTITUTE_INACTIVE
    institute.status = InstituteStatus.ACTIVE
    db.commit()
    assert resolve_hostname(db, "harbor-college.applyxai.com", settings).outcome == SERVING


def test_two_institutes_with_the_same_name_get_distinct_subdomains(db, auto):
    first = _register(db, "Harbor College", "a@example.com")
    second = _register(db, "Harbor College", "b@example.com")
    third = _register(db, "harbor college", "c@example.com")
    assert [_domains(db, row)[0].hostname for row in (first, second, third)] == [
        "harbor-college.applyxai.com",
        "harbor-college-2.applyxai.com",
        "harbor-college-3.applyxai.com",
    ]


def test_a_reserved_name_is_never_handed_out(db, auto):
    institute = _register(db, "Admin")
    assert _domains(db, institute)[0].hostname == "admin-institute.applyxai.com"


def test_provision_is_idempotent(db, auto):
    institute = _register(db, "Harbor College")
    again = subdomains.provision(db, institute)
    db.commit()
    assert again is not None and again.hostname == "harbor-college.applyxai.com"
    assert len(_domains(db, institute)) == 1


def test_a_removed_name_stays_reserved_during_cooldown(db, auto):
    from datetime import datetime, timezone
    first = _register(db, "Harbor College", "a@example.com")
    domain = _domains(db, first)[0]
    domain.is_active = False
    domain.is_primary = False
    domain.removed_at = datetime.now(timezone.utc)
    db.commit()
    second = _register(db, "Harbor College", "b@example.com")
    assert _domains(db, second)[0].hostname == "harbor-college-2.applyxai.com"


def test_production_creates_the_row_but_does_not_serve_it(db, auto, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    institute = _register(db, "Harbor College")
    (domain,) = _domains(db, institute)
    assert domain.hostname == "harbor-college.applyxai.com"
    assert not domain.is_active and not domain.is_primary
    assert domain.routing_status == DomainRoutingStatus.NOT_CONFIGURED
    assert domain.ssl_status == DomainSslStatus.PENDING
    assert resolve_hostname(db, domain.hostname, settings).outcome == NOT_SERVING


def test_a_database_problem_never_blocks_registration(db, auto, monkeypatch):
    from sqlalchemy.exc import OperationalError

    def boom(*args, **kwargs):
        raise OperationalError("insert", {}, Exception("down"))

    monkeypatch.setattr(subdomains, "_insert", boom)
    institute = _register(db, "Harbor College")
    assert db.get(Institute, institute.id) is not None
    assert _domains(db, institute) == []


def test_admin_created_institutes_get_one_too(db, auto):
    institute = institute_service.create_by_admin(
        db, name="Lakeside Academy", email="owner@lakeside.example", password="correct horse battery",
    )
    db.commit()
    assert _domains(db, institute)[0].hostname == "lakeside-academy.applyxai.com"


def test_backfill_covers_earlier_institutes_once(db, monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", False)
    older = _register(db, "Old College", "old@example.com")
    assert _domains(db, older) == []
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", True)
    monkeypatch.setattr(settings, "APP_ENV", "development")
    created = subdomains.backfill(db)
    db.commit()
    assert [d.hostname for d in created] == ["old-college.applyxai.com"]
    assert subdomains.backfill(db) == []


def test_local_zone_serves_wildcard_localhost_names(db, auto, monkeypatch):
    zone = "applyxai.localhost"
    for holder in (domain_names, subdomains):
        monkeypatch.setattr(holder, "PLATFORM_ZONE", zone)
    monkeypatch.setattr(settings, "ALLOW_DEV_LOCALHOST_DOMAINS", True)
    institute = _register(db, "Harbor College")
    assert _domains(db, institute)[0].hostname == "harbor-college.applyxai.localhost"
    found = resolve_hostname(db, "harbor-college.applyxai.localhost", settings)
    assert found.outcome == SERVING and found.institute_id == str(institute.id)
    # A different label under the zone is not an institute.
    assert resolve_hostname(db, "nobody.applyxai.localhost", settings).serving is False


def test_local_zone_is_not_trusted_unless_the_dev_flag_is_on(db, auto, monkeypatch):
    for holder in (domain_names, subdomains):
        monkeypatch.setattr(holder, "PLATFORM_ZONE", "applyxai.localhost")
    monkeypatch.setattr(settings, "ALLOW_DEV_LOCALHOST_DOMAINS", False)
    _register(db, "Harbor College")
    assert resolve_hostname(db, "harbor-college.applyxai.localhost", settings).serving is False


@pytest.mark.parametrize("zone", ["applyxai.localhost", "applyxai.test", "applyxai.local"])
def test_production_refuses_a_local_only_zone(zone):
    with pytest.raises(ValidationError, match="PLATFORM_ZONE"):
        Settings(**PRODUCTION_OK, PLATFORM_ZONE=zone)


def test_underscore_and_spaces_become_a_hyphenated_label():
    assert subdomains.slugify("ABC_Consulting") == "abc-consulting"
    assert subdomains.slugify("abc consultng") == "abc-consultng"


def test_migrate_to_current_zone_renames_instead_of_duplicating(db, monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", False)
    institute = _register(db, "Harbor College", "legacy@example.com")
    db.add(InstituteDomain(
        institute_id=institute.id,
        hostname="harbor-college.applyxai.localhost",
        domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.NOT_REQUIRED,
        is_active=True,
        is_primary=True,
    ))
    db.flush()
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", True)
    monkeypatch.setattr(settings, "APP_ENV", "development")
    for holder in (domain_names, subdomains):
        monkeypatch.setattr(holder, "PLATFORM_ZONE", "applyxai.test")
    moved = subdomains.migrate_to_current_zone(db)
    db.commit()
    assert moved == [("harbor-college.applyxai.localhost", "harbor-college.applyxai.test")]
    assert [d.hostname for d in _domains(db, institute)] == ["harbor-college.applyxai.test"]
    found = resolve_hostname(db, "harbor-college.applyxai.test", settings)
    assert found.outcome == SERVING and found.institute_id == str(institute.id)
    # Backfill afterwards creates nothing: the renamed row is the institute's subdomain.
    assert subdomains.backfill(db) == []


def test_hosts_lines_cover_the_apex_and_each_institute(db, auto):
    _register(db, "Harbor College", "hosts@example.com")
    assert subdomains.hosts_lines(db) == [
        "127.0.0.1 applyxai.com",
        "127.0.0.1 harbor-college.applyxai.com",
    ]


def test_zone_is_normalized_and_defaults_to_the_public_domain():
    assert Settings(_env_file=None, PLATFORM_ZONE=" .ApplyXAI.localhost. ").PLATFORM_ZONE == "applyxai.localhost"
    assert Settings(_env_file=None, PLATFORM_ZONE="").PLATFORM_ZONE == "applyxai.com"
