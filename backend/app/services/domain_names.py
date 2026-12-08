"""Hostname normalization for institute domains.

The same rules are used for registration and for every later comparison.
A client-supplied domain type is accepted only when it matches the normalized name.

Custom apex and custom subdomain are split with the Public Suffix List snapshot
bundled in ``publicsuffixlist``. Unknown suffixes are rejected. This module does
not count labels and does not download a newer list. Update suffix data by
installing a newer pinned release of that package.
"""

from __future__ import annotations

import ipaddress

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.enums import DomainType

# applyxai.com in production. Local development sets PLATFORM_ZONE=applyxai.test.
PLATFORM_ZONE = settings.PLATFORM_ZONE

# First labels the platform keeps for itself. A customer cannot register them.
RESERVED_LABELS = frozenset({
    "api", "admin", "app", "www", "mail", "smtp", "ns", "status", "static", "assets", "cdn",
    "auth", "login", "support", "billing", "partner", "partners", "internal", "agent",
    "wildcard", "localhost",
})

_LABEL = r"(?!-)[a-z0-9-]{1,63}(?<!-)"
_PSL = None


class NormalizedHostname:
    def __init__(self, hostname: str, domain_type: DomainType):
        self.hostname = hostname
        self.domain_type = domain_type


def normalized_hostname(raw: str) -> str:
    """Return the A-label hostname used for exact comparison.

    This is the same normalizer as registration. It does not classify the name
    and it does not decide whether a platform label is reserved.
    """
    return _normalize(raw)


def normalize_hostname(raw: str, claimed_type: DomainType | None = None) -> NormalizedHostname:
    """Return the A-label hostname and the type it actually is.

    `claimed_type` is rejected when it disagrees with the name. It is never trusted alone.
    """
    hostname = _normalize(raw)
    domain_type = _classify(hostname)
    if claimed_type is not None and claimed_type != domain_type:
        raise AppError(
            "DOMAIN_TYPE_MISMATCH",
            "The domain type does not match this hostname.",
            422,
        )
    return NormalizedHostname(hostname, domain_type)


def _normalize(raw: str) -> str:
    if raw is None or not isinstance(raw, str):
        raise _invalid("Enter a hostname.")
    name = raw.strip()
    if not name or any(ch.isspace() for ch in name):
        raise _invalid("Enter a hostname without spaces.")
    if "://" in name or "/" in name or "?" in name or "#" in name or "@" in name or "\\" in name:
        raise _invalid("Enter a hostname, not a URL.")
    if name.endswith("."):
        name = name[:-1]
    if ":" in name or name.startswith(".") or ".." in name:
        raise _invalid("This hostname is not valid.")
    try:
        name = name.encode("idna").decode("ascii")
    except UnicodeError:
        raise _invalid("This hostname is not valid.") from None
    name = name.lower()
    if len(name) > 253 or "_" in name:
        raise _invalid("This hostname is not valid.")
    try:
        ipaddress.ip_address(name)
    except ValueError:
        pass
    else:
        raise _invalid("An IP address cannot be an institute domain.")
    labels = name.split(".")
    if any(not _label_ok(label) for label in labels):
        raise _invalid("This hostname is not valid.")
    return name


def _label_ok(label: str) -> bool:
    import re
    return re.fullmatch(_LABEL, label) is not None


def _classify(hostname: str) -> DomainType:
    if hostname == PLATFORM_ZONE or hostname.endswith("." + PLATFORM_ZONE):
        return _platform_name(hostname)
    registrable = _registrable(hostname)
    if hostname == registrable:
        return DomainType.CUSTOM_APEX
    if hostname.endswith("." + registrable):
        return DomainType.CUSTOM_SUBDOMAIN
    raise _unavailable()


def _platform_name(hostname: str) -> DomainType:
    """A customer name may be one label under applyxai.com, and nothing else in that zone."""
    if hostname == PLATFORM_ZONE or hostname == f"www.{PLATFORM_ZONE}":
        raise _reserved()
    labels = hostname.split(".")
    zone_labels = PLATFORM_ZONE.split(".")
    if labels[-len(zone_labels):] != zone_labels or len(labels) != len(zone_labels) + 1:
        raise _reserved()
    if labels[0] in RESERVED_LABELS:
        raise _reserved()
    return DomainType.PLATFORM_SUBDOMAIN


def _registrable(hostname: str) -> str:
    """Return the eTLD+1. Refuse to guess when the suffix list cannot classify the name."""
    try:
        suffix_list = _suffix_list()
        suffix = suffix_list.publicsuffix(hostname)
        registrable = suffix_list.privatesuffix(hostname)
    except AppError:
        raise
    except Exception:
        raise _unavailable() from None
    if not suffix or not registrable:
        raise _invalid("This hostname is not under a public suffix.")
    registrable = _text(registrable)
    if not registrable or registrable == _text(suffix):
        raise _invalid("This hostname is not under a public suffix.")
    return registrable


def _suffix_list():
    global _PSL
    if _PSL is not None:
        return _PSL
    try:
        from publicsuffixlist import PublicSuffixList
        loaded = PublicSuffixList(accept_unknown=False, only_icann=True)
    except Exception:
        raise _unavailable() from None
    _PSL = loaded
    return _PSL


def _text(value) -> str:
    if isinstance(value, bytes):
        value = value.decode("ascii")
    return str(value).strip().lower()


def _invalid(message: str) -> AppError:
    return AppError("INVALID_HOSTNAME", message, 422)


def _reserved() -> AppError:
    return AppError(
        "HOSTNAME_RESERVED",
        "This hostname is reserved by the platform.",
        422,
    )


def _unavailable() -> AppError:
    return AppError(
        "SUFFIX_LIST_UNAVAILABLE",
        "Domain classification is unavailable.",
        503,
    )
