"""Stacked Campus OS module catalogues and default tier caps."""

from __future__ import annotations

# Public module keys used in session payloads and require_module().
MODULE_CORE = "core"
MODULE_PLACEMENT = "placement"
MODULE_WHITE_LABEL_SITE = "white_label_site"
MODULE_COURSES = "courses"
MODULE_TRAINERS = "trainers"
MODULE_LIVE_CLASSES = "live_classes"
MODULE_ZOOM = "zoom"
MODULE_REGISTRATION = "registration"
MODULE_BATCHES = "batches"
MODULE_ATTENDANCE = "attendance"
MODULE_ASSESSMENTS = "assessments"
MODULE_CERTIFICATES = "certificates"
MODULE_BLOG = "blog"
MODULE_LEGAL_PAGES = "legal_pages"
MODULE_SOCIAL = "social"
MODULE_ENQUIRY_CRM = "enquiry_crm"
MODULE_WHATSAPP = "whatsapp"
MODULE_REFERRALS = "referrals"
MODULE_EVENTS = "events"
MODULE_ANALYTICS = "analytics"
MODULE_AI_SITE = "ai_site"
MODULE_PAYMENTS_BYOK = "payments_byok"
MODULE_FEE_PLANS = "fee_plans"
MODULE_FEE_REMINDERS = "fee_reminders"
MODULE_LOCATIONS = "locations"
MODULE_RBAC = "rbac"
MODULE_DOCUMENT_VAULT = "document_vault"
MODULE_PARENT_PORTAL = "parent_portal"
MODULE_AUDIT_EXPORT = "audit_export"

MODULES_FREE: frozenset[str] = frozenset({
    MODULE_CORE,
    MODULE_PLACEMENT,
    MODULE_WHITE_LABEL_SITE,
})

MODULES_LEARNING: frozenset[str] = MODULES_FREE | frozenset({
    MODULE_COURSES,
    MODULE_TRAINERS,
    MODULE_LIVE_CLASSES,
    MODULE_ZOOM,
    MODULE_REGISTRATION,
    MODULE_BATCHES,
    MODULE_ATTENDANCE,
    MODULE_ASSESSMENTS,
    MODULE_CERTIFICATES,
    MODULE_BLOG,
    MODULE_LEGAL_PAGES,
})

MODULES_GROWTH: frozenset[str] = MODULES_LEARNING | frozenset({
    MODULE_SOCIAL,
    MODULE_ENQUIRY_CRM,
    MODULE_WHATSAPP,
    MODULE_REFERRALS,
    MODULE_EVENTS,
    MODULE_ANALYTICS,
    MODULE_AI_SITE,
})

MODULES_COMMERCE: frozenset[str] = MODULES_GROWTH | frozenset({
    MODULE_PAYMENTS_BYOK,
    MODULE_FEE_PLANS,
    MODULE_FEE_REMINDERS,
    MODULE_LOCATIONS,
    MODULE_RBAC,
    MODULE_DOCUMENT_VAULT,
    MODULE_PARENT_PORTAL,
    MODULE_AUDIT_EXPORT,
})

TIER_FREE = "free"
TIER_LEARNING = "learning"
TIER_GROWTH = "growth"
TIER_COMMERCE = "commerce"

CAMPUS_SAAS_CODES: frozenset[str] = frozenset({
    "campus_free",
    "campus_learning",
    "campus_growth",
    "campus_commerce",
})

TIER_RANK = {
    TIER_FREE: 0,
    TIER_LEARNING: 1,
    TIER_GROWTH: 2,
    TIER_COMMERCE: 3,
}

MODULES_BY_TIER: dict[str, frozenset[str]] = {
    TIER_FREE: MODULES_FREE,
    TIER_LEARNING: MODULES_LEARNING,
    TIER_GROWTH: MODULES_GROWTH,
    TIER_COMMERCE: MODULES_COMMERCE,
}

# Default yearly prices in rupees (admin can edit via Plans UI / DB).
SAAS_YEARLY_RUPEES = {
    "campus_free": 0,
    "campus_learning": 49_900,
    "campus_growth": 99_900,
    "campus_commerce": 1_49_900,
}


def caps_for_tier(tier: str) -> dict:
    table = {
        TIER_FREE: dict(
            locations_max=1, staff_seats_max=2, courses_max=0, tests_max=0,
            certs_per_year_max=0, blog_posts_max=0, social_accounts_max=0,
            social_posts_per_month_max=0, ai_gens_per_month_max=0, storage_mb_max=1024,
        ),
        TIER_LEARNING: dict(
            locations_max=1, staff_seats_max=10, courses_max=50, tests_max=100,
            certs_per_year_max=5000, blog_posts_max=100, social_accounts_max=0,
            social_posts_per_month_max=0, ai_gens_per_month_max=100, storage_mb_max=10 * 1024,
        ),
        TIER_GROWTH: dict(
            locations_max=1, staff_seats_max=25, courses_max=50, tests_max=100,
            certs_per_year_max=5000, blog_posts_max=500, social_accounts_max=6,
            social_posts_per_month_max=120, ai_gens_per_month_max=500, storage_mb_max=25 * 1024,
        ),
        TIER_COMMERCE: dict(
            locations_max=20, staff_seats_max=100, courses_max=200, tests_max=500,
            certs_per_year_max=50_000, blog_posts_max=2000, social_accounts_max=6,
            social_posts_per_month_max=120, ai_gens_per_month_max=2000, storage_mb_max=100 * 1024,
        ),
    }
    return dict(table.get(tier, table[TIER_FREE]))


def modules_dict(modules: set[str] | frozenset[str]) -> dict[str, bool]:
    all_keys = sorted(MODULES_COMMERCE)
    return {key: key in modules for key in all_keys}


def tier_from_plan_code(code: str | None) -> str:
    mapping = {
        "campus_free": TIER_FREE,
        "campus_learning": TIER_LEARNING,
        "campus_growth": TIER_GROWTH,
        "campus_commerce": TIER_COMMERCE,
    }
    return mapping.get(str(code or ""), TIER_FREE)


def is_campus_saas_plan(code: str | None) -> bool:
    return str(code or "") in CAMPUS_SAAS_CODES
