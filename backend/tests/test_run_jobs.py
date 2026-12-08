from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.models import JobMatch, JobSearchRun
from backend.app.services import job_brief_service
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)
from backend.tests.test_job_verification import FULL_JD, _job, no_network  # noqa: F401  (autouse fixture)


def _match(alice, job, score):  # noqa: F811
    return JobMatch(user_id=alice.user.id, job_id=job.id, score=score, matched_at=datetime.now(timezone.utc))


def _run(db, alice, **over):  # noqa: F811
    brief = job_brief_service.ensure_brief(db, alice.user)
    brief.min_score = 60
    run = JobSearchRun(
        user_id=alice.user.id, brief_id=brief.id, status="completed", scanned=3, matched=1, results=over.pop("results", []), **over,
    )
    db.add(run)
    db.commit()
    return run


def test_a_run_lists_every_job_it_searched_best_match_first(alice, agent, db):  # noqa: F811
    best = _job(db, title="Backend Engineer", company="Acme Payments")
    low = _job(db, title="Sales Associate", company="Globex", description="")
    unscored = _job(db, title="QA Analyst", company="Initech")
    db.add_all([
        _match(alice, best, 82), _match(alice, low, 31),
    ])
    db.commit()
    run = _run(db, alice, results=[{"job_id": str(best.id), "outcome": "prepared", "reason": "Package ready", "preparation_id": None}])
    data = agent.get(f"/api/staff/candidates/{alice.user.id}/search-runs/{run.id}/jobs").json()["data"]
    assert [i["title"] for i in data["items"]] == ["Backend Engineer", "Sales Associate", "QA Analyst"]
    assert data["counts"] == {"all": 3, "matched": 1} and data["run"]["min_score"] == 60
    top = data["items"][0]
    assert top["matched"] is True and top["outcome"] == "prepared" and top["verification"]["status"] == "genuine"
    assert data["items"][1]["matched"] is False and data["items"][2]["score"] is None
    assert unscored.id


def test_filters_and_paging(alice, agent, db):  # noqa: F811
    for n in range(5):
        job = _job(db, title=f"Engineer {n}", company="Acme Payments")
        db.add(_match(alice, job, 70 + n))
    other = _job(db, title="Barista", company="Cafe Co", description=FULL_JD)
    db.commit()
    run = _run(db, alice)
    base = f"/api/staff/candidates/{alice.user.id}/search-runs/{run.id}/jobs"
    matched = agent.get(base + "?matched=true&page_size=2&page=2").json()["data"]
    assert matched["total"] == 5 and len(matched["items"]) == 2
    found = agent.get(base + "?q=barista").json()["data"]
    assert [i["id"] for i in found["items"]] == [str(other.id)]


def test_jobs_found_after_the_run_started_are_not_part_of_it(alice, agent, db):  # noqa: F811
    old = _job(db, title="Old Posting")
    late = _job(db, title="Late Posting")
    run = _run(db, alice)
    old.discovered_at = run.created_at - timedelta(hours=1)
    late.discovered_at = run.created_at + timedelta(hours=1)
    db.commit()
    titles = [i["title"] for i in agent.get(f"/api/staff/candidates/{alice.user.id}/search-runs/{run.id}/jobs").json()["data"]["items"]]
    assert "Old Posting" in titles and "Late Posting" not in titles


def test_another_candidates_run_is_not_reachable(alice, agent, db, make_user):  # noqa: F811
    run = _run(db, alice)
    assert agent.get(f"/api/staff/candidates/{alice.user.id}/search-runs/00000000-0000-0000-0000-000000000000/jobs").status_code == 404
    assert run.id
