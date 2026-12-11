"""OD-18 suppression + CRM map scaffold + OD-17 outbox (no third-party calls)."""

import uuid

import pytest
from sqlalchemy import select

from backend.app.core.errors import AppError
from backend.app.models import InstituteLead, InstituteLeadProfile, User
from backend.app.models.crm_ops import DomainOutbox
from backend.app.models.orders import FulfilmentJob, Order, OrderItem
from backend.app.services import (
    crm_identity_map_service,
    domain_outbox_service,
    outreach_suppression_service,
)


def _user(db, email: str) -> User:
    row = db.scalar(select(User).where(User.email == email))
    assert row is not None
    return row


def _lead(db, *, email="campus@example.edu", phone="9876543210") -> InstituteLead:
    lead = InstituteLead(
        dedupe_key=f"test-{uuid.uuid4()}",
        display_name="Test Campus",
        status="discovered",
        completeness_score=100,
        source_platform="google",
    )
    db.add(lead)
    db.flush()
    db.add(
        InstituteLeadProfile(
            lead_id=lead.id,
            payload={"emails": [email], "phones": [phone], "name": "Test Campus"},
            confidence=1.0,
        )
    )
    db.commit()
    db.refresh(lead)
    return lead


def test_suppression_blocks_send_outreach(db, make_user):
    make_user("od18-admin2@example.com")
    admin = _user(db, "od18-admin2@example.com")
    lead = _lead(db)
    outreach_suppression_service.suppress(db, lead, actor=admin, reason="STOP")
    db.commit()
    with pytest.raises(AppError) as err:
        outreach_suppression_service.assert_not_suppressed(db, lead, "email")
    assert err.value.code == "OUTREACH_SUPPRESSED"
    snap = outreach_suppression_service.lead_suppression_snapshot(db, lead)
    assert snap["suppressed"] is True


def test_crm_link_propose_confirm_rollback_no_blind_merge(db, make_user):
    make_user("crm-map@example.com")
    admin = _user(db, "crm-map@example.com")
    row = crm_identity_map_service.propose_link(
        db,
        actor=admin,
        left_entity_type="institute_lead",
        left_entity_id=str(uuid.uuid4()),
        right_entity_type="company_directory",
        right_entity_id=str(uuid.uuid4()),
        notes="manual propose",
    )
    db.commit()
    assert row.status == "proposed"
    assert row.meta.get("no_blind_merge") is True
    confirmed = crm_identity_map_service.confirm_link(db, row.id, actor=admin)
    db.commit()
    assert confirmed.status == "confirmed"
    rolled = crm_identity_map_service.rollback_link(db, row.id, actor=admin)
    db.commit()
    assert rolled.status == "rolled_back"


def test_domain_outbox_fulfils_order(db, make_user):
    make_user("outbox-buyer@example.com")
    user = _user(db, "outbox-buyer@example.com")
    order = Order(
        user_id=user.id,
        order_number=f"AX-{uuid.uuid4().hex[:8].upper()}",
        status="paid",
        currency="INR",
        subtotal_cents=10000,
        tax_cents=1800,
        total_cents=11800,
        idempotency_key=f"outbox-{uuid.uuid4().hex}",
    )
    db.add(order)
    db.flush()
    item = OrderItem(
        order_id=order.id,
        sku="test-sku",
        name="Test product",
        quantity=1,
        unit_cents=10000,
        tax_cents=1800,
        total_cents=11800,
        fulfilment_type="entitlement_activation",
        fulfilment_status="pending",
    )
    db.add(item)
    db.flush()
    domain_outbox_service.enqueue(
        db,
        topic="order.fulfil",
        payload={"order_id": str(order.id)},
        idempotency_key=f"order.fulfil:{order.id}",
    )
    result = domain_outbox_service.process_pending(db, limit=5)
    db.commit()
    assert result["succeeded"] >= 1
    row = db.scalar(select(DomainOutbox).where(DomainOutbox.idempotency_key == f"order.fulfil:{order.id}"))
    assert row is not None and row.status == "succeeded"
    job = db.scalar(select(FulfilmentJob).where(FulfilmentJob.order_id == order.id))
    assert job is not None and job.status == "succeeded"
