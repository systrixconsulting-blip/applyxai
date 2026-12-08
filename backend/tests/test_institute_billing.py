"""Institute billing: payments and tax invoices are scoped to the campus."""

from fastapi.testclient import TestClient

from backend.app.core.security import hash_password
from backend.app.models import (
    Institute,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    Payment,
    Plan,
    PlanKind,
    Subscription,
    TaxInvoice,
    User,
)
from backend.tests.conftest import PASSWORD


def _campus(db, name, email):
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name=name, email=f"info-{email}", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active"))
    return user, institute


def _paid(db, user, institute, plan, tag):
    sub = Subscription(user_id=user.id, institute_id=institute.id, plan_id=plan.id)
    db.add(sub)
    db.flush()
    pay = Payment(user_id=user.id, subscription_id=sub.id, provider="mock", provider_payment_id=f"pay_{tag}",
                  amount_cents=99900, status="captured")
    db.add(pay)
    db.flush()
    inv = TaxInvoice(user_id=user.id, payment_id=pay.id, invoice_number=f"INV-{tag}", status="issued",
                     supplier_json={}, buyer_json={"name": institute.name}, line_items_json=[],
                     taxable_cents=84661, cgst_cents=7620, sgst_cents=7620, igst_cents=0, total_cents=99900)
    db.add(inv)
    db.flush()
    return pay, inv


def test_institute_sees_only_its_own_payments_and_invoices(app, db):
    plan = Plan(code="campus-x", name="Campus", kind=PlanKind.INSTITUTE, price_cents=99900)
    db.add(plan)
    db.flush()
    dean, harbor = _campus(db, "Harbor", "dean@example.com")
    other, rival = _campus(db, "Rival", "boss@example.com")
    _, mine = _paid(db, dean, harbor, plan, "A")
    _, theirs = _paid(db, other, rival, plan, "B")
    db.commit()

    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": dean.email, "password": PASSWORD}).status_code == 200

    payments = client.get("/api/institute/payments").json()["data"]
    assert payments["total"] == 1 and len(payments["items"]) == 1

    invoices = client.get("/api/institute/invoices").json()["data"]
    assert [i["invoice_number"] for i in invoices["items"]] == ["INV-A"]

    pdf = client.get(f"/api/institute/invoices/{mine.id}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"/api/institute/invoices/{theirs.id}/pdf").status_code == 404
