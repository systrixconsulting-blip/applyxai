"""Campus OS completion helpers: modules stack, PDF bytes, enquiry stages, fee purpose."""

import pytest

from backend.app.core.campus_modules import (
    MODULES_COMMERCE,
    MODULES_FREE,
    MODULES_GROWTH,
    MODULES_LEARNING,
)
from backend.app.core.errors import AppError
from backend.app.services.campus_complete_service import ENQUIRY_STAGES, _images_to_pdf
from backend.app.services import campus_os_service as campus
from PIL import Image


class _FakeInstitute:
    def __init__(self, settings=None):
        self.settings = settings or {}
        self.name = "Test Institute"


def test_tier_modules_are_stacked():
    assert MODULES_FREE <= MODULES_LEARNING <= MODULES_GROWTH <= MODULES_COMMERCE
    assert "payments_byok" in MODULES_COMMERCE
    assert "social" in MODULES_GROWTH
    assert "certificates" in MODULES_LEARNING


def test_enquiry_stages_cover_crm():
    assert "new" in ENQUIRY_STAGES
    assert "enrolled" in ENQUIRY_STAGES
    assert "lost" in ENQUIRY_STAGES


def test_certificate_pdf_bytes_header():
    img = Image.new("RGB", (1200, 850), (255, 255, 255))
    pdf = _images_to_pdf([img])
    assert pdf.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf[-32:]


def test_institute_ai_requires_byok_key():
    out = campus.institute_ai_out(_FakeInstitute())
    assert out["api_key_configured"] is False
    with pytest.raises(AppError) as exc:
        campus.require_institute_ai_cfg(_FakeInstitute())
    assert exc.value.code == "AI_DISABLED"


def test_ai_site_history_append_and_status():
    from backend.app.services import campus_complete_service as complete

    inst = _FakeInstitute({"site_headline": "Old", "frontend_theme": "ocean"})
    status = complete.ai_site_status(inst)
    assert status["current"]["site_headline"] == "Old"
    assert status["history"] == []

    settings = dict(inst.settings)
    history = complete._append_ai_site_history(
        settings,
        brief="Placements focused",
        applied={"site_headline": "New", "site_tagline": "Learn", "site_seo_title": "New", "frontend_theme": "forest"},
        source="ai",
    )
    assert len(history) == 1
    assert history[0]["brief"] == "Placements focused"
    assert history[0]["applied"]["site_headline"] == "New"
