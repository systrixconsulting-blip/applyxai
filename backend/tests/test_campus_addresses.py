"""Campus addresses on the settings page: auto subdomain, custom subdomain, custom domain."""

import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import (
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteStatus,
    User,
)
from backend.app.services import domain_names, institute_service
from backend.app.services import institute_subdomain_service as subdomains


@pytest.fixture
def auto(monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", True)
    monkeypatch.setattr(settings, "APP_ENV", "development")


def _campus(db, name="Harbor College", status=InstituteStatus.ACTIVE):
    user = User(email=f"dean-{abs(hash(name))}@example.com", password_hash="x")
    db.add(user)
    db.flush()
    institute = institute_service.register(db, user, name=name, contact_name="Dean", status=status)
    db.commit()
    return user, institute


def _row(db, hostname):
    return db.scalar(select(InstituteDomain).where(InstituteDomain.hostname == hostname))


def test_nothing_is_added_until_the_campus_asks(db, auto):
    _user, institute = _campus(db)
    domains = institute_service.campus_domains(db, institute)
    assert domains["subdomain"]["hostname"] == "harbor-college.applyxai.com"
    assert domains["subdomain"]["status"] == "active"
    assert domains["custom_subdomain"] is None      # the page shows "Not added"
    assert domains["custom_domain"] is None


def test_a_campus_without_auto_subdomain_shows_all_three_as_empty(db, monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", False)
    _user, institute = _campus(db)
    assert institute_service.campus_domains(db, institute) == {
        "subdomain": None, "custom_subdomain": None, "custom_domain": None,
    }


def test_custom_subdomain_is_registered_and_shown_as_awaiting_verification(db, auto):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"custom_subdomain": "Students.Harbor.edu.in"}, actor=user)
    db.commit()
    assert institute.settings["custom_subdomain"] == "students.harbor.edu.in"
    row = _row(db, "students.harbor.edu.in")
    assert row is not None and row.domain_type == DomainType.CUSTOM_SUBDOMAIN
    assert row.verification_status == DomainVerificationStatus.PENDING and row.is_active is False
    shown = institute_service.campus_domains(db, institute)["custom_subdomain"]
    assert shown["hostname"] == "students.harbor.edu.in"
    assert shown["url"] == "https://students.harbor.edu.in"
    assert shown["status"] == "pending_verification"
    assert shown["status_label"] == "Awaiting DNS verification"
    assert institute_service.campus_domains(db, institute)["custom_domain"] is None


def test_custom_domain_and_custom_subdomain_coexist(db, auto):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {
        "custom_domain": "harbor.edu.in", "custom_subdomain": "students.harbor.edu.in",
    }, actor=user)
    db.commit()
    domains = institute_service.campus_domains(db, institute)
    assert domains["subdomain"]["hostname"] == "harbor-college.applyxai.com"
    assert domains["custom_subdomain"]["hostname"] == "students.harbor.edu.in"
    assert domains["custom_domain"]["hostname"] == "harbor.edu.in"
    assert institute_service.campus_links(db, institute) == {
        "subdomain": "https://harbor-college.applyxai.com",
        "custom_subdomain": "https://students.harbor.edu.in",
        "custom_domain": "https://harbor.edu.in",
    }
    out = institute_service.institute_out(db, institute)
    assert out["domains"] == domains and out["settings"]["custom_subdomain"] == "students.harbor.edu.in"


def test_a_custom_subdomain_must_have_a_prefix_and_not_be_a_platform_name(db, auto):
    user, institute = _campus(db)
    with pytest.raises(AppError) as apex:
        institute_service.save_settings(db, institute, {"custom_subdomain": "harbor.edu.in"}, actor=user)
    assert apex.value.code == "NOT_CUSTOM_SUBDOMAIN"
    with pytest.raises(AppError) as platform:
        institute_service.save_settings(db, institute, {"custom_subdomain": "harbor-2.applyxai.com"}, actor=user)
    assert platform.value.code == "NOT_CUSTOM_DOMAIN"
    assert _row(db, "harbor.edu.in") is None


def test_clearing_a_custom_subdomain_keeps_the_registered_name(db, auto):
    user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"custom_subdomain": "students.harbor.edu.in"}, actor=user)
    institute_service.save_settings(db, institute, {"custom_subdomain": ""}, actor=user)
    db.commit()
    assert institute.settings["custom_subdomain"] == ""
    assert _row(db, "students.harbor.edu.in") is not None


def test_another_campus_cannot_take_a_registered_custom_subdomain(db, auto):
    user, first = _campus(db, "Harbor College")
    _user2, second = _campus(db, "Lakeside Academy")
    institute_service.save_settings(db, first, {"custom_subdomain": "students.shared.edu.in"}, actor=user)
    with pytest.raises(AppError) as caught:
        institute_service.save_settings(db, second, {"custom_subdomain": "students.shared.edu.in"}, actor=user)
    assert caught.value.code == "HOSTNAME_RESERVED"


def test_a_pending_campus_shows_its_subdomain_as_waiting_for_approval(db, auto):
    _user, institute = _campus(db, status=InstituteStatus.PENDING)
    shown = institute_service.campus_domains(db, institute)["subdomain"]
    assert shown["status"] == "waiting_approval"
    assert shown["status_label"] == "Waiting for campus approval"


def test_production_subdomain_is_reserved_but_not_serving(db, auto, monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    _user, institute = _campus(db)
    shown = institute_service.campus_domains(db, institute)["subdomain"]
    assert shown["status"] == "pending" and shown["is_active"] is False


def test_local_zone_links_use_http_and_custom_names_stay_https(db, auto, monkeypatch):
    for holder in (domain_names, subdomains):
        monkeypatch.setattr(holder, "PLATFORM_ZONE", "applyxai.test")
    user, institute = _campus(db, "Abc Consulting")
    institute_service.save_settings(db, institute, {"custom_subdomain": "students.abc.edu.in"}, actor=user)
    db.commit()
    links = institute_service.campus_links(db, institute)
    assert links["subdomain"] == "http://abc-consulting.applyxai.test"
    assert links["custom_subdomain"] == "https://students.abc.edu.in"


def test_a_name_typed_but_not_yet_registered_is_shown_as_requested(db, monkeypatch):
    monkeypatch.setattr(settings, "AUTO_INSTITUTE_SUBDOMAIN", False)
    _user, institute = _campus(db)
    institute_service.save_settings(db, institute, {"custom_subdomain": "students.harbor.edu.in"})  # no actor
    db.commit()
    assert _row(db, "students.harbor.edu.in") is None
    shown = institute_service.campus_domains(db, institute)["custom_subdomain"]
    assert shown["status"] == "requested" and shown["hostname"] == "students.harbor.edu.in"
