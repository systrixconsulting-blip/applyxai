"""Campus home page content and campus-only sign-in."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.core.security import hash_password
from backend.app.models import (
    AssignmentStatus,
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    InstituteAssignment,
    InstituteDomain,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    User,
)
from backend.tests.conftest import PASSWORD, csrf_headers

NOW = datetime(2026, 12, 2, tzinfo=timezone.utc)
HOST = "harbor.edu.in"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _user(db, email: str, **extra) -> User:
    user = User(email=email, password_hash=hash_password(PASSWORD), is_verified=True, **extra)
    db.add(user)
    db.flush()
    return user


def _campus(db, name="Harbor"):
    institute = Institute(name=name, email=f"{name.lower()}@example.com", status=InstituteStatus.ACTIVE)
    db.add(institute)
    db.flush()
    db.add(InstituteDomain(
        institute_id=institute.id, hostname=HOST, domain_type=DomainType.CUSTOM_APEX,
        verification_status=DomainVerificationStatus.VERIFIED, routing_status=DomainRoutingStatus.READY,
        ssl_status=DomainSslStatus.ACTIVE, is_active=True, verified_at=NOW, activated_at=NOW,
    ))
    return institute


def _login(app, email: str, host: str = HOST):
    client = TestClient(app, base_url=f"http://{host}", raise_server_exceptions=False)
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    return client, response


def _admin_client(app, db):
    institute = _campus(db)
    dean = _user(db, "dean@example.com")
    db.add(InstituteMember(institute_id=institute.id, user_id=dean.id, role=InstituteMemberRole.ADMIN, status="active"))
    db.commit()
    client, response = _login(app, dean.email)
    assert response.status_code == 200, response.text
    return client, institute


# --- page content -------------------------------------------------------------------------------

def test_hero_content_is_saved_cleaned_and_published(app, db):
    client, institute = _admin_client(app, db)
    saved = client.put("/api/institute/settings", json={
        "site_seo_title": "  Harbor Coaching | Careers  ",
        "site_headline": "  Learn   with Harbor  ", "site_tagline": "Skills for  your first job.",
        "site_cta_label": "Join now", "site_cta_url": "/register",
    }, headers=csrf_headers(client))
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["settings"]["site_headline"] == "Learn with Harbor"
    assert saved.json()["data"]["settings"]["site_seo_title"] == "Harbor Coaching | Careers"

    page = TestClient(app, base_url=f"http://{HOST}").get("/api/site/campus").json()["data"]
    assert page["seo_title"] == "Harbor Coaching | Careers"
    assert page["headline"] == "Learn with Harbor"
    assert page["tagline"] == "Skills for your first job."
    assert (page["cta_label"], page["cta_url"]) == ("Join now", "/register")
    assert page["banner_url"] == ""


def test_button_link_without_a_label_is_not_published(app, db):
    client, _institute = _admin_client(app, db)
    client.put("/api/institute/settings", json={"site_cta_url": "https://harbor.edu.in/apply"},
               headers=csrf_headers(client))
    page = TestClient(app, base_url=f"http://{HOST}").get("/api/site/campus").json()["data"]
    assert page["cta_label"] == "" and page["cta_url"] == ""


@pytest.mark.parametrize("body,code", [
    ({"site_cta_url": "javascript:alert(1)"}, "CTA_URL_INVALID"),
    ({"site_cta_url": "http://harbor.edu.in"}, "CTA_URL_INVALID"),
    ({"site_cta_url": "//evil.example"}, "CTA_URL_INVALID"),
    ({"site_banner_url": "http://cdn.harbor.edu.in/b.png"}, "BANNER_URL_INVALID"),
    ({"site_banner_url": "/api/institute/banner/00000000-0000-0000-0000-000000000001?v=ab"}, "BANNER_URL_INVALID"),
])
def test_unsafe_hero_links_are_rejected(app, db, body, code):
    client, _institute = _admin_client(app, db)
    response = client.put("/api/institute/settings", json=body, headers=csrf_headers(client))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


def test_banner_accepts_a_site_path_used_by_dummy_campus_data(app, db):
    client, _institute = _admin_client(app, db)
    saved = client.put(
        "/api/institute/settings",
        json={"site_banner_url": "/gallery/campus-facade.jpg", "site_headline": "Harbor home"},
        headers=csrf_headers(client),
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["settings"]["site_banner_url"] == "/gallery/campus-facade.jpg"
    page = TestClient(app, base_url=f"http://{HOST}").get("/api/site/campus").json()["data"]
    assert page["banner_url"] == "/gallery/campus-facade.jpg"


def test_banner_upload_is_public_and_can_be_removed(app, db):
    client, institute = _admin_client(app, db)
    uploaded = client.post("/api/institute/banner", files={"file": ("b.png", PNG, "image/png")},
                           headers=csrf_headers(client))
    assert uploaded.status_code == 200, uploaded.text
    url = uploaded.json()["data"]["settings"]["site_banner_url"]
    assert url.startswith(f"/api/institute/banner/{institute.id}?v=")
    assert TestClient(app).get(url).content == PNG
    # The logo and banner are separate files.
    assert TestClient(app).get(f"/api/institute/logo/{institute.id}").status_code == 404
    page = TestClient(app, base_url=f"http://{HOST}").get("/api/site/campus").json()["data"]
    assert page["banner_url"] == url

    assert client.delete("/api/institute/banner", headers=csrf_headers(client)).status_code == 200
    assert TestClient(app).get(url).status_code == 404


def test_banner_must_be_a_raster_image(app, db):
    client, _institute = _admin_client(app, db)
    response = client.post("/api/institute/banner", files={"file": ("b.svg", b"<svg/>", "image/svg+xml")},
                           headers=csrf_headers(client))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "BANNER_FILE_INVALID"


# --- sign-in on a campus address ----------------------------------------------------------------

def test_a_stranger_cannot_sign_in_on_a_campus_address(app, db):
    _campus(db)
    _user(db, "stranger@example.com")
    db.commit()
    client, response = _login(app, "stranger@example.com")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CAMPUS_ACCESS_DENIED"
    assert "Harbor" in response.json()["error"]["message"]
    assert not any(cookie.value for cookie in client.cookies.jar)
    assert client.get("/api/auth/me").status_code == 401


def test_the_same_account_signs_in_on_the_platform_host(app, db):
    _campus(db)
    _user(db, "stranger@example.com")
    db.commit()
    _client, response = _login(app, "stranger@example.com", host="testserver")
    assert response.status_code == 200


def test_campus_staff_students_and_invited_emails_can_sign_in(app, db):
    institute = _campus(db)
    student = _user(db, "student@example.com")
    invited = _user(db, "invited@example.com")
    released = _user(db, "released@example.com")
    for email, status, user in (
        ("student@example.com", AssignmentStatus.ACTIVE, student),
        ("Invited@Example.com", AssignmentStatus.INVITED, None),
        ("released@example.com", AssignmentStatus.RELEASED, released),
    ):
        db.add(InstituteAssignment(institute_id=institute.id, candidate_email=email, status=status,
                                   student_user_id=user.id if user else None))
    db.commit()
    assert _login(app, "student@example.com")[1].status_code == 200
    assert _login(app, "invited@example.com")[1].status_code == 200
    denied = _login(app, "released@example.com")[1]
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "CAMPUS_ACCESS_DENIED"


def test_members_of_another_campus_and_platform_admins(app, db):
    _campus(db)
    other = Institute(name="North", email="north@example.com", status=InstituteStatus.ACTIVE)
    db.add(other)
    db.flush()
    rival = _user(db, "rival@example.com")
    db.add(InstituteMember(institute_id=other.id, user_id=rival.id, role=InstituteMemberRole.ADMIN, status="active"))
    _user(db, "root@example.com", is_admin=True)
    db.commit()
    assert _login(app, "rival@example.com")[1].status_code == 403
    assert _login(app, "root@example.com")[1].status_code == 200
