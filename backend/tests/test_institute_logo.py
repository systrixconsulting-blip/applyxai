"""Campus logo upload: stored under STORAGE_DIR, served publicly, saved as the white label logo_url."""

import pytest
from fastapi.testclient import TestClient

from backend.app.core.security import hash_password
from backend.app.models import Institute, InstituteMember, InstituteMemberRole, InstituteStatus, User
from backend.tests.conftest import PASSWORD, csrf_headers

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32
SVG = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"


def _campus(app, db, *, role=InstituteMemberRole.ADMIN):
    user = User(email="dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    institute = Institute(name="Harbor", email="harbor@example.com", status=InstituteStatus.ACTIVE)
    db.add_all([user, institute])
    db.flush()
    db.add(InstituteMember(institute_id=institute.id, user_id=user.id, role=role, status="active"))
    db.commit()
    client = TestClient(app, raise_server_exceptions=False)
    assert client.post("/api/auth/login", json={"email": user.email, "password": PASSWORD}).status_code == 200
    return client, institute


def _upload(client, data: bytes, name="logo.png"):
    return client.post("/api/institute/logo", files={"file": (name, data, "application/octet-stream")},
                       headers=csrf_headers(client))


def test_upload_saves_the_logo_and_serves_it_without_login(app, db):
    client, institute = _campus(app, db)
    response = _upload(client, PNG)
    assert response.status_code == 200, response.text
    url = response.json()["data"]["settings"]["logo_url"]
    assert url.startswith(f"/api/institute/logo/{institute.id}?v=")

    anonymous = TestClient(app, raise_server_exceptions=False)
    served = anonymous.get(url)
    assert served.status_code == 200
    assert served.content == PNG
    assert served.headers["content-type"] == "image/png"
    assert served.headers["x-content-type-options"] == "nosniff"


def test_replacing_with_another_type_leaves_one_file_and_a_new_version(app, db):
    client, institute = _campus(app, db)
    first = _upload(client, PNG).json()["data"]["settings"]["logo_url"]
    second = _upload(client, JPG, "logo.jpg").json()["data"]["settings"]["logo_url"]
    assert first != second
    served = TestClient(app).get(second)
    assert served.headers["content-type"] == "image/jpeg"
    from backend.app.services import institute_logo_service
    assert institute_logo_service.logo_path(institute.id).suffix == ".jpg"


def test_saving_settings_keeps_the_uploaded_logo_url(app, db):
    client, institute = _campus(app, db)
    url = _upload(client, WEBP, "logo.webp").json()["data"]["settings"]["logo_url"]
    saved = client.put("/api/institute/settings", json={"logo_url": url, "brand_name": "Harbor"},
                       headers=csrf_headers(client))
    assert saved.status_code == 200, saved.text
    assert saved.json()["data"]["settings"]["logo_url"] == url
    assert TestClient(app).get(url).status_code == 200


@pytest.mark.parametrize("data,name", [(SVG, "logo.svg"), (b"not an image", "logo.png"), (b"", "logo.png")])
def test_files_that_are_not_raster_images_are_refused(app, db, data, name):
    client, _institute = _campus(app, db)
    response = _upload(client, data, name)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "LOGO_FILE_INVALID"


def test_large_files_are_refused(app, db):
    client, _institute = _campus(app, db)
    response = _upload(client, PNG + b"\x00" * (2 * 1024 * 1024))
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "LOGO_FILE_TOO_LARGE"


def test_remove_deletes_the_file_and_clears_the_setting(app, db):
    client, institute = _campus(app, db)
    url = _upload(client, PNG).json()["data"]["settings"]["logo_url"]
    removed = client.delete("/api/institute/logo", headers=csrf_headers(client))
    assert removed.status_code == 200
    assert removed.json()["data"]["settings"]["logo_url"] == ""
    assert TestClient(app).get(url).status_code == 404


def test_switching_to_an_external_url_removes_the_uploaded_file(app, db):
    client, institute = _campus(app, db)
    url = _upload(client, PNG).json()["data"]["settings"]["logo_url"]
    saved = client.put("/api/institute/settings", json={"logo_url": "https://cdn.harbor.edu.in/logo.png"},
                       headers=csrf_headers(client))
    assert saved.status_code == 200
    assert TestClient(app).get(url).status_code == 404


def test_another_campuss_logo_path_is_not_accepted_as_a_logo_url(app, db):
    client, _institute = _campus(app, db)
    other = "/api/institute/logo/00000000-0000-0000-0000-000000000001?v=abc"
    response = client.put("/api/institute/settings", json={"logo_url": other}, headers=csrf_headers(client))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "LOGO_URL_INVALID"


def test_staff_who_are_not_admins_cannot_upload(app, db):
    client, _institute = _campus(app, db, role=InstituteMemberRole.STAFF)
    assert _upload(client, PNG).status_code == 403
