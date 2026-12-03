"""ACME adapter boundary. The default client does not issue or renew a certificate.

Private keys are rejected and are never stored. A certificate becomes active
only when an observation says it is installed, chains, and covers the hostname.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from backend.app.core.errors import AppError
from backend.app.services.domain_names import PLATFORM_ZONE, normalized_hostname

RENEW_WITHIN_DAYS = 14


@dataclass(frozen=True)
class CertificateObservation:
    hostnames: tuple[str, ...]
    issuer: str
    not_before: datetime
    not_after: datetime
    chain_valid: bool
    installed: bool
    key_material: str = ""


class AcmeClient:
    def issue(self, hostnames: tuple[str, ...]) -> CertificateObservation:
        """Issue or renew one certificate. The return value contains no private key."""


class UnconfiguredAcmeClient:
    """No ACME account and no DNS-01 credential. Nothing is ordered."""

    def issue(self, hostnames: tuple[str, ...]) -> CertificateObservation:
        raise AppError(
            "ACME_PROVIDER_NOT_CONFIGURED",
            "No ACME account is configured. No certificate was ordered and SSL was not marked active.",
            503,
        )


def get_acme_client() -> AcmeClient:
    return UnconfiguredAcmeClient()


def reject_key_material(observation: CertificateObservation) -> None:
    blob = " ".join([observation.issuer, observation.key_material, *observation.hostnames])
    if "PRIVATE KEY" in blob or "BEGIN " in blob:
        raise AppError(
            "CERTIFICATE_MATERIAL_REJECTED",
            "Certificate private key material cannot be stored or logged.",
            422,
        )


def covers(hostname: str, names: tuple[str, ...]) -> bool:
    """Exact name, or one label under a wildcard SAN. A wildcard does not cover other zones."""
    host = normalized_hostname(hostname)
    accepted = {normalized_hostname(item) for item in names if item and "*" not in item}
    if host in accepted:
        return True
    for item in names:
        if not item.startswith("*."):
            continue
        parent = normalized_hostname(item[2:])
        prefix, dot, remainder = host.partition(".")
        if dot and remainder == parent and prefix and "." not in prefix and prefix != "*":
            return True
    return False


def renewal_due(not_after: datetime, now: datetime, within_days: int = RENEW_WITHIN_DAYS) -> bool:
    return now < not_after <= now + timedelta(days=within_days)


def wildcard_names() -> tuple[str, ...]:
    return (PLATFORM_ZONE, f"*.{PLATFORM_ZONE}")
