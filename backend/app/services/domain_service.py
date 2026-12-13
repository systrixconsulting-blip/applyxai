"""Super Admin institute domain operations.

Routing and certificate status are checked here. This module does not provision
DNS, TLS, or nginx. A successful mock TXT match sets verification only.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response, paginate
from backend.app.core.security import hash_token
from backend.app.models import (
    DomainChallengeStatus,
    DomainChallengeType,
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteDomainChallenge,
    InstituteDomainEvent,
    InstituteStatus,
    User,
)
from backend.app.models.domain import DOMAIN_COOLDOWN_DAYS
from backend.app.services import admin_service
from backend.app.services.domain_dns import TxtResolver
from backend.app.services.domain_names import normalize_hostname
from backend.app.services.institute_service import get_institute

CHALLENGE_TTL = timedelta(days=7)
TXT_PREFIX = "applyxai-verification="
TXT_HOST_PREFIX = "_applyxai-verification."


def list_domains(db: Session, institute_id: uuid.UUID, params: PageParams) -> dict:
    get_institute(db, institute_id)
    stmt = (
        select(InstituteDomain)
        .where(InstituteDomain.institute_id == institute_id)
        .order_by(InstituteDomain.created_at.desc())
    )
    rows, total = paginate(db, stmt, params)
    return page_response([public_domain(row) for row in rows], total, params)


def register_domain(
    db: Session,
    admin: User,
    institute_id: uuid.UUID,
    hostname: str,
    domain_type: DomainType | None = None,
) -> dict:
    institute = _operable(db, institute_id)
    normalized = normalize_hostname(hostname, domain_type)
    _reject_unreleased(db, normalized.hostname)
    verification = (
        DomainVerificationStatus.NOT_REQUIRED
        if normalized.domain_type == DomainType.PLATFORM_SUBDOMAIN
        else DomainVerificationStatus.PENDING
    )
    domain = InstituteDomain(
        institute_id=institute.id,
        hostname=normalized.hostname,
        domain_type=normalized.domain_type,
        verification_status=verification,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
        created_by=admin.id,
        updated_by=admin.id,
    )
    db.add(domain)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError("HOSTNAME_RESERVED", "This hostname is already reserved.", 409) from None
    _event(db, domain, admin, DomainEventType.CREATED, "", _label(domain), "")
    _admin(db, admin, institute, domain, "domain.register")
    return public_domain(domain)


def create_challenge(db: Session, admin: User, institute_id: uuid.UUID, domain_id: uuid.UUID) -> dict:
    institute = _operable(db, institute_id)
    domain = _domain(db, institute.id, domain_id)
    _require_mutable(domain)
    if domain.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        raise AppError("VERIFICATION_NOT_REQUIRED", "Platform subdomains do not use TXT verification.", 409)
    previous = domain.verification_status.value
    now = _now()
    for old in _pending(db, domain.id):
        old.status = DomainChallengeStatus.REVOKED
    token = secrets.token_urlsafe(32)
    challenge = InstituteDomainChallenge(
        domain_id=domain.id,
        challenge_type=DomainChallengeType.DNS_TXT,
        token_hash=hash_token(token),
        status=DomainChallengeStatus.PENDING,
        expires_at=now + CHALLENGE_TTL,
        created_by=admin.id,
    )
    db.add(challenge)
    if domain.verification_status == DomainVerificationStatus.PENDING:
        domain.verification_status = DomainVerificationStatus.VERIFICATION_PENDING
    domain.updated_by = admin.id
    db.flush()
    _event(
        db, domain, admin, DomainEventType.VERIFICATION_REQUESTED,
        previous, domain.verification_status.value, "",
    )
    _admin(db, admin, institute, domain, "domain.challenge")
    return {
        "domain_id": str(domain.id),
        "challenge_id": str(challenge.id),
        "record_type": "TXT",
        "host": TXT_HOST_PREFIX + domain.hostname,
        "value": TXT_PREFIX + token,
        "expires_at": challenge.expires_at.isoformat(),
    }


def verify_domain(
    db: Session,
    admin: User,
    institute_id: uuid.UUID,
    domain_id: uuid.UUID,
    resolver: TxtResolver,
) -> dict:
    institute = _operable(db, institute_id)
    domain = _domain(db, institute.id, domain_id)
    _require_mutable(domain)
    if domain.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        raise AppError("VERIFICATION_NOT_REQUIRED", "Platform subdomains do not use TXT verification.", 409)
    challenge = _current_challenge(db, domain)
    now = _now()
    if challenge.status == DomainChallengeStatus.CONSUMED or challenge.consumed_at is not None:
        raise AppError("CHALLENGE_CONSUMED", "This verification challenge was already used.", 409)
    if challenge.status == DomainChallengeStatus.REVOKED:
        challenge.last_attempt_at = now
        challenge.attempt_count += 1
        db.flush()
        _event(db, domain, admin, DomainEventType.VERIFICATION_FAILED, _label(domain), "revoked", "")
        _admin(db, admin, institute, domain, "domain.verify", result="revoked")
        raise AppError("CHALLENGE_REVOKED", "This verification challenge was revoked.", 409)
    if challenge.status != DomainChallengeStatus.PENDING or challenge.expires_at <= now:
        challenge.status = DomainChallengeStatus.EXPIRED
        challenge.last_attempt_at = now
        challenge.attempt_count += 1
        db.flush()
        _event(db, domain, admin, DomainEventType.VERIFICATION_FAILED, _label(domain), "expired", "")
        _admin(db, admin, institute, domain, "domain.verify", result="expired")
        raise AppError("CHALLENGE_EXPIRED", "This verification challenge has expired.", 409)
    challenge.attempt_count += 1
    challenge.last_attempt_at = now
    matched = _txt_matches(resolver, domain.hostname, challenge.token_hash)
    if not matched:
        challenge.result = "failed"
        db.flush()
        _event(db, domain, admin, DomainEventType.VERIFICATION_FAILED, _label(domain), "mismatch", "")
        _admin(db, admin, institute, domain, "domain.verify", result="mismatch")
        raise AppError("VERIFICATION_FAILED", "The TXT record does not match this challenge.", 409)
    previous = domain.verification_status.value
    challenge.status = DomainChallengeStatus.CONSUMED
    challenge.consumed_at = now
    challenge.result = "succeeded"
    domain.verification_status = DomainVerificationStatus.VERIFIED
    domain.verified_at = now
    domain.updated_by = admin.id
    db.flush()
    _event(db, domain, admin, DomainEventType.VERIFICATION_SUCCEEDED, previous, _label(domain), "")
    _admin(db, admin, institute, domain, "domain.verify", result="succeeded")
    return public_domain(domain)


def activate_domain(db: Session, admin: User, institute_id: uuid.UUID, domain_id: uuid.UUID) -> dict:
    institute = _serving_institute(db, institute_id)
    domain = _locked(db, _domain(db, institute.id, domain_id))
    _require_mutable(domain)
    _require_serving_ready(domain)
    now = _now()
    previous = _label(domain)
    make_primary = _current_primary(db, institute.id) is None
    domain = _transition(
        db, domain,
        {
            "is_active": True,
            "activated_at": domain.activated_at or now,
            "suspended_at": None,
            "updated_by": admin.id,
            "is_primary": True if make_primary else domain.is_primary,
        },
        InstituteDomain.removed_at.is_(None),
        InstituteDomain.suspended_at.is_(None),
        InstituteDomain.verification_status == domain.verification_status,
        InstituteDomain.routing_status == domain.routing_status,
        InstituteDomain.ssl_status == domain.ssl_status,
    )
    if domain is None:
        raise AppError("DOMAIN_CHANGED", "This domain changed before it could be activated.", 409)
    _event(db, domain, admin, DomainEventType.ACTIVATED, previous, _label(domain), "")
    if domain.is_primary:
        _event(db, domain, admin, DomainEventType.PRIMARY_SET, "", "primary", "")
    _admin(db, admin, institute, domain, "domain.activate")
    from backend.app.services import edge_allowlist_service
    edge_allowlist_service.sync_edge_best_effort(db, reason=f"activate:{domain.hostname}")
    return public_domain(domain)


def set_primary(db: Session, admin: User, institute_id: uuid.UUID, domain_id: uuid.UUID) -> dict:
    institute = _serving_institute(db, institute_id)
    domain = _locked(db, _domain(db, institute.id, domain_id))
    if not domain.is_active or domain.removed_at is not None or domain.suspended_at is not None:
        raise AppError("NOT_SERVING", "Only a serving domain can be primary.", 409)
    previous = _current_primary(db, institute.id)
    previous_id = previous.id if previous is not None else None
    target_id = domain.id
    # One UPDATE keeps a single primary on SQLite, which ignores SELECT FOR UPDATE.
    db.execute(
        update(InstituteDomain)
        .where(InstituteDomain.institute_id == institute.id, InstituteDomain.removed_at.is_(None))
        .values(is_primary=case((InstituteDomain.id == target_id, True), else_=False))
    )
    db.expire_all()
    if previous_id is not None and previous_id != target_id:
        cleared = db.get(InstituteDomain, previous_id)
        if cleared is not None:
            cleared.updated_by = admin.id
            _event(db, cleared, admin, DomainEventType.PRIMARY_CLEARED, "primary", "alias", "")
            _admin(db, admin, institute, cleared, "domain.primary", change="cleared")
    domain = db.get(InstituteDomain, target_id)
    domain.updated_by = admin.id
    _event(db, domain, admin, DomainEventType.PRIMARY_SET, "alias", "primary", "")
    _admin(db, admin, institute, domain, "domain.primary", change="set")
    return public_domain(domain)


def suspend_domain(
    db: Session, admin: User, institute_id: uuid.UUID, domain_id: uuid.UUID, reason: str = "",
) -> dict:
    institute = get_institute(db, institute_id)
    domain = _locked(db, _domain(db, institute.id, domain_id))
    _require_mutable(domain)
    was_primary = domain.is_primary
    previous = _label(domain)
    domain.is_active = False
    domain.is_primary = False
    domain.suspended_at = _now()
    domain.routing_status = DomainRoutingStatus.SUSPENDED
    domain.updated_by = admin.id
    db.flush()
    _event(db, domain, admin, DomainEventType.SUSPENDED, previous, "suspended", reason)
    _admin(db, admin, institute, domain, "domain.suspend", reason=reason)
    if was_primary:
        _promote_primary(db, admin, institute, except_id=domain.id)
    from backend.app.services import edge_allowlist_service
    edge_allowlist_service.sync_edge_best_effort(db, reason=f"suspend:{domain.hostname}")
    return public_domain(domain)


def reinstate_domain(db: Session, admin: User, institute_id: uuid.UUID, domain_id: uuid.UUID) -> dict:
    institute = _serving_institute(db, institute_id)
    domain = _locked(db, _domain(db, institute.id, domain_id))
    if domain.removed_at is not None or domain.released_at is not None:
        raise AppError("DOMAIN_REMOVED", "A removed domain cannot be reinstated.", 409)
    if domain.suspended_at is None and domain.routing_status != DomainRoutingStatus.SUSPENDED:
        raise AppError("NOT_SUSPENDED", "This domain is not suspended.", 409)
    domain.routing_status = DomainRoutingStatus.READY
    domain.suspended_at = None
    _require_serving_ready(domain)
    previous = "suspended"
    domain.is_active = True
    domain.updated_by = admin.id
    if _current_primary(db, institute.id) is None:
        domain.is_primary = True
    db.flush()
    _event(db, domain, admin, DomainEventType.REINSTATED, previous, _label(domain), "")
    _admin(db, admin, institute, domain, "domain.reinstate")
    from backend.app.services import edge_allowlist_service
    edge_allowlist_service.sync_edge_best_effort(db, reason=f"reinstate:{domain.hostname}")
    return public_domain(domain)


def remove_domain(
    db: Session, admin: User, institute_id: uuid.UUID, domain_id: uuid.UUID, reason: str = "",
) -> dict:
    institute = get_institute(db, institute_id)
    domain = _locked(db, _domain(db, institute.id, domain_id))
    if domain.removed_at is not None:
        raise AppError("DOMAIN_REMOVED", "This domain is already removed.", 409)
    was_primary = domain.is_primary
    now = _now()
    previous = _label(domain)
    domain = _transition(
        db, domain,
        {
            "is_active": False,
            "is_primary": False,
            "removed_at": now,
            "reuse_after": now + timedelta(days=DOMAIN_COOLDOWN_DAYS),
            "released_at": None,
            "updated_by": admin.id,
        },
        InstituteDomain.removed_at.is_(None),
    )
    if domain is None:
        raise AppError("DOMAIN_REMOVED", "This domain is already removed.", 409)
    _event(db, domain, admin, DomainEventType.REMOVED, previous, "removed", reason)
    _event(db, domain, admin, DomainEventType.COOLDOWN_STARTED, "", "cooldown", reason)
    _admin(db, admin, institute, domain, "domain.remove", reason=reason)
    if was_primary:
        _promote_primary(db, admin, institute, except_id=domain.id)
    from backend.app.services import edge_allowlist_service
    edge_allowlist_service.sync_edge_best_effort(db, reason=f"remove:{domain.hostname}")
    return public_domain(domain)


def release_domain(
    db: Session,
    admin: User,
    institute_id: uuid.UUID,
    domain_id: uuid.UUID,
    *,
    waive: bool = False,
    reason: str = "",
    now: datetime | None = None,
) -> dict:
    institute = get_institute(db, institute_id)
    domain = _locked(db, _domain(db, institute.id, domain_id))
    if domain.removed_at is None or domain.reuse_after is None:
        raise AppError("NOT_IN_COOLDOWN", "Only a removed domain can be released.", 409)
    if domain.released_at is not None:
        raise AppError("ALREADY_RELEASED", "This hostname is already released.", 409)
    now = now or _now()
    if waive:
        if not reason.strip():
            raise AppError("REASON_REQUIRED", "A cooldown waiver needs a reason.", 422)
        domain.released_at = now
        domain.updated_by = admin.id
        db.flush()
        _event(db, domain, admin, DomainEventType.WAIVER, "cooldown", "released", reason.strip())
        _admin(db, admin, institute, domain, "domain.waiver", reason=reason.strip())
        return public_domain(domain)
    if domain.reuse_after > now:
        raise AppError("COOLDOWN_ACTIVE", "This hostname is still in its reservation period.", 409)
    domain.released_at = now
    domain.updated_by = admin.id
    db.flush()
    _event(db, domain, admin, DomainEventType.COOLDOWN_RELEASED, "cooldown", "released", reason.strip())
    _admin(db, admin, institute, domain, "domain.release", reason=reason.strip())
    return public_domain(domain)


def public_domain(domain: InstituteDomain) -> dict:
    return {
        "id": str(domain.id),
        "institute_id": str(domain.institute_id),
        "hostname": domain.hostname,
        "domain_type": domain.domain_type.value,
        "verification_status": domain.verification_status.value,
        "routing_status": domain.routing_status.value,
        "ssl_status": domain.ssl_status.value,
        "is_primary": domain.is_primary,
        "is_active": domain.is_active,
        "verified_at": _iso(domain.verified_at),
        "activated_at": _iso(domain.activated_at),
        "suspended_at": _iso(domain.suspended_at),
        "removed_at": _iso(domain.removed_at),
        "reuse_after": _iso(domain.reuse_after),
        "released_at": _iso(domain.released_at),
        "created_at": _iso(domain.created_at),
        "updated_at": _iso(domain.updated_at),
    }


def _operable(db: Session, institute_id: uuid.UUID) -> Institute:
    institute = get_institute(db, institute_id)
    if institute.status in (InstituteStatus.SUSPENDED, InstituteStatus.CLOSED):
        raise AppError("INSTITUTE_NOT_ELIGIBLE", "This institute cannot serve domains.", 409)
    return institute


def _serving_institute(db: Session, institute_id: uuid.UUID) -> Institute:
    institute = _operable(db, institute_id)
    if institute.status != InstituteStatus.ACTIVE:
        raise AppError("INSTITUTE_NOT_ELIGIBLE", "Only an active institute can serve domains.", 409)
    return institute


def _domain(db: Session, institute_id: uuid.UUID, domain_id: uuid.UUID) -> InstituteDomain:
    domain = db.get(InstituteDomain, domain_id)
    if domain is None or domain.institute_id != institute_id:
        raise AppError("NOT_FOUND", "Domain not found.", 404)
    return domain


def _transition(db: Session, domain: InstituteDomain, values: dict, *predicates) -> InstituteDomain | None:
    """Update one row only while the predicates still hold, then drop the stale object.

    A later flush of the same instance cannot write an older removed_at back over this change.
    """
    domain_id = domain.id
    result = db.execute(
        update(InstituteDomain)
        .where(InstituteDomain.id == domain_id, *predicates)
        .values(updated_at=_now(), **values)
    )
    db.expire(domain)
    if result.rowcount != 1:
        return None
    return db.get(InstituteDomain, domain_id)


def _locked(db: Session, domain: InstituteDomain) -> InstituteDomain:
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        locked = db.scalar(
            select(InstituteDomain).where(InstituteDomain.id == domain.id).with_for_update()
        )
        return locked or domain
    return domain


def _require_mutable(domain: InstituteDomain) -> None:
    if domain.removed_at is not None or domain.released_at is not None:
        raise AppError("DOMAIN_REMOVED", "This domain has been removed.", 409)
    if domain.suspended_at is not None or domain.routing_status == DomainRoutingStatus.SUSPENDED:
        raise AppError("DOMAIN_SUSPENDED", "This domain is suspended.", 409)


def _require_serving_ready(domain: InstituteDomain) -> None:
    if domain.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        if domain.verification_status != DomainVerificationStatus.NOT_REQUIRED:
            raise AppError("NOT_READY", "A platform subdomain is not ready to serve.", 409)
    elif domain.verification_status != DomainVerificationStatus.VERIFIED:
        raise AppError("NOT_VERIFIED", "A custom domain must pass TXT verification before it can serve.", 409)
    if domain.routing_status != DomainRoutingStatus.READY:
        raise AppError("ROUTING_NOT_READY", "Routing is not ready for this domain.", 409)
    if not _ssl_ready(domain):
        raise AppError("SSL_NOT_READY", "TLS is not ready for this domain.", 409)


def _ssl_ready(domain: InstituteDomain) -> bool:
    if domain.ssl_status == DomainSslStatus.ACTIVE:
        return True
    if domain.ssl_status != DomainSslStatus.NOT_REQUIRED:
        return False
    return settings.APP_ENV != "production"


def _reject_unreleased(db: Session, hostname: str) -> None:
    taken = db.scalar(
        select(InstituteDomain.id).where(
            InstituteDomain.hostname == hostname,
            InstituteDomain.released_at.is_(None),
        )
    )
    if taken is not None:
        raise AppError("HOSTNAME_RESERVED", "This hostname is already reserved.", 409)


def _pending(db: Session, domain_id: uuid.UUID) -> list[InstituteDomainChallenge]:
    return list(db.scalars(
        select(InstituteDomainChallenge).where(
            InstituteDomainChallenge.domain_id == domain_id,
            InstituteDomainChallenge.status == DomainChallengeStatus.PENDING,
        )
    ))


def _current_challenge(db: Session, domain: InstituteDomain) -> InstituteDomainChallenge:
    is_pending = case(
        (InstituteDomainChallenge.status == DomainChallengeStatus.PENDING, 0),
        else_=1,
    )
    non_revoked_tiebreak = case(
        (InstituteDomainChallenge.status == DomainChallengeStatus.CONSUMED, 0),
        (InstituteDomainChallenge.status == DomainChallengeStatus.EXPIRED, 1),
        else_=2,
    )
    challenge = db.scalar(
        select(InstituteDomainChallenge)
        .where(InstituteDomainChallenge.domain_id == domain.id)
        .order_by(
            is_pending.asc(),
            InstituteDomainChallenge.created_at.desc(),
            InstituteDomainChallenge.expires_at.desc(),
            non_revoked_tiebreak.asc(),
        )
    )
    if challenge is None:
        raise AppError("NO_CHALLENGE", "Create a verification challenge first.", 409)
    return challenge


def _txt_matches(resolver: TxtResolver, hostname: str, token_hash: str) -> bool:
    import hmac
    name = TXT_HOST_PREFIX + hostname
    for value in resolver.lookup_txt(name):
        text = value.strip().strip('"')
        if not text.startswith(TXT_PREFIX):
            continue
        if hmac.compare_digest(hash_token(text[len(TXT_PREFIX):]), token_hash):
            return True
    return False


def _current_primary(db: Session, institute_id: uuid.UUID) -> InstituteDomain | None:
    return db.scalar(
        select(InstituteDomain).where(
            InstituteDomain.institute_id == institute_id,
            InstituteDomain.is_primary.is_(True),
            InstituteDomain.removed_at.is_(None),
        )
    )


def _promote_primary(db: Session, admin: User, institute: Institute, except_id: uuid.UUID) -> None:
    if _current_primary(db, institute.id) is not None:
        return
    candidates = list(db.scalars(
        select(InstituteDomain).where(
            InstituteDomain.institute_id == institute.id,
            InstituteDomain.id != except_id,
            InstituteDomain.is_active.is_(True),
            InstituteDomain.removed_at.is_(None),
        )
    ))
    platform = [row for row in candidates if row.domain_type == DomainType.PLATFORM_SUBDOMAIN]
    chosen = (platform or candidates)
    if not chosen:
        return
    chosen[0].is_primary = True
    chosen[0].updated_by = admin.id
    db.flush()
    _event(db, chosen[0], admin, DomainEventType.PRIMARY_SET, "alias", "primary", "")
    _admin(db, admin, institute, chosen[0], "domain.primary", change="promoted")


def _event(
    db: Session,
    domain: InstituteDomain,
    admin: User,
    event_type: DomainEventType,
    previous: str,
    new: str,
    reason: str,
) -> None:
    db.add(InstituteDomainEvent(
        domain_id=domain.id,
        institute_id=domain.institute_id,
        event_type=event_type,
        previous_status=previous[:64],
        new_status=new[:64],
        actor_id=admin.id,
        reason=reason,
        metadata_json={"hostname": domain.hostname},
    ))
    db.flush()


def _admin(db: Session, admin: User, institute: Institute, domain: InstituteDomain, action: str, **details) -> None:
    safe = {key: value for key, value in details.items() if value not in (None, "")}
    safe["hostname"] = domain.hostname
    safe["domain_id"] = str(domain.id)
    admin_service._audit(
        db, admin, action, target_label=domain.hostname, institute_id=institute.id, **safe,
    )


def _label(domain: InstituteDomain) -> str:
    if domain.released_at is not None:
        return "released"
    if domain.removed_at is not None:
        return "cooldown"
    if domain.suspended_at is not None:
        return "suspended"
    if domain.is_active:
        return "active"
    return domain.verification_status.value


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None

