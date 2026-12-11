"""Google Maps company scrape API + runner (mocked own crawl)."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.models import User
from backend.app.models.company_directory import CompanyDirectoryProfile, CompanyMapsScrapeJob
from backend.app.services import company_maps_scrape_service as scrape
from backend.tests.conftest import csrf_headers


@pytest.fixture
def admin(app, db, make_user):
    client = make_user("maps-scrape-admin@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "maps-scrape-admin@example.com"))
    user.is_admin = True
    db.commit()
    return client


def post(client, path, body=None):
    return client.post(f"/api/admin/companies{path}", json=body or {}, headers=csrf_headers(client))


def get(client, path):
    return client.get(f"/api/admin/companies{path}", headers=csrf_headers(client))


@patch("backend.app.services.company_maps_scrape_service.dispatch_job")
def test_maps_scrape_no_firecrawl_required(mock_dispatch, admin):
    mock_dispatch.side_effect = lambda db_, job: job
    resp = post(
        admin,
        "/maps-scrape-jobs",
        {
            "industry": "IT services",
            "city": "Bangalore",
            "country": "India",
            "limit": 100,
            "public_listing_attestation": True,
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "queued"
    mock_dispatch.assert_called_once()


def test_maps_scrape_requires_attestation(admin):
    resp = post(
        admin,
        "/maps-scrape-jobs",
        {
            "industry": "IT services",
            "city": "Bangalore",
            "country": "India",
            "limit": 100,
            "public_listing_attestation": False,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ATTESTATION_REQUIRED"


@pytest.mark.parametrize(
    "body,msg",
    [
        ({"industry": "", "city": "Bangalore", "country": "India", "limit": 100, "public_listing_attestation": True}, "Industry"),
        ({"industry": "IT", "city": "", "country": "India", "limit": 100, "public_listing_attestation": True}, "City"),
        ({"industry": "IT", "city": "Bangalore", "country": "", "limit": 100, "public_listing_attestation": True}, "Country"),
        ({"industry": "IT", "city": "Bangalore", "country": "India", "limit": 50, "public_listing_attestation": True}, "Limit"),
    ],
)
def test_maps_scrape_validation(admin, body, msg):
    resp = post(admin, "/maps-scrape-jobs", body)
    assert resp.status_code == 422
    assert msg.lower() in resp.json()["error"]["message"].lower()


@patch("backend.app.services.company_maps_scrape_service.dispatch_job")
def test_start_maps_scrape_job(mock_dispatch, admin):
    mock_dispatch.side_effect = lambda db_, job: job
    resp = post(
        admin,
        "/maps-scrape-jobs",
        {
            "industry": "Manufacturing",
            "city": "Pune",
            "state": "Maharashtra",
            "country": "India",
            "limit": 500,
            "public_listing_attestation": True,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["industry"] == "Manufacturing"
    assert data["city"] == "Pune"
    assert data["state"] == "Maharashtra"
    assert data["country"] == "India"
    assert data["limit"] == 500
    assert data["status"] == "queued"
    assert data["attestation"] is True
    mock_dispatch.assert_called_once()


def test_cancel_queued_maps_scrape(admin, db):
    job = CompanyMapsScrapeJob(
        industry="IT",
        city="Hyderabad",
        state="",
        country="India",
        limit=100,
        attestation=True,
        status="queued",
        stats=scrape._empty_stats(),
    )
    db.add(job)
    db.commit()
    resp = post(admin, f"/maps-scrape-jobs/{job.id}/cancel", {})
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "cancelled"
    db.refresh(job)
    assert job.status == "cancelled"
    again = post(admin, f"/maps-scrape-jobs/{job.id}/cancel", {})
    assert again.status_code == 409


def test_list_and_detail_maps_scrape(admin, db):
    job = CompanyMapsScrapeJob(
        industry="Logistics",
        city="Chennai",
        state="TN",
        country="India",
        limit=100,
        attestation=True,
        status="completed",
        stats={"searched": 1, "parsed": 2, "created": 1, "updated": 0, "skipped": 0, "enriched": 1, "errors": []},
    )
    db.add(job)
    db.commit()
    listed = get(admin, "/maps-scrape-jobs")
    assert listed.status_code == 200
    items = listed.json()["data"]["items"]
    assert any(i["id"] == str(job.id) for i in items)
    detail = get(admin, f"/maps-scrape-jobs/{job.id}")
    assert detail.status_code == 200
    assert detail.json()["data"]["stats"]["created"] == 1


@patch("backend.app.services.company_logo_service.import_logos")
@patch("backend.app.services.company_ai_service.schedule_ai_checks")
@patch("backend.app.services.company_maps_scrape_service._enrich_social_and_glassdoor")
@patch("backend.app.services.company_maps_scrape_service.scrape_page_text")
@patch("backend.app.services.company_maps_scrape_service.search_web_hits")
@patch("backend.app.services.company_maps_scrape_service._open_browser", return_value=None)
def test_runner_creates_profile_with_maps_and_ratings(
    _mock_browser,
    mock_search,
    mock_scrape,
    mock_enrich,
    _mock_ai,
    _mock_logos,
    db,
):
    maps_url = "https://www.google.com/maps/place/Acme+Soft/@12.9,77.6,17z/data=!1sChIJabcdef123456"
    mock_search.return_value = {
        "ok": True,
        "hits": [
            {
                "title": "Acme Soft - Google Maps",
                "url": maps_url,
                "description": "Rating 4.5 · 128 Google reviews. https://acmesoft.example +91 98765 43210",
            }
        ],
        "empty": False,
        "errors": [],
    }
    mock_scrape.return_value = "Acme Soft\nRating 4.5 128 Google reviews\nhttps://acmesoft.example\n+91 98765 43210"

    def enrich(_db, *, name, website, listing, browser=None):
        out = dict(listing)
        out["social"] = {
            "linkedin": "https://linkedin.com/company/acme-soft",
            "glassdoor": "https://www.glassdoor.com/Overview/Acme",
        }
        out["glassdoor_url"] = "https://www.glassdoor.com/Overview/Acme"
        out["glassdoor_rating"] = "3.9"
        out["glassdoor_review_count"] = "42"
        return out

    mock_enrich.side_effect = enrich

    job = CompanyMapsScrapeJob(
        industry="IT services",
        city="Bangalore",
        state="Karnataka",
        country="India",
        limit=100,
        attestation=True,
        status="queued",
        stats=scrape._empty_stats(),
    )
    db.add(job)
    db.flush()

    result = scrape.run_scrape_job(db, job.id)
    assert result.status == "completed"
    assert result.stats["created"] >= 1
    assert result.stats["parsed"] >= 1

    profile = db.scalar(
        select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_name == "Acme Soft")
    )
    assert profile is not None
    intel = profile.intelligence or {}
    locs = intel.get("locations") or {}
    rep = intel.get("reputation") or {}
    social = intel.get("social") or {}
    assert locs.get("google_maps_url") == maps_url
    assert locs.get("place_id")
    assert rep.get("google_rating") == "4.5"
    assert rep.get("google_review_count") == "128"
    assert social.get("glassdoor")
    assert rep.get("glassdoor_rating") == "3.9"
    assert social.get("linkedin")


@patch("backend.app.services.company_maps_scrape_service._enrich_social_and_glassdoor")
@patch("backend.app.services.company_maps_scrape_service.scrape_page_text", return_value="")
@patch("backend.app.services.company_maps_scrape_service.search_web_hits")
@patch("backend.app.services.company_maps_scrape_service._open_browser", return_value=None)
def test_runner_respects_created_limit(mock_browser, mock_search, mock_scrape, mock_enrich, db):
    hits = [
        {
            "title": f"Co {i} - Google Maps",
            "url": f"https://www.google.com/maps/place/Co+{i}/@1,2,17z/data=!1sPlace{i:04d}abcdefgh",
            "description": f"Rating 4.0 · 10 Google reviews. https://co{i}.example",
        }
        for i in range(5)
    ]
    mock_search.return_value = {"ok": True, "hits": hits, "empty": False, "errors": []}
    mock_enrich.side_effect = lambda _db, *, name, website, listing, browser=None: listing

    job = CompanyMapsScrapeJob(
        industry="Retail",
        city="Mumbai",
        state="",
        country="India",
        limit=100,
        attestation=True,
        status="queued",
        stats=scrape._empty_stats(),
    )
    db.add(job)
    db.flush()
    job.limit = 2  # exercise cap without waiting for 100 creates
    db.flush()

    result = scrape.run_scrape_job(db, job.id)
    assert result.status == "completed"
    assert result.stats["created"] == 2
    profiles = db.scalars(select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_name.like("Co %"))).all()
    assert len(profiles) == 2


@patch("backend.app.services.company_maps_scrape_service._enrich_social_and_glassdoor")
@patch("backend.app.services.company_maps_scrape_service.scrape_page_text", return_value="")
@patch("backend.app.services.company_maps_scrape_service.search_web_hits")
@patch("backend.app.services.company_maps_scrape_service._open_browser", return_value=None)
def test_runner_dedupes_by_place_id(mock_browser, mock_search, mock_scrape, mock_enrich, db):
    maps_url = "https://www.google.com/maps/place/Same+Co/@1,2,17z/data=!1sSamePlaceId99xyz"
    mock_search.return_value = {
        "ok": True,
        "hits": [
            {"title": "Same Co - Google Maps", "url": maps_url, "description": "Rating 4.1 · 5 Google reviews"},
            {"title": "Same Co Branch - Google Maps", "url": maps_url + "?q=2", "description": "Rating 4.2 · 6 Google reviews"},
        ],
        "empty": False,
        "errors": [],
    }
    mock_enrich.side_effect = lambda _db, *, name, website, listing, browser=None: listing

    first = scrape._upsert_company(
        db,
        listing={
            "name": "Same Co",
            "maps_url": maps_url,
            "place_id": "SamePlaceId99xyz",
            "website": "",
            "phone": "",
            "google_rating": "4.0",
            "google_review_count": "1",
            "snippet": "",
        },
        industry="IT",
        city="Delhi",
        state="",
        country="India",
    )
    assert first[0] == "created"

    job = CompanyMapsScrapeJob(
        industry="IT",
        city="Delhi",
        state="",
        country="India",
        limit=100,
        attestation=True,
        status="queued",
        stats=scrape._empty_stats(),
    )
    db.add(job)
    db.flush()

    result = scrape.run_scrape_job(db, job.id)
    assert result.status == "completed"
    profiles = db.scalars(
        select(CompanyDirectoryProfile).where(CompanyDirectoryProfile.company_name.like("Same Co%"))
    ).all()
    assert len(profiles) == 1
    assert result.stats["created"] == 0
    assert result.stats["updated"] >= 1


@patch("backend.app.services.company_maps_scrape_service.search_web_hits")
@patch("backend.app.services.company_maps_scrape_service._open_browser", return_value=None)
def test_runner_honors_cancel_between_batches(mock_browser, mock_search, db):
    job = CompanyMapsScrapeJob(
        industry="Finance",
        city="Kochi",
        state="",
        country="India",
        limit=100,
        attestation=True,
        status="queued",
        stats=scrape._empty_stats(),
    )
    db.add(job)
    db.flush()
    job_id = job.id
    calls = {"n": 0}

    def search_side_effect(*_a, **_k):
        calls["n"] += 1
        if calls["n"] == 1:
            row = db.get(CompanyMapsScrapeJob, job_id)
            row.status = "cancelled"
            db.flush()
        return {"ok": True, "hits": [], "empty": True, "errors": []}

    mock_search.side_effect = search_side_effect

    result = scrape.run_scrape_job(db, job_id)
    assert result.status == "cancelled"
    assert calls["n"] == 1


def test_extract_maps_place_hits_from_html():
    html = '''
    <a href="/maps/place/Acme+Soft/@12.9,77.6,17z/data=!1sChIJabc">Acme Soft</a>
    <a href="https://www.google.com/maps/place/Beta+Labs/@13,77,17z/data=!1sChIJxyz">Beta Labs</a>
    '''
    hits = scrape._extract_maps_place_hits(html)
    assert len(hits) >= 2
    assert any("Acme" in (h.get("title") or "") for h in hits)
    assert all(scrape._is_maps_url(h["url"]) for h in hits)


def test_ddg_uddg_unwrap_and_useful_hit_filter():
    html = '''
    <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.goodfirms.co%2Fit%2Dservices%2Fbangalore&amp;rut=abc">
      Best IT Services Companies in Bangalore - GoodFirms
    </a>
    <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.google.com%2Fmaps%2Fplace%2FAcme%2BSoft%2F%4012%2C77&amp;rut=x">
      Acme Soft - Google Maps
    </a>
    '''
    hits = scrape._extract_ddg_hits(html)
    urls = [h["url"] for h in hits]
    assert any("goodfirms.co" in u for u in urls)
    assert any("/maps/place/" in u for u in urls)
    assert scrape._is_useful_hit("https://www.google.com/maps/place/Acme+Soft/@12,77", "Acme Soft")
    assert not scrape._is_useful_hit("https://www.google.com/maps/search/IT+Bangalore", "Google Maps")


def test_company_name_rejects_listicles_and_reads_maps_place():
    assert scrape._company_name_from_title("Best IT Services Companies in Bangalore - GoodFirms") == ""
    assert scrape._company_name_from_title("Acme Soft - Google Maps") == "Acme Soft"
    assert scrape._company_name_from_title("Beta Labs | Clutch") == "Beta Labs"
    maps = "https://www.google.com/maps/place/Nova+Tech+Pvt+Ltd/@12.9,77.6,17z/data=!1sChIJabc"
    assert "Nova Tech" in scrape._name_from_maps_url(maps)
    listing = scrape._parse_listing(
        "Best IT companies in Bangalore",
        maps,
        snippet="Rating 4.2 · 10 Google reviews",
        markdown="",
    )
    assert listing["name"].startswith("Nova Tech")
    assert listing["maps_url"].startswith("https://www.google.com/maps/place/")
    assert scrape._is_plausible_company_name(listing["name"], industry="IT Services", city="Bangalore")
    assert not scrape._is_plausible_company_name(
        "Best IT companies in Bangalore", industry="IT Services", city="Bangalore"
    )
