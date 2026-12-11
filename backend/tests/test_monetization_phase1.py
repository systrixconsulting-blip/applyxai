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


def test_staff_candidate_context_and_matches(app, alice, db, make_user):
    from backend.app.models import UserProfile

    agent_client = make_user("agent@example.com", client=TestClient(app, raise_server_exceptions=False))
    agent = db.scalar(select(User).where(User.email == "agent@example.com"))
    staff_service.create_membership(db, agent, role=StaffMemberRole.INTERNAL_AGENT)
    db.add(UserProfile(user_id=alice.user.id, headline="Backend engineer", current_title="Engineer", skills=["Python"]))
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=alice.user.id, status=StaffAssignmentStatus.ACTIVE,
    ))
    db.commit()

    listing = agent_client.get("/api/staff/candidates").json()["data"]["items"]
    assert [c["email"] for c in listing] == ["alice@example.com"]
    assert listing[0]["headline"] == "Backend engineer" and listing[0]["skills"] == ["Python"]
    assert "password_hash" not in listing[0]

    one = agent_client.get(f"/api/staff/candidates/{alice.user.id}").json()["data"]
    assert one["current_title"] == "Engineer" and one["is_active"] is True

    assert agent_client.get(f"/api/staff/candidates/{alice.user.id}/matches").json()["data"]["items"] == []
    refreshed = agent_client.post(
        f"/api/staff/candidates/{alice.user.id}/matches/refresh", headers=csrf_headers(agent_client),
    )
    assert refreshed.status_code == 200 and "items" in refreshed.json()["data"]

    # A candidate who is not assigned stays out of reach.
    stranger = make_user("zed@example.com", client=TestClient(app))
    zed = db.scalar(select(User).where(User.email == "zed@example.com"))
    assert agent_client.get(f"/api/staff/candidates/{zed.id}/matches").status_code == 403
    assert agent_client.post(
        f"/api/staff/candidates/{zed.id}/matches/refresh", headers=csrf_headers(agent_client),
    ).status_code == 403
    del stranger


def test_staff_matches_carry_application_outcomes(app, alice, db, make_user):
    from backend.app.models import Application, ApplicationStatus, Job, JobMatch

    agent_client = make_user("agent@example.com", client=TestClient(app, raise_server_exceptions=False))
    agent = db.scalar(select(User).where(User.email == "agent@example.com"))
    staff_service.create_membership(db, agent, role=StaffMemberRole.INTERNAL_AGENT)
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=alice.user.id, status=StaffAssignmentStatus.ACTIVE,
    ))
    jobs = {name: Job(external_id=f"out-{name}", title=f"{name} role", company="Acme", location="Pune")
            for name in ("matched", "applied", "skipped", "failed", "queued")}
    db.add_all(jobs.values())
    db.flush()
    db.add(JobMatch(user_id=alice.user.id, job_id=jobs["matched"].id, score=80, detail={"confidence": "high"},
                    matched_at=datetime.now(timezone.utc)))
    for name, status in (("matched", ApplicationStatus.APPLIED), ("applied", ApplicationStatus.APPLIED),
                         ("skipped", ApplicationStatus.SKIPPED), ("failed", ApplicationStatus.FAILED),
                         ("queued", ApplicationStatus.QUEUED)):
        db.add(Application(user_id=alice.user.id, job_id=jobs[name].id, status=status,
                           failure_reason="secret reason" if name == "failed" else ""))
    db.commit()

    response = agent_client.get(f"/api/staff/candidates/{alice.user.id}/matches")
    assert response.status_code == 200, response.text
    items = response.json()["data"]["items"]
    by_title = {row["job_title"]: row for row in items}
    # The scored match keeps its score and gains the outcome.
    assert by_title["matched role"]["score"] == 80 and by_title["matched role"]["application_status"] == "applied"
    # Jobs the match engine did not score still appear, unscored, with their outcome.
    for name in ("applied", "skipped", "failed"):
        assert by_title[f"{name} role"]["score"] is None
        assert by_title[f"{name} role"]["application_status"] == name
    # Outcomes other than applied, skipped, and failed are not pulled in as extra jobs.
    assert "queued role" not in by_title
    # Only the outcome label is shared, never the failure reason.
    assert "secret reason" not in response.text


def test_agent_and_candidate_chat(app, alice, db, make_user):
    from backend.app.models import Notification, SupportMessage

    agent_client = make_user("agent@example.com", client=TestClient(app, raise_server_exceptions=False))
    other_client = make_user("other@example.com", client=TestClient(app, raise_server_exceptions=False))
    agent = db.scalar(select(User).where(User.email == "agent@example.com"))
    other = db.scalar(select(User).where(User.email == "other@example.com"))
    staff_service.create_membership(db, agent, role=StaffMemberRole.INTERNAL_AGENT)
    staff_service.create_membership(db, other, role=StaffMemberRole.INTERNAL_AGENT)
    db.add(StaffCandidateAssignment(
        staff_user_id=agent.id, candidate_user_id=alice.user.id, status=StaffAssignmentStatus.ACTIVE,
    ))
    db.commit()
    chat = f"/api/staff/candidates/{alice.user.id}/chat"

    # Only the assigned agent can open or write in the conversation.
    assert other_client.get(chat).status_code == 403
    assert other_client.post(chat, json={"body": "hi"}, headers=csrf_headers(other_client)).status_code == 403
    assert alice.get(chat).status_code == 403

    opened = agent_client.get(chat)
    assert opened.status_code == 200, opened.text
    assert opened.json()["data"]["messages"] == []
    assert agent_client.post(chat, json={"body": "   "}, headers=csrf_headers(agent_client)).status_code == 422
    sent = agent_client.post(chat, json={"body": "Hello, I am your agent."}, headers=csrf_headers(agent_client))
    assert sent.status_code == 200
    assert sent.json()["data"]["message"]["sender"] == "agent"

    # The candidate sees the agent's message in their own thread and knows who the agent is.
    mine = alice.get("/api/support/thread").json()["data"]
    assert [m["body"] for m in mine["messages"]] == ["Hello, I am your agent."]
    assert mine["messages"][0]["meta"]["staff_name"]
    assert len(mine["agents"]) == 1
    assert db.scalar(select(Notification).where(Notification.user_id == alice.user.id, Notification.type == "support_message"))

    reply = alice.post("/api/support/messages", json={"body": "Thanks!"}, headers=csrf_headers(alice))
    assert reply.status_code == 200
    assert db.scalar(select(Notification).where(Notification.user_id == agent.id, Notification.type == "support_message"))
    seen = agent_client.get(chat).json()["data"]["messages"]
    assert [m["sender"] for m in seen] == ["agent", "user"]

    inbox = agent_client.get("/api/staff/chats").json()["data"]["items"]
    assert len(inbox) == 1 and inbox[0]["awaiting_reply"] is True and inbox[0]["last_message"] == "Thanks!"

    # Payment links and live-interview tokens never reach the agent.
    import uuid as _uuid
    thread_id = _uuid.UUID(mine["thread"]["id"])
    db.add(SupportMessage(thread_id=thread_id, sender="system", kind="token", body="token 12345678", meta={"token": "12345678"}))
    db.commit()
    assert "12345678" not in agent_client.get(chat).text
    assert any(m["kind"] == "token" for m in alice.get("/api/support/thread").json()["data"]["messages"])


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
    data = r.json()["data"]
    assert data["items"] == []
    assert data["enabled"] is False
    assert data["reason"] == "monetization_catalogue_disabled"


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
