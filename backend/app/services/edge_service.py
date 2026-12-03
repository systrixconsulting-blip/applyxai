"""Connect DNS and certificate observations to the existing domain lifecycle.

This service never sets ``is_active``. Activation remains Phase 3. A failed or
expired certificate clears serving because the database check requires SSL to
be active while a domain is serving. TXT verification is not performed here.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.core.errors import AppError
from backend.app.models import (
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    Institute,
    InstituteDomain,
    InstituteDomainCertificate,
    InstituteStatus,
    User,
)
from backend.app.services import domain_service
from backend.app.services.edge_dns import (
    MATCHES_EDGE,
    NOT_CONFIGURED,
    DnsDiagnostic,
    DnsLookup,
    diagnose,
)
from backend.app.services.edge_tls import (
    CertificateObservation,
    covers,
    reject_key_material,
    renewal_due,
)

log = logging.getLogger("applyxai.edge")


def observe_dns(
    db: Session,
    admin: User,
    institute_id: uuid.UUID,
    domain_id: uuid.UUID,
    lookup: DnsLookup,
    settings: Settings,
) -> dict:
    institute = _institute(db, institute_id)
    domain = _domain(db, institute.id, domain_id)
    try:
        records = lookup.lookup(domain.hostname)
    except AppError as exc:
        diagnostic = DnsDiagnostic(domain.hostname, NOT_CONFIGURED, False, exc.message)
        _audit(db, admin, institute, domain, "domain.dns_check", outcome=diagnostic.outcome)
        _log(diagnostic.log_fields(), method="dns_check")
        return _dns_body(domain, diagnostic, changed=False)
    diagnostic = diagnose(domain.hostname, records, settings, domain.domain_type)
    changed = _apply_routing(db, admin, institute, domain, diagnostic)
    _audit(db, admin, institute, domain, "domain.dns_check", outcome=diagnostic.outcome)
    _log(diagnostic.log_fields(), method="dns_check")
    return _dns_body(domain, diagnostic, changed=changed)


def record_certificate(
    db: Session,
    admin: User,
    institute_id: uuid.UUID,
    domain_id: uuid.UUID,
    observation: CertificateObservation,
    *,
    now: datetime | None = None,
    within_days: int = 14,
) -> dict:
    reject_key_material(observation)
    institute = _institute(db, institute_id)
    domain = _domain(db, institute.id, domain_id)
    now = now or datetime.now(timezone.utc)
    matched = observation.installed and observation.chain_valid and covers(domain.hostname, observation.hostnames)
    current = observation.not_after > now
    row = InstituteDomainCertificate(
        domain_id=domain.id,
        issuer=observation.issuer[:64],
        issued_at=observation.not_before,
        expires_at=observation.not_after,
        last_renewal_attempt_at=now,
    )
    if matched and not current:
        row.status = DomainSslStatus.EXPIRED
        row.last_error_code = "CERTIFICATE_EXPIRED"
        row.last_error = "The observed certificate has expired."
        _fail_ssl(db, admin, institute, domain, expired=True)
        message = row.last_error
    elif matched and current:
        row.status = DomainSslStatus.RENEWAL_PENDING if renewal_due(observation.not_after, now, within_days) else DomainSslStatus.ACTIVE
        domain.ssl_status = DomainSslStatus.ACTIVE
        row.last_renewed_at = now
        message = "Certificate is installed and covers this hostname."
    else:
        row.status = DomainSslStatus.FAILED
        row.last_error_code = "CERTIFICATE_NOT_VERIFIED"
        row.last_error = "The certificate is missing, does not chain, or does not cover this hostname."
        _fail_ssl(db, admin, institute, domain)
        message = row.last_error
    db.add(row)
    db.flush()
    _audit(db, admin, institute, domain, "domain.certificate.observe", outcome=row.status.value)
    _log({
        "event": "edge_certificate_observation",
        "hostname": domain.hostname,
        "outcome": row.status.value,
        "issuer": row.issuer,
        "expires_at": observation.not_after.isoformat(),
    })
    return {
        "domain_id": str(domain.id),
        "hostname": domain.hostname,
        "ssl_status": domain.ssl_status.value,
        "is_active": domain.is_active,
        "certificate_status": row.status.value,
        "message": message,
    }


def review_stored_certificate(
    db: Session,
    admin: User,
    institute_id: uuid.UUID,
    domain_id: uuid.UUID,
    *,
    now: datetime | None = None,
    within_days: int = 14,
) -> dict:
    institute = _institute(db, institute_id)
    domain = _domain(db, institute.id, domain_id)
    now = now or datetime.now(timezone.utc)
    row = db.scalar(
        select(InstituteDomainCertificate)
        .where(InstituteDomainCertificate.domain_id == domain.id)
        .order_by(InstituteDomainCertificate.created_at.desc())
    )
    if row is None or row.expires_at is None:
        _audit(db, admin, institute, domain, "domain.certificate.review", outcome="not_issued")
        return {"domain_id": str(domain.id), "ssl_status": domain.ssl_status.value, "outcome": "not_issued", "is_active": domain.is_active}
    if row.expires_at <= now:
        row.status = DomainSslStatus.EXPIRED
        row.last_error_code = "CERTIFICATE_EXPIRED"
        row.last_error = "The stored certificate has expired."
        _fail_ssl(db, admin, institute, domain, expired=True)
        outcome = "expired"
    elif renewal_due(row.expires_at, now, within_days) and domain.ssl_status == DomainSslStatus.ACTIVE:
        row.status = DomainSslStatus.RENEWAL_PENDING
        row.last_renewal_attempt_at = now
        outcome = "renewal_due"
    else:
        outcome = row.status.value
    db.flush()
    _audit(db, admin, institute, domain, "domain.certificate.review", outcome=outcome)
    _log({"event": "edge_certificate_review", "hostname": domain.hostname, "outcome": outcome})
    return {
        "domain_id": str(domain.id),
        "hostname": domain.hostname,
        "ssl_status": domain.ssl_status.value,
        "is_active": domain.is_active,
        "outcome": outcome,
        "expires_at": row.expires_at.isoformat(),
    }


def _apply_routing(db: Session, admin: User, institute: Institute, domain: InstituteDomain, diagnostic: DnsDiagnostic) -> bool:
    if diagnostic.outcome == NOT_CONFIGURED:
        return False
    if domain.released_at is not None or domain.removed_at is not None or domain.suspended_at is not None:
        return False
    if institute.status != InstituteStatus.ACTIVE:
        return False
    if diagnostic.outcome == MATCHES_EDGE and domain.routing_status != DomainRoutingStatus.SUSPENDED:
        if domain.routing_status != DomainRoutingStatus.READY:
            domain.routing_status = DomainRoutingStatus.READY
            domain.updated_by = admin.id
            db.flush()
            return True
        return False
    if diagnostic.outcome == MATCHES_EDGE:
        return False
    if domain.routing_status == DomainRoutingStatus.FAILED and not domain.is_active:
        return False
    domain.routing_status = DomainRoutingStatus.FAILED
    if domain.is_active:
        _clear_serving(db, admin, institute, domain)
    domain.updated_by = admin.id
    db.flush()
    return True


def _fail_ssl(db: Session, admin: User, institute: Institute, domain: InstituteDomain, *, expired: bool = False) -> None:
    domain.ssl_status = DomainSslStatus.EXPIRED if expired else DomainSslStatus.FAILED
    if domain.is_active:
        _clear_serving(db, admin, institute, domain)
    domain.updated_by = admin.id
    db.flush()


def _clear_serving(db: Session, admin: User, institute: Institute, domain: InstituteDomain) -> None:
    was_primary = domain.is_primary
    domain.is_active = False
    domain.is_primary = False
    db.flush()
    if was_primary:
        domain_service._event(db, domain, admin, DomainEventType.PRIMARY_CLEARED, "primary", "alias", "edge")
        domain_service._promote_primary(db, admin, institute, except_id=domain.id)


def _dns_body(domain: InstituteDomain, diagnostic: DnsDiagnostic, *, changed: bool) -> dict:
    return {
        "domain_id": str(domain.id),
        "hostname": diagnostic.hostname,
        "outcome": diagnostic.outcome,
        "points_at_edge": diagnostic.points_at_edge,
        "message": diagnostic.message,
        "routing_status": domain.routing_status.value,
        "verification_status": domain.verification_status.value,
        "ssl_status": domain.ssl_status.value,
        "is_active": domain.is_active,
        "changed": changed,
        "live_query": False,
    }


def _institute(db: Session, institute_id: uuid.UUID) -> Institute:
    from backend.app.services.institute_service import get_institute
    return get_institute(db, institute_id)


def _domain(db: Session, institute_id: uuid.UUID, domain_id: uuid.UUID) -> InstituteDomain:
    domain = db.get(InstituteDomain, domain_id)
    if domain is None or domain.institute_id != institute_id:
        raise AppError("DOMAIN_NOT_FOUND", "Domain not found.", 404)
    return domain


def _audit(db: Session, admin: User, institute: Institute, domain: InstituteDomain, action: str, **details) -> None:
    domain_service._admin(db, admin, institute, domain, action, **details)


def _log(fields: dict, **extra) -> None:
    reserved = {"args", "message", "msg", "name", "levelname", "pathname", "filename", "module"}
    safe = {
        key: value
        for key, value in {**fields, **extra}.items()
        if key not in reserved and "PRIVATE KEY" not in str(value)
    }
    log.info(str(safe.get("event", "edge_infrastructure")), extra=safe)
