"""Owned public-web company profiler (no Firecrawl)."""

from __future__ import annotations

import pytest

from backend.app.core.errors import AppError
from backend.app.services import admin_service, company_directory_service as directory
from backend.app.services import company_web_profiler as profiler


def test_enrich_requires_website(db):
    directory.get_or_create_profile(db, "No Site Co")
    db.commit()
    with pytest.raises(AppError) as raised:
        admin_service.enrich_company_directory(db, "No Site Co")
    assert raised.value.code == "WEBSITE_REQUIRED"


def test_stale_firecrawl_credit_error_is_cleared(db):
    profile = directory.get_or_create_profile(db, "Old Firecrawl Co")
    profile.status = "failed"
    profile.error_message = (
        "Insufficient credits to perform this request: it can use up to 5 credits and your team has 0 left, "
        "with plan credits resetting at 2026-12-19T20:05:38.532Z. For more credits, you can upgrade your plan "
        "at https://www.firecrawl.dev/pricing"
    )
    db.commit()
    snap = directory.profiling_snapshot(profile)
    assert snap["status"] == "idle"
    assert snap["error"] == ""
    assert profile.status == "idle"
    assert profile.error_message == ""


def test_enrich_accepts_website_override_and_clears_stale_error(db, monkeypatch):
    profile = directory.get_or_create_profile(db, "ACME Laboratories Ltd")
    profile.status = "failed"
    profile.error_message = "Insufficient credits to perform this request via firecrawl.dev"
    profile.website = ""
    db.commit()

    scheduled: dict = {}
    monkeypatch.setattr(
        directory,
        "schedule_enrichment",
        lambda name, force=False: scheduled.update(name=name, force=force),
    )

    out = admin_service.enrich_company_directory(
        db, "ACME Laboratories Ltd", website="https://www.acmeglobal.com/"
    )
    refreshed = directory.get_profile(db, "ACME Laboratories Ltd")
    assert refreshed is not None
    assert refreshed.website == "https://www.acmeglobal.com/"
    assert refreshed.error_message == ""
    assert scheduled.get("name") == "ACME Laboratories Ltd"
    assert scheduled.get("force") is True
    assert out["website"] == "https://www.acmeglobal.com/"


def test_update_company_syncs_key_when_display_name_changes(db):
    from backend.app.models import CompanyDirectoryProfile, User
    from backend.app.services import admin_ops_service

    drifted = directory.get_or_create_profile(db, "Acme Labs Pvt Ltd")
    drifted.company_name = "ACME Laboratories Ltd"
    db.flush()

    collision = CompanyDirectoryProfile(
        company_key="acme laboratories ltd",
        company_name="ACME Laboratories Ltd",
        status="failed",
        website="",
        error_message="Insufficient credits firecrawl.dev",
    )
    db.add(collision)
    admin = User(email="ops-admin@example.com", password_hash="x", is_admin=True, is_verified=True)
    db.add(admin)
    db.commit()

    out = admin_ops_service.update_company(
        db,
        admin,
        "Acme Labs Pvt Ltd",
        company_name="ACME Laboratories Ltd",
        website="https://www.acmeglobal.com/",
    )
    db.commit()
    assert out["website"] == "https://www.acmeglobal.com/"
    kept = directory.get_profile(db, "ACME Laboratories Ltd")
    assert kept is not None
    assert kept.company_key == "acme laboratories ltd"
    assert kept.website == "https://www.acmeglobal.com/"
    assert directory.get_profile(db, "Acme Labs Pvt Ltd") is None


def test_enrich_profile_uses_web_profiler_not_firecrawl(db, monkeypatch):
    directory.record_details(
        db, "Acme Labs Pvt Ltd", website="https://acme.example", location="", schedule_followups=False,
    )
    db.commit()

    calls = {"firecrawl": 0}

    def boom(*_a, **_k):
        calls["firecrawl"] += 1
        raise AssertionError("Firecrawl must not be called")

    monkeypatch.setattr("backend.app.services.firecrawl_client.search_web", boom)
    monkeypatch.setattr("backend.app.services.firecrawl_client.scrape_url", boom)

    fake = profiler.ProfilerResult(
        pages=[
            profiler.PageDoc(
                url="https://acme.example/about",
                title="About Acme",
                text="Acme Labs Pvt Ltd is a software company. Contact hiring@acme.example or +91 98765 43210.",
                kind="website",
            ),
            profiler.PageDoc(
                url="https://acme.example/careers",
                title="Careers",
                text="Join our team. Email careers@acme.example",
                kind="website",
            ),
        ],
        contacts=[
            {
                "name": "",
                "email": "hiring@acme.example",
                "phone": "+91 98765 43210",
                "role": "",
                "link": "",
                "sources": [{"url": "https://acme.example/about", "title": "About Acme"}],
            }
        ],
        source_pages=[
            {"url": "https://acme.example/about", "title": "About Acme"},
            {"url": "https://acme.example/careers", "title": "Careers"},
        ],
        job_links=[{"url": "https://acme.example/careers", "title": "Careers", "source_url": "https://acme.example/careers"}],
        warnings=["Google blocked or challenged the search; continuing with website pages."],
        website="https://acme.example",
        about="Acme Labs Pvt Ltd is a software company.",
        location="Bengaluru",
        logo_url="https://cdn.acme.example/brand/logo.png",
    )
    monkeypatch.setattr(profiler, "run", lambda company, website: fake)
    monkeypatch.setattr(
        "backend.app.services.company_intelligence.extract_intelligence",
        lambda db, company, pages: {
            "basic": {"website": "https://acme.example", "description": "Acme Labs", "industry": "Software", "headquarters": "Bengaluru"},
            "locations": {},
            "careers": {"careers_page_url": "https://acme.example/careers"},
            "ats": {},
            "coverage": {"filled": 4, "total": 10},
            "collected_at": "2026-12-10T00:00:00+00:00",
        },
    )

    # Prefill a Google favicon placeholder — profiling should upgrade it to the crawled brand logo.
    profile = directory.get_profile(db, "Acme Labs Pvt Ltd")
    assert profile is not None
    profile.logo_url = "https://www.google.com/s2/favicons?domain=acme.example&sz=128"
    db.commit()

    out = directory.enrich_profile(db, "Acme Labs Pvt Ltd")
    db.commit()
    assert calls["firecrawl"] == 0
    assert out.status == "ready"
    assert out.website == "https://acme.example"
    assert out.logo_url == "https://cdn.acme.example/brand/logo.png"
    assert (out.intelligence or {}).get("basic", {}).get("logo_url") == "https://cdn.acme.example/brand/logo.png"
    assert any("hiring@acme.example" == (c.get("email") or "") for c in (out.contacts or []))
    assert len(out.source_pages or []) >= 1
    assert "Google blocked" in (out.error_message or "")


def test_extract_logo_url_prefers_og_image_and_logo_img():
    html = """
    <html><head>
      <meta property="og:image" content="/assets/og-logo.png" />
      <link rel="icon" href="/favicon.ico" sizes="16x16" />
      <link rel="apple-touch-icon" href="/apple-touch-icon.png" sizes="180x180" />
    </head><body>
      <img class="site-logo" src="https://cdn.acme.example/img/logo.svg" alt="Acme logo" />
    </body></html>
    """
    logo = profiler.extract_logo_url("https://acme.example/", html)
    assert logo.endswith("/assets/og-logo.png") or "cdn.acme.example/img/logo.svg" in logo
    assert "favicon.ico" not in logo


def test_profiler_soft_fails_google_still_returns_site_pages(monkeypatch):
    monkeypatch.setattr(profiler, "assert_url_safe_for_fetch", lambda url, **k: None)
    monkeypatch.setattr(profiler, "is_url_safe_for_fetch", lambda url, **k: True)
    monkeypatch.setattr(profiler, "_open_browser", lambda: None)
    monkeypatch.setattr(
        profiler,
        "crawl_website",
        lambda website, browser=None, warnings=None: [
            profiler.PageDoc(
                url="https://acme.test/about",
                title="About",
                text="Acme Labs is a staffing company headquartered in Bengaluru, India. Contact team@acme.test for hiring.",
                kind="website",
                links=[
                    "https://www.linkedin.com/company/acme-labs",
                    "https://www.facebook.com/acmelabs",
                    "https://x.com/acmelabs",
                ],
            )
        ],
    )
    monkeypatch.setattr(
        profiler,
        "discover_google_urls",
        lambda company, website, browser=None, warnings=None: (
            warnings.append("Google blocked or challenged the search; continuing with website pages.")
            if warnings is not None
            else None,
            [],
        )[1],
    )
    monkeypatch.setattr(profiler, "fetch_external_pages", lambda *a, **k: [])

    result = profiler.run("Acme Labs", "https://acme.test")
    assert result.pages
    assert any("Google blocked" in w for w in result.warnings)
    assert any("team@acme.test" in p.text for p in result.pages)
    assert result.social.get("linkedin", "").endswith("/company/acme-labs")
    assert result.social.get("facebook")
    assert result.social.get("twitter")
    assert "Bengaluru" in (result.location or "")
    assert result.industry


def test_heuristic_intelligence_fills_social_and_core_fields():
    from backend.app.services import company_intelligence as intel

    data = intel.heuristic_intelligence(
        company="ACME Laboratories Ltd",
        website="https://www.acmeglobal.com/",
        about="ACME is a global staffing firm.",
        location="Bengaluru, India",
        industry="Staffing / Recruiting",
        social={
            "linkedin": "https://www.linkedin.com/company/acme",
            "facebook": "https://www.facebook.com/acme",
        },
        job_links=[{"url": "https://www.acmeglobal.com/careers", "title": "Careers"}],
    )
    assert data["basic"]["website"] == "https://www.acmeglobal.com/"
    assert data["basic"]["industry"] == "Staffing / Recruiting"
    assert data["basic"]["headquarters"] == "Bengaluru, India"
    assert data["social"]["linkedin"].endswith("/company/acme")
    assert data["social"]["facebook"]
    assert data["careers"]["careers_page_url"].endswith("/careers")
    assert data["coverage"]["filled"] >= 5
