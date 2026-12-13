"""One-shot dummy campus data from the committed snapshot package."""

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.core.security import hash_password
from backend.app.models import (
    Institute,
    InstituteMember,
    InstituteMemberRole,
    InstituteStatus,
    User,
)
from backend.app.models.campus_os import InstituteCourse, InstituteTrainer
from backend.app.services import campus_demo_seed_service, campus_demo_snapshot
from backend.tests.conftest import PASSWORD, csrf_headers


def _admin_client(app, db, name="Eduvidh Academy"):
    institute = Institute(name=name, email="eduvidh@example.com", status=InstituteStatus.ACTIVE, settings={})
    db.add(institute)
    db.flush()
    dean = User(email="eduvidh.dean@example.com", password_hash=hash_password(PASSWORD), is_verified=True)
    db.add(dean)
    db.flush()
    db.add(InstituteMember(
        institute_id=institute.id, user_id=dean.id, role=InstituteMemberRole.ADMIN, status="active",
    ))
    db.commit()
    client = TestClient(app, raise_server_exceptions=False)
    login = client.post("/api/auth/login", json={"email": dean.email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    return client, institute


def test_snapshot_file_exists_and_has_tables():
    data = campus_demo_snapshot.load_snapshot_file()
    assert data["version"] >= 1
    tables = data["tables"]
    assert len(tables["courses"]) >= 5
    assert len(tables["trainers"]) >= 5
    assert "{{brand_name}}" in (data["settings"].get("site_headline") or "")


def test_load_demo_data_personalizes_and_is_one_shot(app, db):
    client, institute = _admin_client(app, db, name="Eduvidh Academy")
    first = client.post("/api/institute/demo-data", headers=csrf_headers(client))
    assert first.status_code == 200, first.text
    payload = first.json()["data"]
    settings = payload["settings"]
    assert settings["demo_data_loaded_at"]
    assert "Eduvidh Academy" in settings["site_headline"]
    assert "{{brand_name}}" not in settings["site_headline"]

    courses = db.scalars(select(InstituteCourse).where(InstituteCourse.institute_id == institute.id)).all()
    trainers = db.scalars(select(InstituteTrainer).where(InstituteTrainer.institute_id == institute.id)).all()
    assert len(courses) >= 5
    assert len(trainers) >= 5
    assert any("Eduvidh Academy" in (c.summary or "") for c in courses)

    second = client.post("/api/institute/demo-data", headers=csrf_headers(client))
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "DEMO_DATA_ALREADY_LOADED"

    course_count = int(
        db.scalar(select(func.count()).select_from(InstituteCourse).where(
            InstituteCourse.institute_id == institute.id,
        )) or 0
    )
    assert course_count == len(courses)


def test_service_flag_blocks_second_seed(db):
    institute = Institute(name="Harbor College", email="harbor@example.com", status=InstituteStatus.ACTIVE, settings={})
    db.add(institute)
    db.flush()
    campus_demo_seed_service.load_demo_data(db, institute)
    db.flush()
    assert campus_demo_seed_service.demo_loaded(institute)
    try:
        campus_demo_seed_service.load_demo_data(db, institute)
        assert False, "expected DEMO_DATA_ALREADY_LOADED"
    except Exception as exc:
        assert getattr(exc, "code", "") == "DEMO_DATA_ALREADY_LOADED"


def test_export_roundtrip_preserves_counts(db, tmp_path):
    institute = Institute(name="Template Campus", email="template@example.com", status=InstituteStatus.ACTIVE, settings={})
    db.add(institute)
    db.flush()
    campus_demo_seed_service.load_demo_data(db, institute)
    db.flush()
    snap = campus_demo_snapshot.export_institute_snapshot(db, institute)
    out = tmp_path / "snap.json"
    campus_demo_snapshot.write_snapshot_file(snap, out)
    assert out.is_file()
    reloaded = campus_demo_snapshot.load_snapshot_file(out)
    assert len(reloaded["tables"]["courses"]) == len(snap["tables"]["courses"])
