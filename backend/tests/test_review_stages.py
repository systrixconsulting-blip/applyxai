from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.app.core.errors import AppError
from backend.app.models import Job
from backend.app.services import application_preparation_service as prep
from backend.app.services import job_verification_service as jv
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)
from backend.tests.test_job_verification import FULL_JD, _job


def _row(status):
    return SimpleNamespace(status=status)


@pytest.mark.parametrize(
    "status, app_status, run_status, verification, expected",
    [
        ("agent_review_pending", None, None, None, "review"),
        ("agent_approved", None, None, None, "ready"),
        ("agent_approved", None, "running", None, "applying"),
        ("agent_approved", "applied", None, None, "applied"),
        ("agent_approved", None, "submitted", None, "applied"),
        ("candidate_approved", None, None, None, "with_candidate"),
        ("on_hold", None, None, None, "closed"),
        ("agent_review_pending", None, None, {"blocked": True}, "blocked"),
        ("on_hold", "applied", None, {"blocked": True}, "applied"),
    ],
)
def test_stage_of(status, app_status, run_status, verification, expected):
    assert prep.stage_of(_row(status), application_status=app_status, run_status=run_status, verification=verification) == expected


def test_queue_items_carry_stage_verification_and_score(alice, agent, db):  # noqa: F811
    job = _job(db, description=FULL_JD)
    db.commit()
    row = prep.create_draft(db, alice.user, job.id, "k-stage")
    db.commit()
    items = [i for i in prep.list_for_agent(db, agent.user) if i["id"] == str(row.id) or i["id"] == row.id]
    assert items and items[0]["stage"] == "with_candidate"
    assert items[0]["verification"]["status"] == "genuine"
    assert prep.get_for_agent(db, agent.user, row.id)["stage"] == "with_candidate"


def test_a_package_for_a_job_that_turned_scam_cannot_be_approved(alice, agent, db):  # noqa: F811
    job = _job(db, description=FULL_JD)
    db.commit()
    row = prep.create_draft(db, alice.user, job.id, "k-late-scam")
    db.commit()
    job.description = FULL_JD + " Pay a registration fee Rs 999 to confirm."
    db.commit()
    with pytest.raises(AppError) as exc:
        prep._agent_clears_job(db, agent.user, row)
    assert exc.value.code == "JOB_BLOCKED_SCAM"
    assert isinstance(db.get(Job, job.id), Job)


def test_approving_a_package_records_the_agents_call_on_a_doubtful_job(alice, agent, db):  # noqa: F811
    job = _job(db, description="")
    db.commit()
    row = prep.create_draft(db, alice.user, job.id, "k-doubt-approve")
    db.commit()
    prep._agent_clears_job(db, agent.user, row)
    assert jv.view(jv.verify_job(db, job))["status"] == "approved"
