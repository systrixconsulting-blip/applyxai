from backend.app.core.plans import (
    APPLICATIONS_UNLIMITED,
    ADVANCE_PERCENT,
    GST_PERCENT,
    LIVE_INTERVIEWS_UNLIMITED,
    MOCK_INTERVIEWS_UNLIMITED,
    PLAN_LIMITS,
    RESUMES_UNLIMITED,
    is_public_checkout_plan,
)
from backend.app.models import Plan


def test_plans_are_public_and_default_to_the_catalogue(api):
    resp = api.get("/api/plans")
    assert resp.status_code == 200
    plans = resp.json()["data"]["plans"]
    expected = [
        c for c, p in PLAN_LIMITS.items()
        if p.get("kind", "personal") == "personal" and is_public_checkout_plan(c)
    ]
    assert [p["code"] for p in plans] == expected
    assert "unlimited" not in {p["code"] for p in plans}
    assert "free" not in {p["code"] for p in plans}
    first = plans[0]
    assert first["code"] == "non_it_fresher"
    assert first["price_cents"] == 50_000 * 100
    assert first["limits"] == {
        "applications_per_month": APPLICATIONS_UNLIMITED,
        "applications_unlimited": True,
        "mock_interviews_per_month": MOCK_INTERVIEWS_UNLIMITED,
        "mock_interviews_unlimited": True,
        "resumes": RESUMES_UNLIMITED,
        "resumes_unlimited": True,
        "live_interviews": LIVE_INTERVIEWS_UNLIMITED,
        "live_interviews_unlimited": True,
        "gst_percent": GST_PERCENT,
        "advance_percent": ADVANCE_PERCENT,
    }


def test_plans_table_overrides_defaults(api, db):
    db.add_all([
        Plan(
            code="it_fresher",
            name="IT Fresher",
            price_cents=12_000_00,
            limits={"applications_per_month": APPLICATIONS_UNLIMITED},
            sort_order=2,
            is_active=True,
        ),
        Plan(code="free", name="Free", price_cents=0, sort_order=1, is_active=True),
        Plan(code="legacy", name="Legacy", price_cents=1, is_active=False),
        Plan(code="unlimited", name="Unlimited", price_cents=0, sort_order=99, is_active=True),
    ])
    db.commit()
    plans = api.get("/api/plans").json()["data"]["plans"]
    by_code = {p["code"]: p for p in plans}
    assert "unlimited" not in by_code and "free" not in by_code and "legacy" not in by_code
    assert by_code["it_fresher"]["price_cents"] == 12_000_00
    assert by_code["it_fresher"]["limits"]["applications_unlimited"] is True
    assert by_code["it_fresher"]["limits"]["gst_percent"] == GST_PERCENT
