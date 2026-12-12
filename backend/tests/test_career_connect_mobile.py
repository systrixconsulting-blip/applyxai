"""Career Connect: Bearer auth, Away mode, secret wipe, institute chat basics."""

from datetime import datetime, timedelta, timezone

from backend.app.core.cookies import ACCESS_COOKIE
from backend.app.models import SupportMessage, SupportThread, User
from backend.tests.conftest import PASSWORD, csrf_headers


MOBILE = {"X-Client": "career-connect"}


def _verify_and_login_mobile(api, outbox, email="mobile@example.com"):
    api.post("/api/auth/register", json={"email": email, "password": PASSWORD, "first_name": "Mo"})
    api.post("/api/auth/verify-email", json={"token": outbox.last_token()})
    resp = api.post("/api/auth/login", json={"email": email, "password": PASSWORD}, headers=MOBILE)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "access_token" in data and "refresh_token" in data
    assert ACCESS_COOKIE not in resp.cookies or not resp.cookies.get(ACCESS_COOKIE)
    return data


def test_mobile_login_returns_bearer_tokens_without_session_cookie(api, outbox):
    data = _verify_and_login_mobile(api, outbox)
    me = api.get("/api/auth/me", headers={**MOBILE, "Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["data"]["user"]["email"] == "mobile@example.com"
    assert me.json()["data"]["user"]["away_mode"] is False


def test_mobile_refresh_rotates_tokens(api, outbox):
    data = _verify_and_login_mobile(api, outbox, email="refresh@example.com")
    refreshed = api.post(
        "/api/auth/refresh",
        json={"refresh_token": data["refresh_token"]},
        headers=MOBILE,
    )
    assert refreshed.status_code == 200
    body = refreshed.json()["data"]
    assert body["access_token"] and body["refresh_token"]
    assert body["refresh_token"] != data["refresh_token"]


def test_away_mode_toggle(api, outbox, db):
    data = _verify_and_login_mobile(api, outbox, email="away@example.com")
    headers = {**MOBILE, "Authorization": f"Bearer {data['access_token']}"}
    patched = api.patch("/api/me/availability", json={"away": True}, headers=headers)
    assert patched.status_code == 200
    assert patched.json()["data"]["away"] is True
    from sqlalchemy import select

    user = db.scalars(select(User).where(User.email == "away@example.com")).one()
    assert user.away_mode is True
    again = api.patch("/api/me/availability", json={"away": False}, headers=headers)
    assert again.json()["data"]["away"] is False


def test_secret_message_wipes_after_expiry(api, outbox, db):
    data = _verify_and_login_mobile(api, outbox, email="secret@example.com")
    headers = {**MOBILE, "Authorization": f"Bearer {data['access_token']}"}
    sent = api.post("/api/support/messages", json={"body": "123456", "secret": True}, headers=headers)
    assert sent.status_code == 200
    msg_id = sent.json()["data"]["message"]["id"]
    assert sent.json()["data"]["message"]["kind"] == "secret"
    assert sent.json()["data"]["message"]["body"] == "123456"

    from sqlalchemy.orm.attributes import flag_modified
    import uuid as uuid_mod

    row = db.get(SupportMessage, uuid_mod.UUID(msg_id))
    assert row is not None
    meta = dict(row.meta or {})
    meta["reveal_until"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    row.meta = meta
    flag_modified(row, "meta")
    db.commit()

    thread = api.get("/api/support/thread", headers=headers)
    assert thread.status_code == 200
    found = next(m for m in thread.json()["data"]["messages"] if m["id"] == msg_id)
    assert found["body"] == "*********"
    db.refresh(row)
    assert row.body == "*********"


def test_web_login_still_sets_cookies(api, outbox):
    api.post("/api/auth/register", json={"email": "web@example.com", "password": PASSWORD})
    api.post("/api/auth/verify-email", json={"token": outbox.last_token()})
    resp = api.post("/api/auth/login", json={"email": "web@example.com", "password": PASSWORD})
    assert resp.status_code == 200
    assert "access_token" not in resp.json()["data"]
    assert resp.cookies.get(ACCESS_COOKIE)
    me = api.get("/api/auth/me", headers=csrf_headers(api))
    assert me.status_code == 200
