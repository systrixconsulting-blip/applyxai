"""Institute hostnames. A domain is an alias of institutes.id, not a tenant.

Phase 2 stores registry, TXT-challenge hashes, lifecycle history, and certificate
metadata. It does not resolve hostnames, call DNS, or talk to an ACME client.

Lifecycle from the accepted architecture is three axes plus timestamps, not one
status column:

- pending verification: verification_status pending or verification_pending, is_active false
- verified: verification_status verified, still not serving until routing and SSL allow it
- serving: is_active true (database check requires verified or not_required, routing ready,
  SSL active or not_required, and no removal or suspension)
- suspended: routing_status suspended and suspended_at set; is_active must be false
- removed / cooldown: removed_at set, released_at still null, so the hostname stays unique
- released: released_at set; a later registration is a new row and starts unverified

The 30-day cooldown is reuse_after = removed_at + 30 days. The database stores that
instant. It does not compute it and it does not create a replacement row.

Rules left to a later application service, because a table constraint cannot see
them safely:

- choosing reuse_after (30 days) and writing the waiver audit reason
- revoking older pending challenges when a new one is issued
- rejecting ssl_status not_required when APP_ENV is production
- requiring a primary domain whenever the institute has a serving name
  (the database allows zero primaries and at most one non-removed primary)
- performing the trusted-resolver TXT comparison

The CHECK constraints and partial unique indexes below are valid SQL on
PostgreSQL and on SQLite with foreign keys enabled. They have been executed on
SQLite in this workspace. PostgreSQL execution is still required before that
engine is called proven. PostgreSQL stores booleans natively. SQLite stores
them as 0/1. The checks use NOT / OR so both dialects can accept them. Hostname
reservation uses a partial unique index because SQLite has no exclusion
constraints.
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, false, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, JSONType, TimestampMixin, UTCDateTime, UUIDPrimaryKeyMixin, str_enum
from backend.app.models.enums import (
    DomainChallengeStatus,
    DomainChallengeType,
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
)

# Application services set reuse_after to removed_at plus this many days.
DOMAIN_COOLDOWN_DAYS = 30

_SERVING = (
    "(NOT is_active) OR ("
    "removed_at IS NULL AND suspended_at IS NULL "
    "AND verification_status IN ('verified', 'not_required') "
    "AND routing_status = 'ready' "
    "AND ssl_status IN ('active', 'not_required')"
    ")"
)


class InstituteDomain(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "institute_domains"
    __table_args__ = (
        CheckConstraint(_SERVING, name="serving_requires_ready"),
        CheckConstraint("(NOT is_primary) OR is_active", name="primary_must_be_serving"),
        CheckConstraint(
            "(domain_type <> 'platform_subdomain') OR (verification_status = 'not_required')",
            name="platform_skips_txt",
        ),
        CheckConstraint(
            "(domain_type = 'platform_subdomain') OR (verification_status <> 'not_required')",
            name="custom_requires_txt",
        ),
        CheckConstraint(
            "hostname = lower(hostname) AND length(hostname) BETWEEN 1 AND 253 "
            "AND hostname NOT LIKE '%/%' AND hostname NOT LIKE '%:%' AND hostname NOT LIKE '% %'",
            name="hostname_normalized",
        ),
        Index(
            "uq_institute_domains_hostname_unreleased",
            "hostname",
            unique=True,
            postgresql_where=text("released_at IS NULL"),
            sqlite_where=text("released_at IS NULL"),
        ),
        Index(
            "uq_institute_domains_one_primary",
            "institute_id",
            unique=True,
            postgresql_where=text("is_primary AND removed_at IS NULL"),
            sqlite_where=text("is_primary AND removed_at IS NULL"),
        ),
    )

    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="RESTRICT"), index=True)
    hostname: Mapped[str] = mapped_column(String(253))
    domain_type: Mapped[DomainType] = mapped_column(str_enum(DomainType, "institute_domain_type"))
    verification_status: Mapped[DomainVerificationStatus] = mapped_column(
        str_enum(DomainVerificationStatus, "institute_domain_verification_status"),
        default=DomainVerificationStatus.PENDING,
    )
    routing_status: Mapped[DomainRoutingStatus] = mapped_column(
        str_enum(DomainRoutingStatus, "institute_domain_routing_status"),
        default=DomainRoutingStatus.NOT_CONFIGURED,
    )
    ssl_status: Mapped[DomainSslStatus] = mapped_column(
        str_enum(DomainSslStatus, "institute_domain_ssl_status"),
        default=DomainSslStatus.PENDING,
    )
    is_primary: Mapped[bool] = mapped_column(default=False, server_default=false())
    is_active: Mapped[bool] = mapped_column(default=False, server_default=false())
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    activated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    suspended_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    reuse_after: Mapped[datetime | None] = mapped_column(UTCDateTime())
    released_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class InstituteDomainChallenge(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """TXT challenge bound to one domain. Only token_hash is stored."""

    __tablename__ = "institute_domain_challenges"

    domain_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institute_domains.id", ondelete="CASCADE"), index=True
    )
    challenge_type: Mapped[DomainChallengeType] = mapped_column(
        str_enum(DomainChallengeType, "institute_domain_challenge_type"),
        default=DomainChallengeType.DNS_TXT,
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[DomainChallengeStatus] = mapped_column(
        str_enum(DomainChallengeStatus, "institute_domain_challenge_status"),
        default=DomainChallengeStatus.PENDING,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # succeeded or failed. Empty while pending. Never the token.
    result: Mapped[str] = mapped_column(String(32), default="")
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class InstituteDomainEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Append-only domain history. Callers must not put tokens or private keys in metadata."""

    __tablename__ = "institute_domain_events"

    domain_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institute_domains.id", ondelete="RESTRICT"), index=True
    )
    institute_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutes.id", ondelete="RESTRICT"), index=True)
    event_type: Mapped[DomainEventType] = mapped_column(str_enum(DomainEventType, "institute_domain_event_type"))
    previous_status: Mapped[str] = mapped_column(String(64), default="")
    new_status: Mapped[str] = mapped_column(String(64), default="")
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(Text, default="")
    # Non-sensitive metadata only.
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONType, default=dict)


class InstituteDomainCertificate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Certificate lifecycle metadata. Private keys are not a column on this table."""

    __tablename__ = "institute_domain_certificates"

    domain_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("institute_domains.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[DomainSslStatus] = mapped_column(
        str_enum(DomainSslStatus, "institute_domain_certificate_status"),
        default=DomainSslStatus.PENDING,
    )
    issuer: Mapped[str] = mapped_column(String(64), default="")
    issued_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), index=True)
    last_renewal_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_renewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_error_code: Mapped[str] = mapped_column(String(64), default="")
    last_error: Mapped[str] = mapped_column(String(500), default="")
