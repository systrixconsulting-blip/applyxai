"""Campus OS stacked tiers resolve Free without SaaS sub; modules expand with tier."""

from backend.app.core.campus_modules import MODULES_FREE, MODULES_LEARNING, TIER_FREE, TIER_LEARNING
from backend.app.services.campus_entitlements_service import modules_dict
from backend.app.core.campus_modules import modules_dict as md


def test_modules_dict_free_subset():
    d = md(MODULES_FREE)
    assert d["core"] is True
    assert d["courses"] is False
    assert d["social"] is False
    assert d["payments_byok"] is False


def test_learning_includes_free():
    assert MODULES_FREE <= MODULES_LEARNING
    assert "certificates" in MODULES_LEARNING
    assert TIER_FREE == "free"
    assert TIER_LEARNING == "learning"
    assert modules_dict is md
