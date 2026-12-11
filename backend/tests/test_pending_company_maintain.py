"""Pending company cleanup: purge incomplete directory rows and queue scrapes."""

from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.models import User
from backend.app.models.company_directory import CompanyDirectoryProfile
from backend.app.services import company_directory_service
from backend.tests.conftest import csrf_headers


def _admin(app, db, make_user):
    client = make_user("pending-maintain-admin@example.com", client=TestClient(app, raise_server_exceptions=False))
    user = db.scalar(select(User).where(User.email == "pending-maintain-admin@example.com"))
    user.is_admin = True
    db.commit()
    return client


def test_pending_maintain_purges_incomplete_and_queues_enrich(app, db, make_user):
    admin = _admin(app, db, make_user)
    company_directory_service.get_or_create_profile(db, "Acme Soft Pvt Ltd", schedule_followups=False)
    good = company_directory_service.get_profile(db, "Acme Soft Pvt Ltd")
    assert good is not None
    good.website = "https://acmesoft.example"
    company_directory_service.get_or_create_profile(db, "Best IT companies in Bangalore", schedule_followups=False)
    junk = company_directory_service.get_profile(db, "Best IT companies in Bangalore")
    assert junk is not None
    junk.website = ""
    company_directory_service.get_or_create_profile(db, "No Site Corp", schedule_followups=False)
    bare = company_directory_service.get_profile(db, "No Site Corp")
    assert bare is not None
    bare.website = ""
    db.commit()

    with patch("backend.app.services.company_directory_service.schedule_enrichment_bulk") as mock_bulk:
        mock_bulk.return_value = {
            "queued": ["Acme Soft Pvt Ltd"],
            "skipped_ready": 0,
            "skipped_running": 0,
        }
        resp = admin.post(
            "/api/admin/companies/pending-maintain",
            json={"purge_incomplete": True, "enrich": True, "enrich_limit": 100},
            headers=csrf_headers(admin),
        )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["purged"] >= 2
    assert data["enrich_queued"] == 1
    assert company_directory_service.get_profile(db, "Acme Soft Pvt Ltd") is not None
    assert company_directory_service.get_profile(db, "Best IT companies in Bangalore") is None
    assert company_directory_service.get_profile(db, "No Site Corp") is None
    mock_bulk.assert_called_once()
    names = mock_bulk.call_args.args[1]
    assert "Acme Soft Pvt Ltd" in names
