"""Institute student advance checkout: pay online before roster activation."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.core.security import hash_password
from backend.app.models import (
    AssignmentStatus,
    Institute,
    InstituteAssignment,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    InstituteStudentOrder,
    User,
)
from backend.app.services import institute_service
from backend.app.services.payments.base import RemotePaymentLink
from backend.tests.conftest import PASSWORD, csrf_headers


def _campus(db):
    user = User(email="dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=InstituteMemberRole.ADMIN, status="active"))
    db.commit()
    return user, institute


class PaidNullProvider:
    name = "null"

    def create_payment_link(self, **kwargs):
        assert kwargs["purpose"] == "campus_student_advance"
        assert kwargs["amount_cents"] == 590_000  # 10% of 50k + 18% GST
        return RemotePaymentLink(id="null_paid_1", url="", status="paid")


class PendingLinkProvider:
    name = "razorpay"

    def create_payment_link(self, **kwargs):
        self.kwargs = kwargs
        return RemotePaymentLink(id="plink_1", url="https://rzp.io/l/test", status="created")


def test_checkout_requires_fee_category(db):
    dean, institute = _campus(db)
    try:
        institute_service.start_student_checkout(
            db, institute, dean, PaidNullProvider(),
            email="asha@example.com", name="Asha", phone="9876543210", details={},
        )
        assert False, "expected AppError"
    except Exception as exc:
        assert getattr(exc, "code", None) == "INVALID_DETAILS" or "student type" in str(exc).lower()


def test_null_provider_checkout_fulfills_immediately(db):
    dean, institute = _campus(db)
    result = institute_service.start_student_checkout(
        db, institute, dean, PaidNullProvider(),
        email="asha@example.com", name="Asha Kulkarni", phone="9876543210",
        password="Harbor#Asha2026",
        details={"fee_category": "non_it_fresher", "course": "BCA"},
    )
    db.commit()
    assert result["already_paid"] is True
    assert result["amount_cents"] == 590_000
    assert result["order"]["status"] == "paid"
    assert result["order"]["assignment_id"]

    assignment = db.get(InstituteAssignment, uuid.UUID(result["order"]["assignment_id"]))
    assert assignment is not None
    assert assignment.status == AssignmentStatus.ACTIVE
    assert assignment.candidate_email == "asha@example.com"
    assert assignment.details.get("fee_category") == "non_it_fresher"

    order = db.get(InstituteStudentOrder, uuid.UUID(result["order"]["id"]))
    assert order is not None
    assert order.draft_password == ""
    assert order.advance_cents == 590_000


def test_pending_link_does_not_create_assignment_until_fulfill(db):
    dean, institute = _campus(db)
    provider = PendingLinkProvider()
    result = institute_service.start_student_checkout(
        db, institute, dean, provider,
        email="sam@example.com", name="Sam", phone="9876543210",
        details={"fee_category": "non_it_fresher"},
    )
    db.commit()
    assert result["already_paid"] is False
    assert result["payment_url"] == "https://rzp.io/l/test"
    assert result["order"]["status"] == "pending"
    assert result["order"]["assignment_id"] is None
    assert db.scalar(select(InstituteAssignment).where(
        InstituteAssignment.institute_id == institute.id,
        InstituteAssignment.candidate_email == "sam@example.com",
    )) is None

    ok = institute_service.fulfill_student_order(db, result["order"]["id"], payment_id="pay_abc")
    db.commit()
    assert ok is True
    order = db.get(InstituteStudentOrder, uuid.UUID(result["order"]["id"]))
    assert order.status == "paid"
    assert order.assignment_id is not None
    # Idempotent
    assert institute_service.fulfill_student_order(db, result["order"]["id"], payment_id="pay_abc") is True


def test_checkout_endpoint_with_null_provider(app, db):
    dean, _institute = _campus(db)
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": dean.email, "password": PASSWORD}).status_code == 200
    response = client.post("/api/institute/students/checkout", headers=csrf_headers(client), json={
        "name": "Riley", "phone": "9876543211", "email": "riley@example.com",
        "details": {"fee_category": "it_fresher"},
    })
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["already_paid"] is True
    assert data["order"]["status"] == "paid"
    assert data["amount_cents"] == 118_000  # 10% of it_fresher 10k INR + 18% GST

    status = client.get(f"/api/institute/students/orders/{data['order']['id']}")
    assert status.status_code == 200
    assert status.json()["data"]["status"] == "paid"


class BalancePaidProvider:
    name = "null"

    def create_payment_link(self, **kwargs):
        assert kwargs["purpose"] == "campus_student_balance"
        return RemotePaymentLink(id="null_bal_1", url="", status="paid")


def test_advance_does_not_complete_fee_and_balance_checkout_works(db):
    dean, institute = _campus(db)
    adv = institute_service.start_student_checkout(
        db, institute, dean, PaidNullProvider(),
        email="final@example.com", name="Final Fee", phone="9876543210",
        details={"fee_category": "non_it_fresher"},
    )
    db.commit()
    assignment = db.get(InstituteAssignment, uuid.UUID(adv["order"]["assignment_id"]))
    assert assignment is not None
    assert assignment.details.get("placement_advance_paid") is True
    assert not assignment.details.get("placement_fee_complete")
    out = institute_service.assignment_out(assignment, db)
    assert out["placement_advance_paid"] is True
    assert out["placement_fee_complete"] is False
    assert out["balance_due_cents"] > 0

    bal = institute_service.start_balance_checkout(
        db, institute, dean, BalancePaidProvider(), assignment.id,
    )
    db.commit()
    assert bal["already_paid"] is True
    assert bal["order"]["kind"] == "balance"
    db.refresh(assignment)
    assert assignment.details.get("placement_fee_complete") is True
    out2 = institute_service.assignment_out(assignment, db)
    assert out2["placement_fee_complete"] is True
    assert out2["balance_due_cents"] == 0


def test_balance_checkout_rejected_for_training(db):
    dean, institute = _campus(db)
    assignment = InstituteAssignment(
        institute_id=institute.id,
        candidate_email="train@example.com",
        status=AssignmentStatus.ACTIVE,
        details={"enrollment_track": "training"},
    )
    db.add(assignment)
    db.commit()
    try:
        institute_service.start_balance_checkout(
            db, institute, dean, BalancePaidProvider(), assignment.id,
        )
        assert False, "expected AppError"
    except Exception as exc:
        assert getattr(exc, "code", None) == "NOT_PLACEMENT"
