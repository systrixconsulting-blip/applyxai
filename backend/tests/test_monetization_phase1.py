"""Phase 1 monetization: catalogue, pricing gate, staff RBAC."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import get_settings
from backend.app.models import (
    PriceBook,
    PriceBookStatus,
    Product,
    ProductPrice,
    ProductPriceStatus,
    ProductStatus,
    StaffCandidateAssignment,
    StaffMember,
    StaffMemberRole,
    StaffMemberStatus,
    User,
)
from backend.app.models.enums import StaffAssignmentStatus
from backend.app.services import entitlement_service, staff_service
from backend.tests.conftest import csrf_headers


@pytest.fixture
def admin(app, db, make_user):
    client = make_user("boss@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "boss@example.com"))
    user.is_admin = True
    db.commit()
    return client


@pytest.fixture
def alice(app, db, make_user):
    client = make_user("alice@example.com", client=TestClient(app, raise_server_exceptions=False))
    client.user = db.scalar(select(User).where(User.email == "alice@example.com"))
    return client


def test_draft_product_hidden_from_candidate_catalogue(app, admin, alice, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENABLE_MONETIZATION_CATALOGUE", True)
    r = admin.post(
        "/api/admin/catalogue/products",
        json={"sku": "CAND-TEST", "name": "Test Service", "segment": "candidate"},
        headers=csrf_headers(admin),
    )
    assert r.status_code == 200, r.text
    r2 = alice.get("/api/catalogue/products")
    assert r2.status_code == 200
    assert r2.json()["data"]["items"] == []


def test_published_price_required_for_catalogue_list(app, admin, alice, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENABLE_MONETIZATION_CATALOGUE", True)
    admin.post(
        "/api/admin/catalogue/products",
        json={"sku": "CAND-PUB", "name": "Published"},
        headers=csrf_headers(admin),
    )
    product = db.scalar(select(Product).where(Product.sku == "CAND-PUB"))
    product.status = ProductStatus.ACTIVE
    book = PriceBook(code="default", name="Default", currency="INR", status=PriceBookStatus.ACTIVE)
    db.add(book)
    db.flush()
    db.add(
        ProductPrice(
            product_id=product.id,
            price_book_id=book.id,
            amount_cents=49900,
            currency="INR",
            status=ProductPriceStatus.PUBLISHED,
            published_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    items = alice.get("/api/catalogue/products").json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["sku"] == "CAND-PUB"


def test_price_approve_publish_workflow(app, admin, db, monkeypatch):
    admin.post("/api/admin/catalogue/products", json={"sku": "WF-1", "name": "Workflow"}, headers=csrf_headers(admin))
    product = db.scalar(select(Product).where(Product.sku == "WF-1"))
    book = PriceBook(code="default", name="Default", currency="INR", status=PriceBookStatus.DRAFT)
    db.add(book)
    db.commit()
    r_book = admin.patch(
        f"/api/admin/catalogue/price-books/{book.id}/status",
        json={"status": "active"},
        headers=csrf_headers(admin),
    )
    assert r_book.status_code == 200
    r_price = admin.post(
        f"/api/admin/catalogue/products/{product.id}/prices",
        json={"amount_cents": 10000, "currency": "INR"},
        headers=csrf_headers(admin),
    )
    price_id = r_price.json()["data"]["id"]
    assert admin.post(f"/api/admin/catalogue/prices/{price_id}/publish", headers=csrf_headers(admin)).status_code == 422
    assert admin.post(f"/api/admin/catalogue/prices/{price_id}/approve", headers=csrf_headers(admin)).status_code == 200
    assert admin.post(f"/api/admin/catalogue/prices/{price_id}/publish", headers=csrf_headers(admin)).status_code == 200


def test_staff_candidate_assignment_enforced(app, admin, alice, db, make_user):
    agent_client = make_user("agent@example.com", client=TestClient(app, raise_server_exceptions=False))
    agent = db.scalar(select(User).where(User.email == "agent@example.com"))
    staff_service.create_membership(db, agent, role=StaffMemberRole.INTERNAL_AGENT)
    db.commit()
    assert agent_client.get(f"/api/staff/candidates/{alice.user.id}").status_code == 403
    db.add(
        StaffCandidateAssignment(
            staff_user_id=agent.id,
            candidate_user_id=alice.user.id,
            status=StaffAssignmentStatus.ACTIVE,
        )
    )
    db.commit()
    assert agent_client.get(f"/api/staff/candidates/{alice.user.id}").status_code == 200


def test_entitlement_grant(db, alice):
    row = entitlement_service.grant_entitlement(
        db, alice.user, sku="CAND-ENT", source_type="admin", source_id="test",
    )
    db.commit()
    active = entitlement_service.active_entitlements(db, alice.user.id)
    assert len(active) == 1
    assert active[0].id == row.id


def test_catalogue_flag_off_returns_empty(app, alice, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENABLE_MONETIZATION_CATALOGUE", False)
    r = alice.get("/api/catalogue/products")
    assert r.status_code == 200
    assert r.json()["data"]["items"] == []


def test_staff_api_requires_membership(alice):
    assert alice.get("/api/staff/me").status_code == 403


def test_staff_me_after_membership(app, alice, db):
    staff_service.create_membership(db, alice.user, role=StaffMemberRole.INTERNAL_AGENT)
    db.commit()
    r = alice.get("/api/staff/me")
    assert r.status_code == 200
    body = r.json()["data"]
    assert body["workspace"] == "internal_agent"
    assert "billing.price.publish" not in body["permissions"]


def test_admin_without_staff_cannot_use_staff_api(admin):
    assert admin.get("/api/staff/me").status_code == 403


def test_suspended_staff_denied_on_next_request(app, alice, db):
    staff_service.create_membership(db, alice.user, role=StaffMemberRole.INTERNAL_AGENT)
    db.commit()
    assert alice.get("/api/staff/me").status_code == 200
    member = db.scalar(select(StaffMember).where(StaffMember.user_id == alice.user.id))
    member.status = StaffMemberStatus.SUSPENDED
    db.commit()
    assert alice.get("/api/staff/me").status_code == 403


def test_revoked_assignment_denies_candidate_access(app, admin, alice, db, make_user):
    agent_client = make_user("agent2@example.com", client=TestClient(app, raise_server_exceptions=False))
    agent = db.scalar(select(User).where(User.email == "agent2@example.com"))
    staff_service.create_membership(db, agent, role=StaffMemberRole.INTERNAL_AGENT)
    assignment = StaffCandidateAssignment(
        staff_user_id=agent.id,
        candidate_user_id=alice.user.id,
        status=StaffAssignmentStatus.ACTIVE,
    )
    db.add(assignment)
    db.commit()
    assert agent_client.get(f"/api/staff/candidates/{alice.user.id}").status_code == 200
    assignment.status = StaffAssignmentStatus.REVOKED
    db.commit()
    assert agent_client.get(f"/api/staff/candidates/{alice.user.id}").status_code == 403
