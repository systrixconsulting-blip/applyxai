"""Phase 2 domain registry constraints. No DNS, ACME, or HTTP routes."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.models import (
    AdminAction,
    DomainChallengeStatus,
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteDomainCertificate,
    InstituteDomainChallenge,
    InstituteDomainEvent,
    User,
)

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)


def _user(email: str) -> User:
    return User(email=email, password_hash="hash")


def _institute(name: str) -> Institute:
    return Institute(name=name, email=f"{name}@example.com")


def _serving(institute: Institute, hostname: str, *, primary: bool = False, kind: DomainType = DomainType.PLATFORM_SUBDOMAIN) -> InstituteDomain:
    verification = (
        DomainVerificationStatus.NOT_REQUIRED
        if kind == DomainType.PLATFORM_SUBDOMAIN
        else DomainVerificationStatus.VERIFIED
    )
    return InstituteDomain(
        institute_id=institute.id,
        hostname=hostname,
        domain_type=kind,
        verification_status=verification,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_primary=primary,
        is_active=True,
        verified_at=NOW,
        activated_at=NOW,
    )


def test_one_institute_holds_several_domains(db):
    institute = _institute("Harbor")
    db.add(institute)
    db.flush()
    db.add_all([
        _serving(institute, "harbor.applyxai.com", primary=True),
        _serving(institute, "harbor.edu", kind=DomainType.CUSTOM_APEX),
        _serving(institute, "careers.harbor.edu", kind=DomainType.CUSTOM_SUBDOMAIN),
    ])
    db.commit()
    rows = db.query(InstituteDomain).filter_by(institute_id=institute.id).all()
    assert len(rows) == 3
    assert sum(row.is_primary for row in rows) == 1
    assert all(row.is_active for row in rows)


def test_duplicate_unreleased_hostname_is_rejected(db):
    first, second = _institute("One"), _institute("Two")
    db.add_all([first, second])
    db.flush()
    db.add(_serving(first, "shared.applyxai.com", primary=True))
    db.commit()
    db.add(_serving(second, "shared.applyxai.com", primary=True))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_only_one_primary_among_unreleased_domains(db):
    institute = _institute("Primary")
    db.add(institute)
    db.flush()
    db.add(_serving(institute, "a.applyxai.com", primary=True))
    db.commit()
    db.add(_serving(institute, "b.applyxai.com", primary=True))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_primary_switch_keeps_the_alias_serving(db):
    institute = _institute("Switch")
    db.add(institute)
    db.flush()
    platform = _serving(institute, "switch.applyxai.com", primary=True)
    custom = _serving(institute, "switch.edu", kind=DomainType.CUSTOM_APEX)
    db.add_all([platform, custom])
    db.commit()
    platform.is_primary = False
    db.flush()
    custom.is_primary = True
    db.commit()
    db.refresh(platform)
    db.refresh(custom)
    assert custom.is_primary is True
    assert platform.is_primary is False
    assert platform.is_active is True
    assert custom.is_active is True


def test_domain_requires_a_real_institute(db):
    db.add(InstituteDomain(
        institute_id=uuid.uuid4(),
        hostname="missing.applyxai.com",
        domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_unverified_custom_domain_cannot_be_active(db):
    institute = _institute("Pending")
    db.add(institute)
    db.flush()
    db.add(InstituteDomain(
        institute_id=institute.id,
        hostname="pending.edu",
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.PENDING,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_removing_a_domain_does_not_delete_the_institute_or_user(db):
    user = _user("student@example.com")
    institute = _institute("Keep")
    db.add_all([user, institute])
    db.flush()
    domain = _serving(institute, "keep.applyxai.com", primary=True)
    db.add(domain)
    db.commit()
    domain.is_active = False
    domain.is_primary = False
    domain.removed_at = NOW
    domain.reuse_after = NOW + timedelta(days=30)
    db.commit()
    assert db.get(Institute, institute.id) is not None
    assert db.get(User, user.id) is not None
    assert db.get(InstituteDomain, domain.id).released_at is None


def test_removed_hostname_stays_reserved_until_released(db):
    first, second = _institute("Old"), _institute("New")
    db.add_all([first, second])
    db.flush()
    domain = _serving(first, "held.applyxai.com", primary=True)
    db.add(domain)
    db.commit()
    domain.is_active = False
    domain.is_primary = False
    domain.removed_at = NOW
    domain.reuse_after = NOW + timedelta(days=30)
    db.commit()
    db.add(_serving(second, "held.applyxai.com", primary=True))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_release_allows_a_new_unverified_row(db):
    first, second = _institute("Released"), _institute("Claim")
    db.add_all([first, second])
    db.flush()
    old = _serving(first, "free.applyxai.com", primary=True)
    db.add(old)
    db.commit()
    old.is_active = False
    old.is_primary = False
    old.removed_at = NOW
    old.reuse_after = NOW
    old.released_at = NOW
    db.commit()
    fresh = InstituteDomain(
        institute_id=second.id,
        hostname="free.applyxai.com",
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.PENDING,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
        is_active=False,
    )
    db.add(fresh)
    db.commit()
    assert fresh.verification_status == DomainVerificationStatus.PENDING
    assert fresh.is_active is False


def test_early_release_still_cannot_activate_without_verification(db):
    first, second = _institute("Waiver"), _institute("Next")
    db.add_all([first, second])
    db.flush()
    old = _serving(first, "waiver.applyxai.com", primary=True)
    db.add(old)
    db.commit()
    old.is_active = False
    old.is_primary = False
    old.removed_at = NOW
    old.reuse_after = NOW + timedelta(days=30)
    old.released_at = NOW
    waiver = InstituteDomainEvent(
        domain_id=old.id,
        institute_id=first.id,
        event_type=DomainEventType.WAIVER,
        previous_status="cooldown",
        new_status="released",
        reason="Operator confirmed the edge map no longer serves this name.",
        metadata_json={"edge": "removed"},
    )
    db.add(waiver)
    db.commit()
    assert "token" not in waiver.metadata_json
    assert "token_hash" not in waiver.__table__.columns.keys()
    db.add(InstituteDomain(
        institute_id=second.id,
        hostname="waiver.applyxai.com",
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.PENDING,
        routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE,
        is_active=True,
    ))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_challenge_is_bound_to_its_domain_and_is_single_use(db):
    institute = _institute("Txt")
    db.add(institute)
    db.flush()
    domain = InstituteDomain(
        institute_id=institute.id,
        hostname="txt.edu",
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFICATION_PENDING,
        routing_status=DomainRoutingStatus.NOT_CONFIGURED,
        ssl_status=DomainSslStatus.PENDING,
    )
    db.add(domain)
    db.flush()
    challenge = InstituteDomainChallenge(
        domain_id=domain.id,
        token_hash="a" * 64,
        expires_at=NOW + timedelta(days=7),
    )
    db.add(challenge)
    db.commit()
    assert challenge.domain_id == domain.id
    challenge.status = DomainChallengeStatus.CONSUMED
    challenge.consumed_at = NOW
    challenge.result = "succeeded"
    db.commit()
    assert challenge.status == DomainChallengeStatus.CONSUMED
    assert "token" not in challenge.__table__.columns.keys()


def test_expired_or_revoked_challenge_is_not_pending(db):
    institute = _institute("Expire")
    db.add(institute)
    db.flush()
    domain = InstituteDomain(
        institute_id=institute.id,
        hostname="expire.edu",
        domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFICATION_PENDING,
    )
    db.add(domain)
    db.flush()
    old = InstituteDomainChallenge(domain_id=domain.id, token_hash="b" * 64, expires_at=NOW - timedelta(minutes=1), status=DomainChallengeStatus.EXPIRED)
    replacement = InstituteDomainChallenge(domain_id=domain.id, token_hash="c" * 64, expires_at=NOW + timedelta(days=1))
    db.add_all([old, replacement])
    db.commit()
    old.status = DomainChallengeStatus.REVOKED
    db.commit()
    pending = db.query(InstituteDomainChallenge).filter_by(domain_id=domain.id, status=DomainChallengeStatus.PENDING).all()
    assert [row.id for row in pending] == [replacement.id]
    assert old.expires_at < NOW


def test_history_is_kept_when_the_domain_changes(db):
    institute = _institute("Hist")
    db.add(institute)
    db.flush()
    domain = _serving(institute, "hist.applyxai.com", primary=True)
    db.add(domain)
    db.flush()
    event = InstituteDomainEvent(
        domain_id=domain.id,
        institute_id=institute.id,
        event_type=DomainEventType.CREATED,
        previous_status="",
        new_status="verification:not_required",
        metadata_json={"hostname": domain.hostname},
    )
    db.add(event)
    db.commit()
    event_id = event.id
    domain.routing_status = DomainRoutingStatus.READY
    db.commit()
    stored = db.get(InstituteDomainEvent, event_id)
    assert stored.new_status == "verification:not_required"
    assert stored.metadata_json == {"hostname": "hist.applyxai.com"}
    assert stored.institute_id == institute.id
    secret_columns = {"token_hash", "private_key", "pem"}
    assert secret_columns.isdisjoint(stored.__table__.columns.keys())


def test_certificate_tracks_expiry_and_renewal_without_a_private_key(db):
    institute = _institute("Cert")
    db.add(institute)
    db.flush()
    domain = _serving(institute, "cert.applyxai.com", primary=True)
    db.add(domain)
    db.flush()
    cert = InstituteDomainCertificate(
        domain_id=domain.id,
        status=DomainSslStatus.ACTIVE,
        issuer="adapter",
        issued_at=NOW,
        expires_at=NOW + timedelta(days=10),
        last_renewal_attempt_at=NOW,
        last_renewed_at=NOW,
        last_error_code="",
        last_error="",
    )
    db.add(cert)
    db.commit()
    assert cert.expires_at - NOW == timedelta(days=10)
    names = set(InstituteDomainCertificate.__table__.columns.keys())
    assert "private_key" not in names
    assert "pem" not in names
    assert "certificate_pem" not in names


def test_admin_audit_institute_reference_is_optional_and_clears_on_delete(db):
    institute = _institute("Audit")
    db.add(institute)
    db.flush()
    platform = AdminAction(admin_email="root@example.com", action="settings.smtp", target="smtp")
    scoped = AdminAction(
        admin_email="root@example.com",
        action="domain.create",
        target="audit.applyxai.com",
        institute_id=institute.id,
    )
    db.add_all([platform, scoped])
    db.commit()
    assert platform.institute_id is None
    assert scoped.institute_id == institute.id
    db.delete(institute)
    db.commit()
    db.refresh(scoped)
    assert scoped.institute_id is None
    assert db.get(AdminAction, scoped.id) is not None
    assert db.get(AdminAction, platform.id).action == "settings.smtp"


def test_phase2_revision_downgrades_and_upgrades_without_dropping_institutes(tmp_path):
    """Exercise revision 0042 only.

    Replaying 0001→0041 on SQLite fails inside the existing 0040 migration
    (`owner_institute_id` adds a foreign key, which SQLite cannot ALTER).
    The schema is created from the models and stamped at 0042. Stamping
    later revisions would run their downgrades, and those index names are
    not the names create_all uses.
    """
    from alembic import command
    from sqlalchemy import inspect, text
    from sqlalchemy.orm import sessionmaker

    from backend.app.core.database import build_engine
    from backend.app.models import Base
    from backend.tests.test_migrations import _alembic_config

    url = f"sqlite:///{(tmp_path / 'phase2.db').as_posix()}"
    engine = build_engine(url)
    cfg = _alembic_config(url)
    try:
        Base.metadata.create_all(engine)
        command.stamp(cfg, "0042")
        Session = sessionmaker(bind=engine)
        db = Session()
        institute = Institute(name="Kept", email="kept@example.com")
        db.add(institute)
        db.flush()
        db.add_all([
            AdminAction(admin_email="root@example.com", action="settings.smtp", target="smtp", institute_id=institute.id),
            AdminAction(admin_email="root@example.com", action="settings.cms", target="cms"),
        ])
        db.commit()
        db.close()

        command.downgrade(cfg, "0041")
        with engine.connect() as conn:
            tables = set(inspect(conn).get_table_names())
            assert "institute_domains" not in tables
            assert "institute_domain_challenges" not in tables
            assert "institute_domain_events" not in tables
            assert "institute_domain_certificates" not in tables
            cols = {col["name"] for col in inspect(conn).get_columns("admin_actions")}
            assert "institute_id" not in cols
            assert conn.execute(text("SELECT count(*) FROM institutes")).scalar_one() == 1
            actions = set(conn.execute(text("SELECT action FROM admin_actions")).scalars())
            assert actions == {"settings.smtp", "settings.cms"}

        command.upgrade(cfg, "0042")
        with engine.connect() as conn:
            assert "institute_domains" in inspect(conn).get_table_names()
            cols = {col["name"] for col in inspect(conn).get_columns("admin_actions")}
            assert "institute_id" in cols
            ids = set(conn.execute(text("SELECT institute_id FROM admin_actions")).scalars())
            assert ids == {None}
            assert conn.execute(text("SELECT count(*) FROM institutes")).scalar_one() == 1
    finally:
        engine.dispose()
