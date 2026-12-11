"""Provider-independent DNS diagnostics.

The default publisher and lookup do not contact a DNS host and do not change a
zone. Ownership still uses the Phase 3 TXT challenge. An A or CNAME answer is
not ownership and does not verify or activate a domain.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.models.enums import DomainType
from backend.app.services.domain_names import PLATFORM_ZONE, normalized_hostname

MATCHES_EDGE = "matches_edge"
MISSING = "missing"
WRONG_TARGET = "wrong_target"
CONFLICT = "conflict"
APEX_CNAME = "apex_cname_unsupported"
NOT_CONFIGURED = "not_configured"


@dataclass(frozen=True)
class DnsRecord:
    record_type: str
    value: str


@dataclass(frozen=True)
class DnsDiagnostic:
    hostname: str
    outcome: str
    points_at_edge: bool
    message: str
    records: tuple[DnsRecord, ...] = ()

    def log_fields(self) -> dict:
        return {
            "event": "edge_dns_diagnostic",
            "hostname": self.hostname,
            "outcome": self.outcome,
            "points_at_edge": self.points_at_edge,
            "message": self.message,
            "record_count": len(self.records),
        }


class DnsLookup(Protocol):
    def lookup(self, hostname: str) -> list[DnsRecord]:
        """Return the direct records for one exact name. Do not follow a CNAME."""


class DnsPublisher(Protocol):
    def publish(self, name: str, record_type: str, value: str) -> None:
        """Create or replace one record. Implementations must be idempotent."""


class UnconfiguredDnsLookup:
    """No resolver credentials and no network query."""

    def lookup(self, hostname: str) -> list[DnsRecord]:
        raise AppError(
            "DNS_PROVIDER_NOT_CONFIGURED",
            "No DNS resolver is configured. No live query was sent and no domain was changed.",
            503,
        )


class UnconfiguredDnsPublisher:
    """Refuses to write a zone. This is the production default."""

    def publish(self, name: str, record_type: str, value: str) -> None:
        raise AppError(
            "DNS_PROVIDER_NOT_CONFIGURED",
            "No DNS provider credentials are configured. No live record was created or changed.",
            503,
        )


class MapDnsLookup:
    """Deterministic records for tests. This is not live DNS."""

    def __init__(self, records: dict[str, list[DnsRecord]] | None = None):
        self.records = records or {}

    def lookup(self, hostname: str) -> list[DnsRecord]:
        return list(self.records.get(hostname, []))


class SystemDnsLookup:
    """Live A / AAAA / CNAME lookup via the OS resolver (dnspython). Does not follow CNAME."""

    def lookup(self, hostname: str) -> list[DnsRecord]:
        try:
            import dns.resolver
        except ImportError as exc:
            raise AppError(
                "DNS_PROVIDER_NOT_CONFIGURED",
                "dnspython is not installed. No live DNS query was sent.",
                503,
            ) from exc
        name = normalized_hostname(hostname)
        found: list[DnsRecord] = []
        for rtype in ("CNAME", "A", "AAAA"):
            try:
                answers = dns.resolver.resolve(name, rtype)
            except Exception:
                continue
            for rdata in answers:
                value = str(rdata).rstrip(".")
                found.append(DnsRecord(rtype, value))
            # If a CNAME exists, stop — diagnose treats CNAME alone as routing.
            if rtype == "CNAME" and found:
                break
        return found


def get_dns_lookup() -> DnsLookup:
    """Live system DNS when an edge address is configured; otherwise fail closed."""
    from backend.app.core.config import get_settings

    settings = get_settings()
    if settings.edge_addresses:
        return SystemDnsLookup()
    return UnconfiguredDnsLookup()


def get_dns_publisher() -> DnsPublisher:
    return UnconfiguredDnsPublisher()


def wildcard_plan(settings: Settings) -> dict:
    """The record an operator would add. This function does not publish it."""
    address = settings.EDGE_IPV4.strip()
    return {
        "provider": settings.DNS_PROVIDER,
        "publish": False,
        "zone": PLATFORM_ZONE,
        "change": {
            "name": f"*.{PLATFORM_ZONE}",
            "type": "A",
            "value": address or "<EDGE_IPV4>",
        },
        "preserve": [
            f"{PLATFORM_ZONE} A",
            f"www.{PLATFORM_ZONE} CNAME",
            f"{PLATFORM_ZONE} MX",
            f"{PLATFORM_ZONE} TXT",
        ],
        "message": "Wildcard DNS is not published by the application.",
    }


def diagnose(hostname: str, records: list[DnsRecord], settings: Settings, domain_type: DomainType) -> DnsDiagnostic:
    name = normalized_hostname(hostname)
    if settings.DNS_PROVIDER == "none" and not settings.edge_addresses:
        return DnsDiagnostic(
            name, NOT_CONFIGURED, False,
            "Edge addresses are not configured, so DNS was not accepted as routing proof.",
            tuple(records),
        )
    if not settings.edge_addresses:
        return DnsDiagnostic(
            name, NOT_CONFIGURED, False,
            "EDGE_IPV4 or EDGE_IPV6 must be set before a DNS answer can mark routing ready.",
            tuple(records),
        )
    routing = [record for record in records if record.record_type in {"A", "AAAA", "CNAME"}]
    if not routing:
        return DnsDiagnostic(name, MISSING, False, "No A, AAAA, or CNAME record was observed.", tuple(records))
    types = {record.record_type for record in routing}
    if "CNAME" in types and types != {"CNAME"}:
        return DnsDiagnostic(name, CONFLICT, False, "CNAME is present beside address records.", tuple(records))
    if len([record for record in routing if record.record_type == "CNAME"]) > 1:
        return DnsDiagnostic(name, CONFLICT, False, "More than one CNAME was observed.", tuple(records))
    if domain_type == DomainType.CUSTOM_APEX and "CNAME" in types:
        return DnsDiagnostic(
            name, APEX_CNAME, False,
            "A custom apex needs A or AAAA records at this edge. Apex CNAME is not accepted because it conflicts with MX and is not supported by every provider.",
            tuple(records),
        )
    if "CNAME" in types:
        target = routing[0].value.rstrip(".").lower()
        if target != PLATFORM_ZONE:
            return DnsDiagnostic(name, WRONG_TARGET, False, "CNAME does not point at the platform edge.", tuple(records))
        return DnsDiagnostic(name, MATCHES_EDGE, True, "CNAME points at the platform edge.", tuple(records))
    addresses = {record.value.strip() for record in routing}
    if not addresses <= settings.edge_addresses:
        if addresses & settings.edge_addresses:
            return DnsDiagnostic(name, CONFLICT, False, "Address records point at more than the approved edge.", tuple(records))
        return DnsDiagnostic(name, WRONG_TARGET, False, "Address records do not point at the approved edge.", tuple(records))
    return DnsDiagnostic(name, MATCHES_EDGE, True, "Address records point at the approved edge.", tuple(records))
