from __future__ import annotations

from datetime import datetime, timezone

from backend.app.core.pagination import PageParams
from backend.app.models import Application, ApplicationStatus, JobMatch
from backend.app.services import admin_jobs_service, admin_service
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)
from backend.tests.test_job_verification import _job, no_network  # noqa: F401  (autouse fixture)


def _score(alice, job, score):  # noqa: F811
    return JobMatch(user_id=alice.user.id, job_id=job.id, score=score, matched_at=datetime.now(timezone.utc))


def _seed(db, alice):  # noqa: F811
    fits = _job(db, title="ServiceNow Developer", company="Acme Payments")
    maybe = _job(db, title="ITSM Analyst", company="Globex Systems", platform="naukri")
    unrelated = _job(db, title="Sales Associate", company="Initech Retail")
    db.add_all([_score(alice, fits, 82), _score(alice, maybe, 64), _score(alice, unrelated, 52)])
    db.commit()
    return fits, maybe, unrelated


def _url(alice, query=""):  # noqa: F811
    return f"/api/staff/candidates/{alice.user.id}/jobs{query}"


def test_the_jobs_tab_shows_only_jobs_that_fit_the_brief_best_match_first(alice, agent, db):  # noqa: F811
    fits, maybe, unrelated = _seed(db, alice)
    data = agent.get(_url(alice)).json()["data"]
    assert [i["title"] for i in data["items"]] == ["ServiceNow Developer", "ITSM Analyst"]
    assert data["scope_counts"] == {"all": 3, "relevant": 2, "removed": 0}
    everything = agent.get(_url(alice, "?scope=all")).json()["data"]
    assert unrelated.title in [i["title"] for i in everything["items"]]


def test_filters_narrow_by_source_application_and_minimum_match(alice, agent, db):  # noqa: F811
    fits, maybe, _ = _seed(db, alice)
    by_source = agent.get(_url(alice, "?source=naukri")).json()["data"]
    assert [i["id"] for i in by_source["items"]] == [str(maybe.id)]
    assert {s["key"] for s in by_source["sources"]} == {"linkedin", "naukri"}
    strict = agent.get(_url(alice, "?min_score=70")).json()["data"]
    assert [i["id"] for i in strict["items"]] == [str(fits.id)]
    db.add(Application(user_id=alice.user.id, job_id=maybe.id, status=ApplicationStatus.APPLIED))
    db.commit()
    assert [i["id"] for i in agent.get(_url(alice, "?application=applied")).json()["data"]["items"]] == [str(maybe.id)]
    assert [i["id"] for i in agent.get(_url(alice, "?application=open")).json()["data"]["items"]] == [str(fits.id)]
    assert agent.get(_url(alice, "?scope=nope")).status_code == 422


def test_remove_and_restore_a_job(alice, agent, db):  # noqa: F811
    from backend.tests.test_job_verification import _send

    fits, maybe, _ = _seed(db, alice)
    assert _send(agent, "POST", f"{_url(alice)}/{maybe.id}/remove", {"reason": "Wrong stack"}).json()["data"]["removed"] is True
    shown = agent.get(_url(alice)).json()["data"]
    assert [i["id"] for i in shown["items"]] == [str(fits.id)] and shown["scope_counts"]["removed"] == 1
    gone = agent.get(_url(alice, "?scope=removed")).json()["data"]["items"]
    assert [i["id"] for i in gone] == [str(maybe.id)] and gone[0]["removed_reason"] == "Wrong stack"
    assert agent.get(f"{_url(alice)}/{maybe.id}").json()["data"]["removed"] is True
    _send(agent, "POST", f"{_url(alice)}/{maybe.id}/restore")
    assert len(agent.get(_url(alice)).json()["data"]["items"]) == 2


def test_remove_unrelated_clears_low_matches_but_keeps_applied_jobs(alice, agent, db):  # noqa: F811
    from backend.tests.test_job_verification import _send

    fits, maybe, unrelated = _seed(db, alice)
    kept = _job(db, title="Barista", company="Cafe Co")
    db.add_all([_score(alice, kept, 40), Application(user_id=alice.user.id, job_id=kept.id, status=ApplicationStatus.APPLIED)])
    db.commit()
    assert _send(agent, "POST", f"{_url(alice)}/remove-unrelated").json()["data"] == {"removed": 1}
    removed = agent.get(_url(alice, "?scope=removed")).json()["data"]["items"]
    assert [i["id"] for i in removed] == [str(unrelated.id)]
    assert {i["id"] for i in agent.get(_url(alice)).json()["data"]["items"]} == {str(fits.id), str(maybe.id), str(kept.id)}


def test_admin_catalogue_lists_every_job_and_company_ai_state(alice, db):  # noqa: F811
    fits, maybe, unrelated = _seed(db, alice)
    data = admin_jobs_service.list_jobs(db, PageParams(1, 50))
    assert data["total"] == 3 and {s["key"] for s in data["sources"]} == {"linkedin", "naukri"}
    only = admin_jobs_service.list_jobs(db, PageParams(1, 50), q="itsm", source="naukri")
    assert [i["id"] for i in only["items"]] == [maybe.id]
    assert only["items"][0]["candidates_matched"] == 1
    detail = admin_jobs_service.job_detail(db, fits.id)
    assert detail["title"] == "ServiceNow Developer" and detail["candidates_matched"] == 1 and "verification" in detail
    companies = admin_service.list_companies(db, PageParams(1, 50), filter="ai_unchecked")
    assert {c["company"] for c in companies["items"]} >= {"Acme Payments", "Globex Systems", "Initech Retail"}
    assert all(c["ai"] is None for c in companies["items"])

def test_candidate_sees_their_own_relevant_jobs_without_staff_tools(alice, agent, db):  # noqa: F811
    from backend.tests.test_job_verification import _send

    fits, maybe, unrelated = _seed(db, alice)
    data = alice.get("/api/jobs/for-you").json()["data"]
    assert [i["title"] for i in data["items"]] == ["ServiceNow Developer", "ITSM Analyst"]
    assert "unrelated" not in data and "scope_counts" not in data
    assert [i["id"] for i in alice.get("/api/jobs/for-you?source=naukri").json()["data"]["items"]] == [str(maybe.id)]
    assert alice.get(f"/api/jobs/for-you/{fits.id}").json()["data"]["title"] == "ServiceNow Developer"
    _send(agent, "POST", f"/api/staff/candidates/{alice.user.id}/jobs/{maybe.id}/remove", {"reason": "Wrong stack"})
    assert [i["id"] for i in alice.get("/api/jobs/for-you").json()["data"]["items"]] == [str(fits.id)]
    assert alice.get(f"/api/jobs/for-you/{maybe.id}").status_code == 404
