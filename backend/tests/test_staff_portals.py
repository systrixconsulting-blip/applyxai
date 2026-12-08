"""Staff portal routes: who can reach them, and the credential hand-off an agent performs."""

import pytest
from sqlalchemy import select

from backend.app.models import PortalAccountTask
from backend.app.services import portal_service
from backend.tests.conftest import csrf_headers
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)


def _portal(db):
    row = portal_service.capture_portal(db, application_url="https://careers.acme.test/apply",
                                        employer_website="https://acme.test", company_name="Acme", discovered_via="test")
    db.commit()
    return row


@pytest.mark.parametrize("path", ["/catalog", "/trust", "/breaker", "/reveal-approvals"])
def test_candidates_cannot_reach_staff_portal_routes(alice, path):  # noqa: F811
    assert alice.get(f"/api/internal/portals{path}").status_code in (401, 403)


@pytest.mark.parametrize("path", ["/catalog", "/trust", "/breaker", "/reveal-approvals"])
def test_agents_can_read_the_catalog_trust_and_breaker(agent, path):  # noqa: F811
    response = agent.get(f"/api/internal/portals{path}")
    assert response.status_code == 200, response.text


def test_agent_only_sees_tasks_for_assigned_candidates(alice, agent, db, make_user):  # noqa: F811
    stranger = make_user("stranger@example.com")
    del stranger
    assert agent.get(f"/api/internal/portals/tasks?candidate_id={alice.user.id}").status_code == 200
    from backend.app.models import User
    other = db.scalar(select(User).where(User.email == "stranger@example.com"))
    assert agent.get(f"/api/internal/portals/tasks?candidate_id={other.id}").status_code in (403, 404)


def test_completing_a_task_stores_an_encrypted_login(alice, agent, db):  # noqa: F811
    portal = _portal(db)
    task = PortalAccountTask(candidate_user_id=alice.user.id, portal_id=portal.id, assigned_agent_id=agent.user.id)
    db.add(task)
    db.commit()
    response = agent.post(f"/api/internal/portals/tasks/{task.id}/complete",
                          json={"username": "alice@acme.test", "password": "S3cret-pass!"}, headers=csrf_headers(agent))
    assert response.status_code == 200, response.text
    db.refresh(task)
    assert task.status == "created" and task.username == "alice@acme.test"
    assert task.password_ciphertext and "S3cret-pass!" not in task.password_ciphertext
    assert "S3cret-pass!" not in response.text


def test_paste_rejects_aggregator_links(agent):  # noqa: F811
    response = agent.post("/api/internal/portals/paste", json={"url": "https://www.linkedin.com/jobs/view/1"},
                          headers=csrf_headers(agent))
    assert response.status_code == 200
    assert response.json()["data"]["portal"] is None
