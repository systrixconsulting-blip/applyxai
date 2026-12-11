"""Admin operations: refunds, removing jobs, company edit/merge, entitlements and CSV exports."""

from sqlalchemy import select

from backend.app.models import AdminAction, Entitlement, Job, Notification, Payment, SearchConfig
from backend.app.services import company_directory_service as directory
from backend.app.services.payments import get_payment_provider
from backend.tests.test_admin_api import admin, alice, data, get, null_provider, send  # noqa: F401  (shared fixtures)
from backend.tests.test_job_verification import _job, no_network  # noqa: F401  (autouse fixture)


class FakeProvider:
    name = "razorpay"

    def __init__(self):
        self.refunds = []

    def refund_payment(self, payment_id, amount_cents, reason=""):
        self.refunds.append((payment_id, amount_cents, reason))
        return "rfnd_1"


def _payment(db, alice, **kw):
    row = Payment(user_id=alice.user.id, provider="razorpay", provider_payment_id=kw.pop("pid", "pay_1"),
                  amount_cents=49900, currency="INR", status="captured", method="card", description="Starter", **kw)
    db.add(row)
    db.commit()
    return row


def test_refund_goes_through_the_provider_and_is_audited(app, admin, alice, db):
    from backend.app.models.finance_ledger import FinanceLedgerEntry

    provider = FakeProvider()
    app.dependency_overrides[get_payment_provider] = lambda: provider
    pay = _payment(db, alice)
    part = data(send(admin, "POST", f"/payments/{pay.id}/refund", {"amount_cents": 10000, "reason": "Duplicate charge"}))
    assert part["refunded_cents"] == 10000 and part["status"] == "captured" and part["reference"] == "rfnd_1"
    assert provider.refunds == [("pay_1", 10000, "Duplicate charge")]
    rest = data(send(admin, "POST", f"/payments/{pay.id}/refund", {"reason": "Customer asked for the rest"}))
    assert rest["status"] == "refunded" and rest["refunded_cents"] == 49900
    too_much = send(admin, "POST", f"/payments/{pay.id}/refund", {"amount_cents": 1, "reason": "Again"})
    assert too_much.status_code == 409  # fully refunded payments cannot be refunded again
    assert db.scalars(select(AdminAction).where(AdminAction.action == "payment.refund")).all().__len__() == 2
    assert db.scalar(select(Notification).where(Notification.user_id == alice.user.id, Notification.title == "A refund was issued"))
    overview = data(get(admin, "/analytics"))
    assert sum(overview["revenue_30d_cents"].values()) == 0  # refunded money is not revenue
    ledger = db.scalars(
        select(FinanceLedgerEntry).where(FinanceLedgerEntry.source_type == "refund", FinanceLedgerEntry.source_id == str(pay.id))
        .order_by(FinanceLedgerEntry.posted_at)
    ).all()
    assert len(ledger) == 2
    assert ledger[0].debit_account == "revenue" and ledger[0].credit_account == "cash"
    assert ledger[0].amount_cents == 10000
    assert ledger[1].amount_cents == 39900


def test_refund_can_be_recorded_when_the_provider_cannot_do_it(admin, alice, db):
    pay = _payment(db, alice)
    refused = send(admin, "POST", f"/payments/{pay.id}/refund", {"amount_cents": 100, "reason": "Goodwill"})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "REFUND_PROVIDER_MISMATCH"
    recorded = data(send(admin, "POST", f"/payments/{pay.id}/refund", {"amount_cents": 100, "reason": "Refunded in the dashboard", "record_only": True}))
    assert recorded["refunded_cents"] == 100
    assert send(admin, "POST", f"/payments/{pay.id}/refund", {"amount_cents": 100}).status_code == 422  # a reason is required


def test_a_removed_job_leaves_the_listed_catalogue_and_can_come_back(admin, db):
    job = _job(db, title="Data Engineer", company="Acme Labs")
    db.commit()
    assert data(get(admin, "/jobs"))["total"] == 1
    send(admin, "POST", f"/jobs/{job.id}/remove", {"reason": "Spam posting"})
    assert data(get(admin, "/jobs"))["total"] == 0
    assert data(get(admin, "/jobs", listing="closed"))["total"] == 1
    send(admin, "POST", f"/jobs/{job.id}/restore", {})
    assert data(get(admin, "/jobs"))["total"] == 1
    assert [a.action for a in db.scalars(select(AdminAction).order_by(AdminAction.created_at)).all()] == ["job.remove", "job.restore"]


def test_exports_are_csv_and_cannot_run_as_formulas(admin, db):
    _job(db, title="=HYPERLINK(\"http://evil\")", company="Acme Labs")
    db.commit()
    resp = admin.get("/api/admin/export/jobs")
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/csv")
    assert "attachment" in resp.headers["content-disposition"]
    lines = resp.text.splitlines()
    assert lines[0].startswith("id,title,company") and "'=HYPERLINK" in lines[1]
    companies = admin.get("/api/admin/export/companies")
    assert companies.status_code == 200 and "Acme Labs" in companies.text


def test_company_can_be_edited_and_merged_into_another_spelling(admin, alice, db):
    _job(db, title="Dev", company="Acme Labs Pvt Ltd")
    _job(db, title="Analyst", company="Acme Labs")
    directory.record_details(db, "Acme Labs Pvt Ltd", location="Pune")
    db.add(SearchConfig(user_id=alice.user.id, companies=["Acme Labs Pvt Ltd", "Acme Labs"]))
    db.commit()
    edited = data(send(admin, "PUT", "/companies/detail?name=Acme%20Labs", {"website": "https://acme.example", "industry": "Software"}))
    assert edited["website"] == "https://acme.example"
    assert send(admin, "PUT", "/companies/detail?name=Acme%20Labs", {"website": "acme.example"}).status_code == 422
    out = data(send(admin, "POST", "/companies/merge", {"source": "Acme Labs Pvt Ltd", "target": "Acme Labs"}))
    assert out["jobs_moved"] == 1 and out["search_filters_updated"] == 1
    assert {j.company for j in db.scalars(select(Job)).all()} == {"Acme Labs"}
    assert db.scalar(select(SearchConfig)).companies == ["Acme Labs"]
    assert directory.get_profile(db, "Acme Labs Pvt Ltd") is None
    assert directory.get_profile(db, "Acme Labs").location == "Pune"  # blanks are filled from the merged profile
    assert send(admin, "POST", "/companies/merge", {"source": "acme labs", "target": "Acme Labs"}).status_code == 422


def test_entitlements_can_be_granted_listed_and_revoked(admin, alice, db):
    granted = data(send(admin, "POST", "/entitlements", {"user_id": str(alice.user.id), "sku": "interview-pack", "note": "Pilot"}))
    assert granted["status"] == "active" and granted["user_email"] == "alice@example.com"
    assert data(get(admin, "/entitlements", q="interview"))["total"] == 1
    revoked = data(send(admin, "POST", f"/entitlements/{granted['id']}/revoke", {"reason": "Pilot ended"}))
    assert revoked["status"] == "revoked"
    assert data(get(admin, "/entitlements", status="active"))["total"] == 0
    assert db.scalar(select(Entitlement)).status.value == "revoked"
    assert send(admin, "POST", "/entitlements", {"user_id": str(alice.user.id), "sku": "x", "ends_at": "2020-01-01T00:00:00Z"}).status_code == 422
    assert send(alice, "POST", "/entitlements", {"user_id": str(alice.user.id), "sku": "x"}).status_code == 403
