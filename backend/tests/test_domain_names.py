"""Public-suffix classification. Label count is not the rule."""

import pytest

from backend.app.core.errors import AppError
from backend.app.models.enums import DomainType
from backend.app.services import domain_names
from backend.app.services.domain_names import normalize_hostname


@pytest.mark.parametrize("hostname, expected", [
    ("abc.applyxai.com", DomainType.PLATFORM_SUBDOMAIN),
    ("ABC.Applyxai.com.", DomainType.PLATFORM_SUBDOMAIN),
    ("college.edu.in", DomainType.CUSTOM_APEX),
    ("careers.college.edu.in", DomainType.CUSTOM_SUBDOMAIN),
    ("dept.careers.college.edu.in", DomainType.CUSTOM_SUBDOMAIN),
    ("example.co.uk", DomainType.CUSTOM_APEX),
    ("jobs.example.co.uk", DomainType.CUSTOM_SUBDOMAIN),
    ("company.com", DomainType.CUSTOM_APEX),
    ("careers.company.com", DomainType.CUSTOM_SUBDOMAIN),
    ("college.in", DomainType.CUSTOM_APEX),
    ("college.co.in", DomainType.CUSTOM_APEX),
    ("careers.college.co.in", DomainType.CUSTOM_SUBDOMAIN),
    ("college.org.in", DomainType.CUSTOM_APEX),
    ("dept.careers.college.org.in", DomainType.CUSTOM_SUBDOMAIN),
    ("example.com.au", DomainType.CUSTOM_APEX),
    ("jobs.example.com.au", DomainType.CUSTOM_SUBDOMAIN),
    ("www.college.edu.in", DomainType.CUSTOM_SUBDOMAIN),
])
def test_public_suffix_classification(hostname, expected):
    parsed = normalize_hostname(hostname)
    assert parsed.domain_type is expected


def test_unicode_and_punycode_are_the_same_apex():
    unicode_name = normalize_hostname("münchen.de")
    punycode = normalize_hostname("xn--mnchen-3ya.de")
    assert unicode_name.hostname == punycode.hostname == "xn--mnchen-3ya.de"
    assert unicode_name.domain_type is DomainType.CUSTOM_APEX
    assert punycode.domain_type is DomainType.CUSTOM_APEX


def test_unicode_subdomain_stays_a_subdomain():
    parsed = normalize_hostname("bücher.münchen.de")
    assert parsed.hostname == "xn--bcher-kva.xn--mnchen-3ya.de"
    assert parsed.domain_type is DomainType.CUSTOM_SUBDOMAIN
    assert normalize_hostname(parsed.hostname).domain_type is DomainType.CUSTOM_SUBDOMAIN


@pytest.mark.parametrize("hostname", [
    "applyxai.com",
    "www.applyxai.com",
    "api.applyxai.com",
    "admin.applyxai.com",
    "localhost.applyxai.com",
    "staff.campus.applyxai.com",
    "campus.staff.applyxai.com",
])
def test_platform_namespace_cannot_be_claimed(hostname):
    with pytest.raises(AppError) as caught:
        normalize_hostname(hostname)
    assert caught.value.code == "HOSTNAME_RESERVED"
    with pytest.raises(AppError) as claimed:
        normalize_hostname(hostname, DomainType.CUSTOM_APEX)
    assert claimed.value.code == "HOSTNAME_RESERVED"


@pytest.mark.parametrize("hostname", [
    "college.notarealtld",
    "co.uk",
    "edu.in",
    "com.au",
    "org.in",
    "co.in",
    "com",
    "in",
])
def test_invalid_public_suffix_is_rejected(hostname):
    with pytest.raises(AppError) as caught:
        normalize_hostname(hostname)
    assert caught.value.code == "INVALID_HOSTNAME"


@pytest.mark.parametrize("hostname, claimed", [
    ("college.edu.in", DomainType.CUSTOM_SUBDOMAIN),
    ("careers.college.edu.in", DomainType.CUSTOM_APEX),
    ("example.co.uk", DomainType.CUSTOM_SUBDOMAIN),
    ("jobs.example.co.uk", DomainType.CUSTOM_APEX),
    ("company.com", DomainType.PLATFORM_SUBDOMAIN),
    ("abc.applyxai.com", DomainType.CUSTOM_APEX),
    ("abc.applyxai.com", DomainType.CUSTOM_SUBDOMAIN),
])
def test_declared_type_must_match_the_suffix_classification(hostname, claimed):
    with pytest.raises(AppError) as caught:
        normalize_hostname(hostname, claimed)
    assert caught.value.code == "DOMAIN_TYPE_MISMATCH"


def test_missing_suffix_list_does_not_fall_back_to_label_count(monkeypatch):
    def broken():
        raise RuntimeError("suffix snapshot missing")

    monkeypatch.setattr(domain_names, "_suffix_list", broken)
    with pytest.raises(AppError) as caught:
        normalize_hostname("college.edu.in")
    assert caught.value.code == "SUFFIX_LIST_UNAVAILABLE"
    assert caught.value.status_code == 503
