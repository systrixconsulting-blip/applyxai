"""
Default plan catalogue. Billing seeds these into `plans` (`python -m backend.app.cli seed-plans`
or `sync-plans`). Prices are in paise (INR × 100). Every sold package is unlimited usage with
18% GST at payment and (for campus students) 10% advance on upload, balance on placement.
"""

FREE_PLAN = "free"

# "resumes" is the number of resumes a user may create per calendar month (uploads, style copies, and
# AI-tailored versions made on the website). Desktop auto-apply copies are not counted.
RESUMES_UNLIMITED = 999_999
MOCK_INTERVIEWS_UNLIMITED = 999_999
APPLICATIONS_UNLIMITED = 999_999
LIVE_INTERVIEWS_UNLIMITED = 999_999

PLAN_LIMIT_KEYS = (
    "applications_per_month",
    "resumes",
    "mock_interviews_per_month",
    "live_interviews",
    "seats",
    "white_label",
    "white_label_setup_cents",
    "gst_percent",
    "advance_percent",
)

# Not listed on /api/plans and not available via self-service checkout (admin grants only).
INTERNAL_PLAN_CODES: frozenset[str] = frozenset({"unlimited", FREE_PLAN})

# Shared commercial terms for every sold package.
GST_PERCENT = 18
ADVANCE_PERCENT = 10

_UNLIMITED_LIMITS = {
    "applications_per_month": APPLICATIONS_UNLIMITED,
    "resumes": RESUMES_UNLIMITED,
    "mock_interviews_per_month": MOCK_INTERVIEWS_UNLIMITED,
    "live_interviews": LIVE_INTERVIEWS_UNLIMITED,
    "gst_percent": GST_PERCENT,
    "advance_percent": ADVANCE_PERCENT,
}


def is_public_checkout_plan(code: str) -> bool:
    return code not in INTERNAL_PLAN_CODES


def _personal(name: str, rupees: int) -> dict:
    return {
        "name": name,
        "kind": "personal",
        **_UNLIMITED_LIMITS,
        "price_cents": rupees * 100,
    }


def _institute(name: str, rupees: int) -> dict:
    return {
        "name": name,
        "kind": "institute",
        **_UNLIMITED_LIMITS,
        "seats": 1,
        "price_cents": rupees * 100,
        "white_label": True,
        "white_label_setup_cents": 0,
    }


# Five standard packages — same prices for candidates and institutes.
PLAN_LIMITS: dict[str, dict] = {
    # Fallback when nobody has bought a package (not sold on the pricing page).
    # One library resume supports onboarding/profile intake; paid packages unlock applications.
    FREE_PLAN: {
        "name": "Free",
        "kind": "personal",
        "applications_per_month": 0,
        "resumes": 1,
        "mock_interviews_per_month": 0,
        "live_interviews": 0,
        "gst_percent": GST_PERCENT,
        "advance_percent": ADVANCE_PERCENT,
        "price_cents": 0,
    },
    # Admin grant only.
    "unlimited": {
        "name": "Unlimited",
        "kind": "personal",
        **_UNLIMITED_LIMITS,
        "price_cents": 0,
    },
    # Candidate packages
    "non_it_fresher": _personal("Non-IT Fresher", 50_000),
    "non_it_experienced": _personal("Non-IT Experienced", 100_000),
    "it_fresher": _personal("IT Fresher", 10_000),
    "it_below_5": _personal("IT Below 5 Years EXP", 150_000),
    "it_above_5": _personal("IT Above 5 Years EXP", 200_000),
    # Institute packages (same fees; charged per student with 10% advance on upload)
    "campus_non_it_fresher": _institute("Non-IT Fresher", 50_000),
    "campus_non_it_experienced": _institute("Non-IT Experienced", 100_000),
    "campus_it_fresher": _institute("IT Fresher", 10_000),
    "campus_it_below_5": _institute("IT Below 5 Years EXP", 150_000),
    "campus_it_above_5": _institute("IT Above 5 Years EXP", 200_000),
}

# Codes that used to be sold and should be turned off when syncing.
OBSOLETE_PLAN_CODES: frozenset[str] = frozenset({
    "starter", "pro", "premium", "campus", "campus_pro",
})
