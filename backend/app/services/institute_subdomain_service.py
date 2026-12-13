"""Automatic <institute-name>.<PLATFORM_ZONE> platform subdomain for a new institute.

Registration calls ``provision()`` once. The row is the same ``InstituteDomain`` an admin
would register by hand, so the hostname resolver, tenant context, and admin domain screens
need no special case.

- Local development (``APP_ENV != production``): the subdomain serves immediately and is the
  primary name. With ``PLATFORM_ZONE=applyxai.test`` the browser still needs a hosts entry per
  institute (``scripts/add_applyxai_test_hosts.ps1``), because ``.test`` does not auto-resolve.
- Production: the row is created inactive with routing and TLS pending until
  ``WILDCARD_EDGE_READY`` is true; then provision (and backfill activate) serve immediately.

This module never contacts DNS or a certificate authority. A failure here is logged and
never blocks institute registration.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import unicodedata
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import (
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteDomainEvent,
)
from backend.app.services.domain_names import PLATFORM_ZONE, RESERVED_LABELS, normalize_hostname

logger = logging.getLogger("applyxai.subdomain")

MAX_LABEL = 50          # leaves room for a numeric or random suffix inside the 63-character limit
NUMBERED_ATTEMPTS = 50
FALLBACK_LABEL = "institute"


def slugify(name: str) -> str:
    """A DNS label from an institute name. Accents fold to ASCII; everything else becomes a hyphen."""
    folded = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode("ascii")
    label = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    label = label[:MAX_LABEL].strip("-")
    if not label:
        label = FALLBACK_LABEL
    if label in RESERVED_LABELS:
        label = f"{label}-{FALLBACK_LABEL}"
    return label


def candidate_labels(name: str):
    base = slugify(name)
    yield base
    for number in range(2, NUMBERED_ATTEMPTS + 2):
        yield f"{base}-{number}"
    yield f"{base}-{secrets.token_hex(2)}"


def preferred_label_available(db: Session, label: str) -> dict:
    """Public availability check for registration. Never raises on taken names."""
    raw = (label or "").strip()
    if not raw:
        return {"available": False, "label": "", "hostname": "", "reason": "empty"}
    cleaned = slugify(raw)
    hostname = f"{cleaned}.{PLATFORM_ZONE}"
    if cleaned in RESERVED_LABELS:
        return {"available": False, "label": cleaned, "hostname": hostname, "reason": "reserved"}
    try:
        normalize_hostname(hostname, DomainType.PLATFORM_SUBDOMAIN)
    except AppError:
        return {"available": False, "label": cleaned, "hostname": hostname, "reason": "invalid"}
    if _taken(db, hostname):
        return {"available": False, "label": cleaned, "hostname": hostname, "reason": "taken"}
    return {"available": True, "label": cleaned, "hostname": hostname, "reason": "ok"}


def provision(
    db: Session,
    institute: Institute,
    *,
    actor_id: uuid.UUID | None = None,
    preferred_subdomain: str = "",
) -> InstituteDomain | None:
    """Create the institute's platform subdomain. Returns None when disabled or not possible."""
    if not settings.AUTO_INSTITUTE_SUBDOMAIN:
        return None
    try:
        existing = _current_platform_domain(db, institute.id)
        if existing is not None:
            return existing
        labels = []
        preferred_raw = (preferred_subdomain or "").strip()
        # Empty input must not run through slugify() — that maps blanks to FALLBACK_LABEL.
        preferred = slugify(preferred_raw) if preferred_raw else ""
        if preferred:
            labels.append(preferred)
        labels.extend(candidate_labels(institute.name))
        seen: set[str] = set()
        for label in labels:
            if not label or label in seen:
                continue
            seen.add(label)
            hostname = f"{label}.{PLATFORM_ZONE}"
            try:
                normalized = normalize_hostname(hostname, DomainType.PLATFORM_SUBDOMAIN)
            except AppError:
                continue
            if _taken(db, normalized.hostname):
                if preferred and label == preferred:
                    raise AppError(
                        "SUBDOMAIN_TAKEN",
                        f"The subdomain {hostname} is already taken. Choose another.",
                        409,
                    )
                continue
            domain = _insert(db, institute, normalized.hostname, actor_id)
            if domain is not None:
                if domain.is_active and os.environ.get("APPLYXAI_SKIP_NGINX_RELOAD", "").strip() not in {
                    "1", "true", "yes",
                }:
                    from backend.app.services import edge_allowlist_service
                    edge_allowlist_service.sync_edge_best_effort(
                        db, reason=f"provision:{normalized.hostname}",
                    )
                return domain
        logger.warning("institute_subdomain_exhausted", extra={"institute_id": str(institute.id)})
    except AppError:
        raise
    except SQLAlchemyError:
        logger.exception("institute_subdomain_failed", extra={"institute_id": str(institute.id)})
    return None


def backfill(db: Session) -> list[InstituteDomain]:
    """Give every institute without a platform subdomain one. Used for institutes created earlier."""
    migrate_to_current_zone(db)
    created: list[InstituteDomain] = []
    for institute in db.scalars(select(Institute).order_by(Institute.created_at.asc())):
        had = _current_platform_domain(db, institute.id) is not None
        domain = provision(db, institute)
        if domain is not None and not had:
            created.append(domain)
    return created


def activate_platform_when_edge_ready(db: Session) -> list[InstituteDomain]:
    """Flip pending platform subdomains to serving once WILDCARD_EDGE_READY is true."""
    if not _edge_ready():
        return []
    rows = list(db.scalars(
        select(InstituteDomain).where(
            InstituteDomain.domain_type == DomainType.PLATFORM_SUBDOMAIN,
            InstituteDomain.removed_at.is_(None),
            InstituteDomain.released_at.is_(None),
            InstituteDomain.suspended_at.is_(None),
            InstituteDomain.is_active.is_(False),
            InstituteDomain.hostname.like(f"%.{PLATFORM_ZONE}"),
        )
    ))
    activated: list[InstituteDomain] = []
    now = datetime.now(timezone.utc)
    for domain in rows:
        domain.verification_status = DomainVerificationStatus.NOT_REQUIRED
        domain.routing_status = DomainRoutingStatus.READY
        domain.ssl_status = DomainSslStatus.ACTIVE
        domain.is_active = True
        domain.activated_at = domain.activated_at or now
        if not _has_primary(db, domain.institute_id):
            domain.is_primary = True
        _event(db, domain, DomainEventType.ACTIVATED, "pending", "active", None)
        if domain.is_primary:
            _event(db, domain, DomainEventType.PRIMARY_SET, "", "primary", None)
        activated.append(domain)
    if activated:
        db.flush()
        if os.environ.get("APPLYXAI_SKIP_NGINX_RELOAD", "").strip() not in {"1", "true", "yes"}:
            from backend.app.services import edge_allowlist_service
            edge_allowlist_service.sync_edge_best_effort(db, reason="activate_platform_when_edge_ready")
    return activated


def migrate_to_current_zone(db: Session) -> list[tuple[str, str]]:
    """Rename platform subdomains from an old zone (e.g. applyxai.localhost) to PLATFORM_ZONE.

    Keeps the institute's single subdomain instead of creating a second one when the zone
    changes. A name already taken in the new zone is left alone for backfill() to resolve.
    Returns (old_hostname, new_hostname) pairs.
    """
    suffix = f".{PLATFORM_ZONE}"
    rows = list(db.scalars(
        select(InstituteDomain).where(
            InstituteDomain.domain_type == DomainType.PLATFORM_SUBDOMAIN,
            InstituteDomain.removed_at.is_(None),
            InstituteDomain.released_at.is_(None),
            InstituteDomain.hostname.not_like(f"%{suffix}"),
        )
    ))
    moved: list[tuple[str, str]] = []
    for domain in rows:
        label = domain.hostname.split(".")[0]
        try:
            normalized = normalize_hostname(f"{label}{suffix}", DomainType.PLATFORM_SUBDOMAIN)
        except AppError:
            continue
        if _taken(db, normalized.hostname):
            continue
        old = domain.hostname
        domain.hostname = normalized.hostname
        db.flush()
        moved.append((old, normalized.hostname))
    return moved


def hosts_lines(db: Session) -> list[str]:
    """Windows hosts lines for local .test names: the zone apex and every institute subdomain."""
    names = {PLATFORM_ZONE}
    names.update(db.scalars(
        select(InstituteDomain.hostname).where(
            InstituteDomain.domain_type == DomainType.PLATFORM_SUBDOMAIN,
            InstituteDomain.removed_at.is_(None),
            InstituteDomain.released_at.is_(None),
            InstituteDomain.hostname.like(f"%.{PLATFORM_ZONE}"),
        )
    ))
    return [f"127.0.0.1 {name}" for name in sorted(names)]


def _edge_ready() -> bool:
    return bool(getattr(settings, "WILDCARD_EDGE_READY", False))


def _insert(db: Session, institute: Institute, hostname: str, actor_id: uuid.UUID | None) -> InstituteDomain | None:
    # Non-production always serves immediately. Production serves when wildcard edge is ready.
    serve_now = settings.APP_ENV != "production" or _edge_ready()
    ssl_status = (
        DomainSslStatus.ACTIVE if (serve_now and _edge_ready())
        else (DomainSslStatus.NOT_REQUIRED if serve_now else DomainSslStatus.PENDING)
    )
    domain = InstituteDomain(
        institute_id=institute.id,
        hostname=hostname,
        domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED,
        routing_status=DomainRoutingStatus.READY if serve_now else DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=ssl_status,
        is_active=serve_now,
        activated_at=datetime.now(timezone.utc) if serve_now else None,
        is_primary=serve_now and not _has_primary(db, institute.id),
        created_by=actor_id,
        updated_by=actor_id,
    )
    try:
        with db.begin_nested():
            db.add(domain)
            db.flush()
    except IntegrityError:
        # Another registration took this name between the check and the insert. Try the next one.
        return None
    state = "active" if domain.is_active else "pending"
    _event(db, domain, DomainEventType.CREATED, "", state, actor_id)
    if domain.is_active:
        _event(db, domain, DomainEventType.ACTIVATED, "pending", "active", actor_id)
    if domain.is_primary:
        _event(db, domain, DomainEventType.PRIMARY_SET, "", "primary", actor_id)
    db.flush()
    return domain


def _event(
    db: Session, domain: InstituteDomain, event_type: DomainEventType, previous: str, new: str,
    actor_id: uuid.UUID | None,
) -> None:
    db.add(InstituteDomainEvent(
        domain_id=domain.id,
        institute_id=domain.institute_id,
        event_type=event_type,
        previous_status=previous[:64],
        new_status=new[:64],
        actor_id=actor_id,
        reason="auto-provisioned on institute registration",
        metadata_json={"hostname": domain.hostname},
    ))


def _taken(db: Session, hostname: str) -> bool:
    return db.scalar(
        select(InstituteDomain.id).where(
            InstituteDomain.hostname == hostname,
            InstituteDomain.released_at.is_(None),
        )
    ) is not None


def _current_platform_domain(db: Session, institute_id: uuid.UUID) -> InstituteDomain | None:
    """The institute's platform subdomain in the *current* zone. An old-zone row is not current;
    migrate_to_current_zone() renames it instead of leaving two platform subdomains."""
    return db.scalar(
        select(InstituteDomain).where(
            InstituteDomain.institute_id == institute_id,
            InstituteDomain.domain_type == DomainType.PLATFORM_SUBDOMAIN,
            InstituteDomain.removed_at.is_(None),
            InstituteDomain.released_at.is_(None),
            InstituteDomain.hostname.like(f"%.{PLATFORM_ZONE}"),
        )
    )


def _has_primary(db: Session, institute_id: uuid.UUID) -> bool:
    return db.scalar(
        select(InstituteDomain.id).where(
            InstituteDomain.institute_id == institute_id,
            InstituteDomain.is_primary.is_(True),
            InstituteDomain.removed_at.is_(None),
        )
    ) is not None
