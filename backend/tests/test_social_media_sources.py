"""Admin social media sources catalogue."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.models import User
from backend.app.models.social_media_source import SocialMediaSource
from backend.app.services import social_media_source_service as sms
from backend.tests.conftest import csrf_headers


def admin_client(app, db, make_user, email="sms-admin@example.com"):
    client = make_user(email, client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == email))
    user.is_admin = True
    db.commit()
    return client


def post(client, path, body=None):
    return client.post(f"/api/admin/social-media-sources{path}", json=body or {}, headers=csrf_headers(client))


def get(client, path=""):
    return client.get(f"/api/admin/social-media-sources{path}", headers=csrf_headers(client))


def patch(client, path, body=None):
    return client.patch(f"/api/admin/social-media-sources{path}", json=body or {}, headers=csrf_headers(client))


def delete(client, path):
    return client.delete(f"/api/admin/social-media-sources{path}", headers=csrf_headers(client))


def test_detect_platform_and_kind():
    assert sms.detect_platform("https://www.facebook.com/groups/bangalorejobs") == "facebook"
    assert sms.detect_source_kind("facebook", "https://www.facebook.com/groups/bangalorejobs") == "group"
    assert sms.detect_platform("https://t.me/india_it_jobs") == "telegram"
    assert sms.detect_platform("https://www.linkedin.com/groups/12345") == "linkedin"
    assert sms.detect_platform("https://www.instagram.com/acme.careers/") == "instagram"


def test_create_requires_attestation(app, db, make_user):
    client = admin_client(app, db, make_user)
    resp = post(client, "", {"url": "https://www.facebook.com/groups/testjobs", "public_listing_attestation": False})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "ATTESTATION_REQUIRED"


def test_create_list_approve_reject_flow(app, db, make_user):
    client = admin_client(app, db, make_user, email="sms-flow@example.com")
    created = post(
        client,
        "",
        {
            "url": "https://www.facebook.com/groups/bangaloreitjobs",
            "name": "Bangalore IT Jobs",
            "public_listing_attestation": True,
            "notes": "Active hiring group",
        },
    )
    assert created.status_code == 200, created.text
    data = created.json()["data"]
    assert data["platform"] == "facebook"
    assert data["source_kind"] == "group"
    assert data["status"] == "pending"
    source_id = data["id"]

    listed = get(client, "?status=pending")
    assert listed.status_code == 200
    body = listed.json()["data"]
    assert body["counts"]["pending"] >= 1
    assert any(i["id"] == source_id for i in body["items"])

    approved = post(client, f"/{source_id}/approve", {})
    assert approved.status_code == 200
    assert approved.json()["data"]["status"] == "approved"

    # second create of same URL conflicts
    again = post(
        client,
        "",
        {
            "url": "https://www.facebook.com/groups/bangaloreitjobs/",
            "public_listing_attestation": True,
        },
    )
    assert again.status_code == 409

    tg = post(
        client,
        "",
        {
            "url": "https://t.me/sample_channel",
            "name": "Sample TG",
            "public_listing_attestation": True,
        },
    )
    assert tg.status_code == 200, tg.text
    tg_id = tg.json()["data"]["id"]
    rejected = post(client, f"/{tg_id}/reject", {"reason": "Not job related"})
    assert rejected.status_code == 200
    assert rejected.json()["data"]["status"] == "rejected"
    assert "Not job" in rejected.json()["data"]["rejection_reason"]

    removed = delete(client, f"/{tg_id}")
    assert removed.status_code == 200
    assert db.get(SocialMediaSource, uuid.UUID(tg_id)) is None


def test_invalid_url_rejected(app, db, make_user):
    client = admin_client(app, db, make_user, email="sms-bad@example.com")
    resp = post(
        client,
        "",
        {"url": "https://example.com/not-social", "public_listing_attestation": True},
    )
    assert resp.status_code == 422
