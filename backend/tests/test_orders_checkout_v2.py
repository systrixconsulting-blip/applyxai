"""Catalogue order checkout v2 and Connect stay dark until their flags are on."""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.config import get_settings, settings
from backend.app.models import (
    PriceBook,
    PriceBookStatus,
    Product,
    ProductPrice,
    ProductPriceStatus,
    ProductStatus,
    User,
)
from backend.tests.conftest import csrf_headers


@pytest.fixture
def alice(app, db, make_user):
    client = make_user("alice-orders@example.com", client=TestClient(app, raise_server_exceptions=False))
    client.user = db.scalar(select(User).where(User.email == "alice-orders@example.com"))
    return client


@pytest.fixture
def admin(app, db, make_user):
    client = make_user("boss-orders@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "boss-orders@example.com"))
    user.is_admin = True
    db.commit()
    return client


def test_orders_list_hidden_when_flag_off(alice):
    assert settings.ENABLE_MONETIZATION_CHECKOUT_V2 is False
    r = alice.get("/api/orders")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_AVAILABLE"


def test_orders_checkout_hidden_when_flag_off(alice):
    r = alice.post(
        "/api/orders/checkout",
        headers=csrf_headers(alice),
        json={
            "product_id": str(uuid.uuid4()),
            "idempotency_key": "test-key-abcdefgh",
            "quantity": 1,
        },
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_AVAILABLE"


def test_connect_hidden_when_flag_off(alice):
    assert settings.ENABLE_APPLYX_CONNECT is False
    r = alice.get("/api/connect/channels")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_AVAILABLE"


def test_admin_finance_ledger_lists(admin):
    r = admin.get("/api/admin/finance/ledger")
    assert r.status_code == 200
    assert r.json()["success"] is True
    assert r.json()["data"]["items"] == []


def test_order_checkout_instant_fulfils_when_flags_on(alice, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "ENABLE_MONETIZATION_CATALOGUE", True)
    monkeypatch.setattr(get_settings(), "ENABLE_MONETIZATION_CHECKOUT_V2", True)
    monkeypatch.setattr(get_settings(), "PAYMENT_DEV_INSTANT_CHECKOUT", True)
    monkeypatch.setattr(settings, "ENABLE_MONETIZATION_CATALOGUE", True)
    monkeypatch.setattr(settings, "ENABLE_MONETIZATION_CHECKOUT_V2", True)
    monkeypatch.setattr(settings, "PAYMENT_DEV_INSTANT_CHECKOUT", True)

    product = Product(sku="ORD-SVC", name="Order Service", status=ProductStatus.ACTIVE, fulfilment_type="entitlement_activation")
    db.add(product)
    db.flush()
    book = PriceBook(code="default", name="Default", currency="INR", status=PriceBookStatus.ACTIVE)
    db.add(book)
    db.flush()
    db.add(
        ProductPrice(
            product_id=product.id,
            price_book_id=book.id,
            amount_cents=2500,
            currency="INR",
            status=ProductPriceStatus.PUBLISHED,
            published_at=datetime.now(timezone.utc),
        )
    )
    db.commit()

    r = alice.post(
        "/api/orders/checkout",
        headers=csrf_headers(alice),
        json={"product_id": str(product.id), "idempotency_key": "idem-order-checkout-1", "quantity": 1},
    )
    assert r.status_code == 200, r.text
    body = r.json()["data"]
    assert body["order"]["status"] == "fulfilled"
    assert body["checkout"]["mode"] == "instant"

    # Idempotent replay
    r2 = alice.post(
        "/api/orders/checkout",
        headers=csrf_headers(alice),
        json={"product_id": str(product.id), "idempotency_key": "idem-order-checkout-1", "quantity": 1},
    )
    assert r2.status_code == 200
    assert r2.json()["data"]["replayed"] is True
