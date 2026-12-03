"""Exact hostname observation. This does not choose a tenant or change the request.

The host is the one already on the ASGI request URL. Uvicorn's ``--proxy-headers``
rewrites that URL from ``X-Forwarded-Host`` only when the immediate peer is in
``--forwarded-allow-ips``. This module does not read ``X-Forwarded-Host``,
a body, a query parameter, or a cookie. A client-supplied institute id is ignored.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.models import Institute, InstituteDomain, InstituteStatus
from backend.app.services.domain_names import normalized_hostname
from backend.app.services.domain_service import _ssl_ready

SERVING = "serving"
NOT_SERVING = "not_serving"
UNVERIFIED = "unverified"
SUSPENDED = "suspended"
REMOVED = "removed"
RELEASED = "released"
UNKNOWN = "unknown"
INVALID = "invalid"
INSTITUTE_INACTIVE = "institute_inactive"
DATABASE_FAILURE = "database_failure"

_SERVING_VERIFICATION = {"verified", "not_required"}
_INACTIVE_INSTITUTE = {
    InstituteStatus.PENDING,
    InstituteStatus.SUSPENDED,
    InstituteStatus.CLOSED,
}


@dataclass(frozen=True)
class HostnameResolution:
    outcome: str
    hostname: str | None = None
    domain_id: str | None = None
    institute_id: str | None = None
    domain_type: str | None = None
    verification_status: str | None = None
    routing_status: str | None = None
    ssl_status: str | None = None
    serving: bool = False
    failure: str | None = None

    def log_fields(self) -> dict:
        """Fields safe to log. Raw invalid input and secrets are not included."""
        return {
            "event": "tenant_hostname_resolution",
            "hostname": self.hostname,
            "outcome": self.outcome,
            "domain_id": self.domain_id,
            "institute_id": self.institute_id,
            "domain_type": self.domain_type,
            "verification_status": self.verification_status,
            "routing_status": self.routing_status,
            "ssl_status": self.ssl_status,
            "serving": self.serving,
            "failure": self.failure,
        }


def resolve_hostname(db: Session, raw_host: str, settings: Settings) -> HostnameResolution:
    try:
        hostname = normalized_hostname(raw_host)
    except AppError:
        return HostnameResolution(outcome=INVALID, failure="invalid_hostname")
    if _is_localhost(hostname) and not settings.dev_localhost_domains_enabled:
        return HostnameResolution(outcome=INVALID, hostname=hostname, failure="localhost_not_trusted")
    try:
        domain = _unreleased(db, hostname)
        if domain is None:
            released = _released(db, hostname)
            if released is None:
                return HostnameResolution(outcome=UNKNOWN, hostname=hostname)
            return _from_domain(released, RELEASED, serving=False)
        return _classify(db, domain)
    except SQLAlchemyError:
        return HostnameResolution(outcome=DATABASE_FAILURE, hostname=hostname, failure="database")


def _is_localhost(hostname: str) -> bool:
    return hostname == "localhost" or hostname.endswith(".localhost")


def _unreleased(db: Session, hostname: str) -> InstituteDomain | None:
    """The partial unique index allows one current registration. It wins over history."""
    return db.scalar(
        select(InstituteDomain).where(
            InstituteDomain.hostname == hostname,
            InstituteDomain.released_at.is_(None),
        )
    )


def _released(db: Session, hostname: str) -> InstituteDomain | None:
    """Used only when no current registration exists. Newest release is the stable choice."""
    return db.scalar(
        select(InstituteDomain)
        .where(
            InstituteDomain.hostname == hostname,
            InstituteDomain.released_at.is_not(None),
        )
        .order_by(InstituteDomain.released_at.desc(), InstituteDomain.id.desc())
        .limit(1)
    )


def _classify(db: Session, domain: InstituteDomain) -> HostnameResolution:
    if domain.removed_at is not None:
        return _from_domain(domain, REMOVED, serving=False)
    institute = db.get(Institute, domain.institute_id)
    if institute is None or institute.status in _INACTIVE_INSTITUTE:
        return _from_domain(domain, INSTITUTE_INACTIVE, serving=False)
    if domain.suspended_at is not None or domain.routing_status.value == "suspended":
        return _from_domain(domain, SUSPENDED, serving=False)
    if domain.verification_status.value not in _SERVING_VERIFICATION:
        return _from_domain(domain, UNVERIFIED, serving=False)
    if not domain.is_active or domain.routing_status.value != "ready" or not _ssl_ready(domain):
        return _from_domain(domain, NOT_SERVING, serving=False)
    return _from_domain(domain, SERVING, serving=True)


def _from_domain(domain: InstituteDomain, outcome: str, *, serving: bool) -> HostnameResolution:
    return HostnameResolution(
        outcome=outcome,
        hostname=domain.hostname,
        domain_id=str(domain.id),
        institute_id=str(domain.institute_id),
        domain_type=domain.domain_type.value,
        verification_status=domain.verification_status.value,
        routing_status=domain.routing_status.value,
        ssl_status=domain.ssl_status.value,
        serving=serving,
    )


def database_failure() -> HostnameResolution:
    return HostnameResolution(outcome=DATABASE_FAILURE, failure="database")
