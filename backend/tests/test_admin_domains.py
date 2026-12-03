"""Phase 3 Super Admin domain APIs. The TXT resolver is a test double, not live DNS."""

import json
import threading
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import build_engine
from backend.app.core.errors import AppError
from backend.app.models import (
    AdminAction,
    Base,
    DomainChallengeStatus,
    DomainType,
    DomainEventType,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainVerificationStatus,
    Institute,
    InstituteDomain,
    InstituteDomainChallenge,
    InstituteDomainEvent,
    InstituteStatus,
    User,
)
from backend.app.models.domain import DOMAIN_COOLDOWN_DAYS
from backend.app.services import domain_service
from backend.app.services.domain_dns import MapTxtResolver, get_txt_resolver
from backend.app.services.domain_names import normalize_hostname
from backend.tests.conftest import csrf_headers


@pytest.fixture
def admin(app, db, make_user):
    client = make_user("boss@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "boss@example.com"))
    user.is_admin = True
    db.commit()
    client.user = user
    return client


@pytest.fixture
def member(app, db, make_user):
    client = make_user("member@example.com", client=TestClient(app, raise_server_exceptions=False))
    client.user = db.scalar(select(User).where(User.email == "member@example.com"))
    return client


@pytest.fixture
def campus(db):
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add(institute)
    db.commit()
    return institute


def send(client, method, path, body=None):
    return client.request(method, f"/api/admin{path}", json=body, headers=csrf_headers(client))


def data(resp):
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def register(client, institute, hostname, domain_type=None):
    body = {"hostname": hostname}
    if domain_type:
        body["domain_type"] = domain_type
    return data(send(client, "POST", f"/institutes/{institute.id}/domains", body))


def row(db, hostname):
    found = db.scalar(select(InstituteDomain).where(InstituteDomain.hostname == hostname))
    db.refresh(found)
    return found


def ready(db, hostname, *, ssl=DomainSslStatus.ACTIVE):
    domain = row(db, hostname)
    domain.routing_status = DomainRoutingStatus.READY
    domain.ssl_status = ssl
    db.commit()
    return domain


def challenge(client, institute, domain_id, resolver):
    payload = data(send(client, "POST", f"/institutes/{institute.id}/domains/{domain_id}/challenge"))
    resolver.records[payload["host"]] = [payload["value"]]
    return payload


def test_normalize_strips_dot_and_encodes_idna():
    parsed = normalize_hostname("München.De.")
    assert parsed.hostname == "xn--mnchen-3ya.de"
    assert parsed.domain_type.value == "custom_apex"


@pytest.mark.parametrize("hostname", [
    "https://harbor.edu",
    "harbor.edu/path",
    "harbor.edu:443",
    "bad_name.edu",
    "1.2.3.4",
    "-bad.edu",
    "applyxai.com",
    "www.applyxai.com",
    "api.applyxai.com",
    "admin.applyxai.com",
    "localhost.applyxai.com",
    "nested.campus.applyxai.com",
])
def test_invalid_or_reserved_hostnames_are_rejected(admin, campus, hostname):
    resp = send(admin, "POST", f"/institutes/{campus.id}/domains", {"hostname": hostname})
    assert resp.status_code == 422, resp.text


def test_client_domain_type_cannot_impersonate_the_platform(admin, campus):
    resp = send(admin, "POST", f"/institutes/{campus.id}/domains", {
        "hostname": "harbor.applyxai.com", "domain_type": "custom_apex",
    })
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "DOMAIN_TYPE_MISMATCH"


def test_non_admin_is_denied_and_missing_institute_is_not_found(admin, member):
    missing = uuid.uuid4()
    assert send(member, "POST", f"/institutes/{missing}/domains", {"hostname": "x.edu"}).status_code == 403
    assert send(admin, "POST", f"/institutes/{missing}/domains", {"hostname": "x.edu"}).status_code == 404


def test_suspended_institute_cannot_register(admin, db, campus):
    campus.status = InstituteStatus.SUSPENDED
    db.commit()
    resp = send(admin, "POST", f"/institutes/{campus.id}/domains", {"hostname": "harbor.applyxai.com"})
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "INSTITUTE_NOT_ELIGIBLE"


def test_registers_each_domain_type_and_lists_without_secrets(admin, campus):
    platform = register(admin, campus, "Harbor.Applyxai.com.", "platform_subdomain")
    apex = register(admin, campus, "harbor.edu", "custom_apex")
    sub = register(admin, campus, "careers.harbor.edu", "custom_subdomain")
    assert platform["hostname"] == "harbor.applyxai.com"
    assert platform["verification_status"] == "not_required"
    assert platform["is_active"] is False
    assert apex["verification_status"] == "pending"
    assert sub["domain_type"] == "custom_subdomain"
    listed = data(admin.get(f"/api/admin/institutes/{campus.id}/domains"))
    blob = json.dumps(listed)
    assert listed["total"] == 3
    assert "token_hash" not in blob
    assert "private_key" not in blob
    assert {item["hostname"] for item in listed["items"]} == {
        "harbor.applyxai.com", "harbor.edu", "careers.harbor.edu",
    }


def test_duplicate_and_cooldown_keep_the_hostname_reserved(admin, db, campus):
    created = register(admin, campus, "harbor.applyxai.com")
    again = send(admin, "POST", f"/institutes/{campus.id}/domains", {"hostname": "harbor.applyxai.com"})
    assert again.status_code == 409
    removed = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/remove", {"reason": "left"}))
    assert removed["released_at"] is None
    assert removed["reuse_after"] is not None
    blocked = send(admin, "POST", f"/institutes/{campus.id}/domains", {"hostname": "harbor.applyxai.com"})
    assert blocked.status_code == 409
    early = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/release", {})
    assert early.status_code == 409
    institute = db.get(Institute, campus.id)
    assert institute is not None
    assert db.scalar(select(func.count()).select_from(User)) >= 1


def test_waiver_releases_the_name_but_does_not_activate_the_next_registration(admin, db, campus):
    created = register(admin, campus, "harbor.edu")
    send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/remove", {"reason": "rename"})
    missing = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/release", {"waive": True})
    assert missing.status_code == 422
    released = data(send(
        admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/release",
        {"waive": True, "reason": "customer confirmed the old site is gone"},
    ))
    assert released["released_at"] is not None
    nxt = register(admin, campus, "harbor.edu")
    assert nxt["is_active"] is False
    assert nxt["verification_status"] == "pending"
    ready(db, "harbor.edu")
    denied = send(admin, "POST", f"/institutes/{campus.id}/domains/{nxt['id']}/activate")
    assert denied.status_code == 409
    assert denied.json()["error"]["code"] == "NOT_VERIFIED"


def test_release_after_cooldown_without_a_waiver(admin, db, campus):
    created = register(admin, campus, "harbor.edu")
    removed = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/remove", {"reason": "done"}))
    held = datetime.fromisoformat(removed["reuse_after"]) - datetime.fromisoformat(removed["removed_at"])
    assert held.days == DOMAIN_COOLDOWN_DAYS
    domain = row(db, "harbor.edu")
    domain.reuse_after = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    released = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/release", {}))
    assert released["released_at"] is not None


def test_challenge_expiry_mismatch_and_one_time_mock_verification(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    created = register(admin, campus, "harbor.edu")
    first = challenge(admin, campus, created["id"], resolver)
    token = first["value"].split("=", 1)[1]
    second = challenge(admin, campus, created["id"], resolver)
    assert first["challenge_id"] != second["challenge_id"]
    old = db.get(InstituteDomainChallenge, uuid.UUID(first["challenge_id"]))
    db.refresh(old)
    assert old.status == DomainChallengeStatus.REVOKED
    resolver.records[second["host"]] = ["applyxai-verification=wrong"]
    mismatch = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "VERIFICATION_FAILED"
    resolver.records[second["host"]] = [second["value"]]
    verified = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify"))
    assert verified["verification_status"] == "verified"
    assert verified["is_active"] is False
    again = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "CHALLENGE_CONSUMED"
    hashes = list(db.scalars(select(InstituteDomainChallenge.token_hash)))
    blob = json.dumps({
        "events": [
            {"metadata": event.metadata_json, "reason": event.reason}
            for event in db.scalars(select(InstituteDomainEvent))
        ],
        "actions": [action.details for action in db.scalars(select(AdminAction))],
        "list": data(admin.get(f"/api/admin/institutes/{campus.id}/domains")),
    })
    assert token not in blob
    assert second["value"] not in blob
    assert all(item not in blob for item in hashes)
    assert "token_hash" not in blob


def test_expired_challenge_is_rejected(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    created = register(admin, campus, "harbor.edu")
    issued = challenge(admin, campus, created["id"], resolver)
    current = db.get(InstituteDomainChallenge, uuid.UUID(issued["challenge_id"]))
    current.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    resp = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CHALLENGE_EXPIRED"


def test_activation_requires_verification_routing_and_ssl(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    custom = register(admin, campus, "harbor.edu")
    denied = send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate")
    assert denied.status_code == 409
    issued = challenge(admin, campus, custom["id"], resolver)
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/verify"))
    still = send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate")
    assert still.json()["error"]["code"] == "ROUTING_NOT_READY"
    ready(db, "harbor.edu", ssl=DomainSslStatus.PENDING)
    assert send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate").json()["error"]["code"] == "SSL_NOT_READY"
    ready(db, "harbor.edu")
    live = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate"))
    assert live["is_active"] is True
    assert live["is_primary"] is True
    assert issued["record_type"] == "TXT"

    platform = register(admin, campus, "harbor.applyxai.com")
    assert send(admin, "POST", f"/institutes/{campus.id}/domains/{platform['id']}/activate").status_code == 409
    ready(db, "harbor.applyxai.com", ssl=DomainSslStatus.NOT_REQUIRED)
    alias = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{platform['id']}/activate"))
    assert alias["is_active"] is True
    assert alias["is_primary"] is False
    assert alias["verification_status"] == "not_required"


def test_primary_change_keeps_the_alias_and_suspension_blocks_serving(admin, db, campus):
    platform = register(admin, campus, "harbor.applyxai.com")
    custom = register(admin, campus, "harbor.edu")
    ready(db, "harbor.applyxai.com", ssl=DomainSslStatus.NOT_REQUIRED)
    domain = row(db, "harbor.edu")
    domain.verification_status = DomainVerificationStatus.VERIFIED
    domain.verified_at = datetime.now(timezone.utc)
    db.commit()
    ready(db, "harbor.edu")
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{platform['id']}/activate"))
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate"))
    switched = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/primary"))
    assert switched["is_primary"] is True
    alias = row(db, "harbor.applyxai.com")
    assert alias.is_active is True
    assert alias.is_primary is False
    suspended = data(send(
        admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/suspend", {"reason": "maintenance"},
    ))
    assert suspended["is_active"] is False
    assert suspended["is_primary"] is False
    assert row(db, "harbor.applyxai.com").is_primary is True
    blocked = send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate")
    assert blocked.status_code == 409
    restored = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/reinstate"))
    assert restored["is_active"] is True
    assert restored["is_primary"] is False


def test_removal_preserves_history_and_does_not_delete_the_institute(admin, db, campus):
    created = register(admin, campus, "harbor.applyxai.com")
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/remove", {"reason": "closed campus name"}))
    assert db.get(Institute, campus.id) is not None
    events = list(db.scalars(select(InstituteDomainEvent).where(
        InstituteDomainEvent.domain_id == uuid.UUID(created["id"])
    )))
    kinds = {event.event_type for event in events}
    assert DomainEventType.REMOVED in kinds
    assert DomainEventType.COOLDOWN_STARTED in kinds
    actions = list(db.scalars(select(AdminAction).where(AdminAction.action == "domain.remove")))
    assert actions
    assert actions[0].institute_id == campus.id
    assert "token" not in json.dumps(actions[0].details)


def test_audits_cover_both_sides_of_a_primary_change(admin, db, campus):
    platform = register(admin, campus, "harbor.applyxai.com")
    custom = register(admin, campus, "harbor.edu")
    ready(db, "harbor.applyxai.com", ssl=DomainSslStatus.NOT_REQUIRED)
    domain = row(db, "harbor.edu")
    domain.verification_status = DomainVerificationStatus.VERIFIED
    db.commit()
    ready(db, "harbor.edu")
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{platform['id']}/activate"))
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/activate"))
    data(send(admin, "POST", f"/institutes/{campus.id}/domains/{custom['id']}/primary"))
    events = list(db.scalars(select(InstituteDomainEvent)))
    kinds = [event.event_type for event in events]
    assert DomainEventType.PRIMARY_CLEARED in kinds
    assert kinds.count(DomainEventType.PRIMARY_SET) >= 1
    assert all(event.actor_id == admin.user.id for event in events)
    assert all("token_hash" not in json.dumps(event.metadata_json) for event in events)


def test_pending_institute_cannot_activate(admin, db, campus):
    created = register(admin, campus, "harbor.applyxai.com")
    ready(db, "harbor.applyxai.com", ssl=DomainSslStatus.NOT_REQUIRED)
    campus.status = InstituteStatus.PENDING
    db.commit()
    resp = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/activate")
    assert resp.status_code == 409


def _race_db(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path}/race.db")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def test_concurrent_registration_leaves_one_hostname(tmp_path):
    factory = _race_db(tmp_path)
    session = factory()
    admin = User(email="boss@example.com", password_hash="hash", is_admin=True)
    institute = Institute(name="Race", email="race@example.com", status=InstituteStatus.ACTIVE)
    session.add_all([admin, institute])
    session.commit()
    admin_id, institute_id = admin.id, institute.id
    session.close()
    outcomes = []

    def claim():
        local = factory()
        actor = local.get(User, admin_id)
        try:
            domain_service.register_domain(local, actor, institute_id, "race.applyxai.com")
            local.commit()
            outcomes.append("ok")
        except AppError:
            outcomes.append("conflict")
            local.rollback()
        finally:
            local.close()

    threads = [threading.Thread(target=claim) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = factory()
    count = check.scalar(select(func.count()).select_from(InstituteDomain).where(
        InstituteDomain.hostname == "race.applyxai.com",
        InstituteDomain.released_at.is_(None),
    ))
    check.close()
    assert count == 1
    assert outcomes.count("ok") == 1


def test_concurrent_primary_changes_leave_one_primary(tmp_path):
    factory = _race_db(tmp_path)
    session = factory()
    admin = User(email="boss@example.com", password_hash="hash", is_admin=True)
    institute = Institute(name="Race", email="race@example.com", status=InstituteStatus.ACTIVE)
    session.add(admin)
    session.add(institute)
    session.flush()
    now = datetime.now(timezone.utc)
    first = InstituteDomain(
        institute_id=institute.id, hostname="race.applyxai.com", domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=True, is_primary=True, activated_at=now,
    )
    second = InstituteDomain(
        institute_id=institute.id, hostname="race.edu", domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFIED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=True, is_primary=False, activated_at=now, verified_at=now,
    )
    session.add_all([first, second])
    session.commit()
    admin_id, institute_id, first_id, second_id = admin.id, institute.id, first.id, second.id
    session.close()

    def flip(domain_id):
        local = factory()
        actor = local.get(User, admin_id)
        try:
            domain_service.set_primary(local, actor, institute_id, domain_id)
            local.commit()
        except AppError:
            local.rollback()
        finally:
            local.close()

    threads = [threading.Thread(target=flip, args=(domain_id,)) for domain_id in (first_id, second_id)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = factory()
    rows = list(check.scalars(select(InstituteDomain).where(InstituteDomain.institute_id == institute_id)))
    check.close()
    assert sum(item.is_primary for item in rows) == 1
    assert all(item.is_active for item in rows)


def test_activation_cannot_win_against_removal(tmp_path):
    factory = _race_db(tmp_path)
    session = factory()
    admin = User(email="boss@example.com", password_hash="hash", is_admin=True)
    institute = Institute(name="Race", email="race@example.com", status=InstituteStatus.ACTIVE)
    session.add_all([admin, institute])
    session.flush()
    now = datetime.now(timezone.utc)
    domain = InstituteDomain(
        institute_id=institute.id, hostname="race.applyxai.com", domain_type=DomainType.PLATFORM_SUBDOMAIN,
        verification_status=DomainVerificationStatus.NOT_REQUIRED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=False, activated_at=None,
    )
    session.add(domain)
    session.commit()
    admin_id, institute_id, domain_id = admin.id, institute.id, domain.id
    session.close()

    def activate():
        local = factory()
        try:
            domain_service.activate_domain(local, local.get(User, admin_id), institute_id, domain_id)
            local.commit()
        except AppError:
            local.rollback()
        finally:
            local.close()

    def remove():
        local = factory()
        try:
            domain_service.remove_domain(local, local.get(User, admin_id), institute_id, domain_id, "race")
            local.commit()
        except AppError:
            local.rollback()
        finally:
            local.close()

    threads = [threading.Thread(target=activate), threading.Thread(target=remove)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = factory()
    saved = check.get(InstituteDomain, domain_id)
    removed = check.scalar(select(InstituteDomainEvent.id).where(
        InstituteDomainEvent.domain_id == domain_id,
        InstituteDomainEvent.event_type == DomainEventType.REMOVED,
    ))
    check.close()
    if removed is not None:
        assert saved.removed_at is not None
        assert saved.is_active is False
    else:
        assert saved.is_active is True


def test_release_racing_a_new_registration_keeps_one_unreleased_name(tmp_path):
    factory = _race_db(tmp_path)
    session = factory()
    admin = User(email="boss@example.com", password_hash="hash", is_admin=True)
    institute = Institute(name="Race", email="race@example.com", status=InstituteStatus.ACTIVE)
    session.add_all([admin, institute])
    session.flush()
    past = datetime.now(timezone.utc) - timedelta(days=1)
    domain = InstituteDomain(
        institute_id=institute.id, hostname="old.edu", domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFIED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=False, removed_at=past, reuse_after=past,
    )
    session.add(domain)
    session.commit()
    admin_id, institute_id, domain_id = admin.id, institute.id, domain.id
    session.close()

    def release():
        local = factory()
        try:
            domain_service.release_domain(local, local.get(User, admin_id), institute_id, domain_id)
            local.commit()
        except AppError:
            local.rollback()
        finally:
            local.close()

    def claim():
        local = factory()
        try:
            domain_service.register_domain(local, local.get(User, admin_id), institute_id, "old.edu")
            local.commit()
        except AppError:
            local.rollback()
        finally:
            local.close()

    threads = [threading.Thread(target=release), threading.Thread(target=claim)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = factory()
    rows = list(check.scalars(select(InstituteDomain).where(InstituteDomain.hostname == "old.edu")))
    check.close()
    assert sum(item.released_at is None for item in rows) <= 1
    fresh = [item for item in rows if item.id != domain_id]
    assert all(item.is_active is False and item.verification_status == DomainVerificationStatus.PENDING for item in fresh)


def test_current_challenge_prefers_pending_over_revoked_with_identical_timestamps(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    created = register(admin, campus, "same-tick.edu")
    first = challenge(admin, campus, created["id"], resolver)
    second = challenge(admin, campus, created["id"], resolver)
    first_row = db.get(InstituteDomainChallenge, uuid.UUID(first["challenge_id"]))
    second_row = db.get(InstituteDomainChallenge, uuid.UUID(second["challenge_id"]))
    same_instant = datetime.now(timezone.utc)
    first_row.created_at = same_instant
    second_row.created_at = same_instant
    first_row.expires_at = same_instant + timedelta(hours=1)
    second_row.expires_at = same_instant + timedelta(hours=1)
    db.commit()

    resolver.records[second["host"]] = ["applyxai-verification=wrong"]
    mismatch = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "VERIFICATION_FAILED"

    resolver.records[second["host"]] = [second["value"]]
    verified = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify"))
    assert verified["verification_status"] == "verified"

    again = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "CHALLENGE_CONSUMED"


def test_revoked_and_superseded_challenges_cannot_be_reused(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    created = register(admin, campus, "revoke-check.edu")
    first = challenge(admin, campus, created["id"], resolver)
    second = challenge(admin, campus, created["id"], resolver)

    first_row = db.get(InstituteDomainChallenge, uuid.UUID(first["challenge_id"]))
    assert first_row.status == DomainChallengeStatus.REVOKED

    # Presenting the superseded (revoked) challenge's TXT token must fail against the active pending challenge.
    resolver.records[second["host"]] = [first["value"]]
    stale = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERIFICATION_FAILED"

    # If the active challenge is also revoked, verification is rejected and REVOKED status is preserved.
    second_row = db.get(InstituteDomainChallenge, uuid.UUID(second["challenge_id"]))
    second_row.status = DomainChallengeStatus.REVOKED
    db.commit()
    resolver.records[second["host"]] = [second["value"]]
    revoked = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert revoked.status_code == 409
    assert revoked.json()["error"]["code"] == "CHALLENGE_REVOKED"
    db.refresh(second_row)
    assert second_row.status == DomainChallengeStatus.REVOKED


def test_expired_matching_challenge_rejected_and_newer_expired_beats_older_consumed(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    created = register(admin, campus, "reverify.edu")
    first = challenge(admin, campus, created["id"], resolver)
    verified = data(send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify"))
    assert verified["verification_status"] == "verified"

    # Consumed challenge cannot authorize a repeat verification even with valid TXT still in DNS.
    repeat = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert repeat.status_code == 409
    assert repeat.json()["error"]["code"] == "CHALLENGE_CONSUMED"

    # Issuing a newer challenge supersedes the historical consumed one; if it expires, even a matching TXT fails.
    second = challenge(admin, campus, created["id"], resolver)
    first_row = db.get(InstituteDomainChallenge, uuid.UUID(first["challenge_id"]))
    second_row = db.get(InstituteDomainChallenge, uuid.UUID(second["challenge_id"]))
    base_time = datetime.now(timezone.utc)
    first_row.created_at = base_time - timedelta(days=2)
    second_row.created_at = base_time - timedelta(days=1)
    second_row.expires_at = base_time - timedelta(minutes=1)
    db.commit()

    resolver.records[second["host"]] = [second["value"]]
    expired_first = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert expired_first.status_code == 409
    assert expired_first.json()["error"]["code"] == "CHALLENGE_EXPIRED"

    # Subsequent attempt must still report CHALLENGE_EXPIRED for the newer challenge, not resurrect old CONSUMED.
    expired_second = send(admin, "POST", f"/institutes/{campus.id}/domains/{created['id']}/verify")
    assert expired_second.status_code == 409
    assert expired_second.json()["error"]["code"] == "CHALLENGE_EXPIRED"


def test_domain_challenge_tenant_and_domain_isolation(app, admin, db, campus):
    resolver = MapTxtResolver()
    app.dependency_overrides[get_txt_resolver] = lambda: resolver
    other_institute = Institute(name="Other", email="other@example.com", status=InstituteStatus.ACTIVE)
    db.add(other_institute)
    db.commit()

    dom_a = register(admin, campus, "alpha.edu")
    dom_b = register(admin, other_institute, "beta.edu")
    chal_a = challenge(admin, campus, dom_a["id"], resolver)
    chal_b = challenge(admin, other_institute, dom_b["id"], resolver)

    # Cross-institute path mismatch must return 404.
    cross_challenge = send(admin, "POST", f"/institutes/{campus.id}/domains/{dom_b['id']}/challenge")
    assert cross_challenge.status_code == 404
    cross_verify = send(admin, "POST", f"/institutes/{campus.id}/domains/{dom_b['id']}/verify")
    assert cross_verify.status_code == 404

    # Domain A's valid TXT token placed on Domain B's verification host cannot verify Domain B.
    resolver.records[chal_b["host"]] = [chal_a["value"]]
    spoof = send(admin, "POST", f"/institutes/{other_institute.id}/domains/{dom_b['id']}/verify")
    assert spoof.status_code == 409
    assert spoof.json()["error"]["code"] == "VERIFICATION_FAILED"
    assert row(db, "beta.edu").verification_status != DomainVerificationStatus.VERIFIED

