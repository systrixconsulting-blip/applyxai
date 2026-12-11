"""Agent view of a candidate's jobs, applications, interviews and offers."""

import uuid

from sqlalchemy import select

from backend.app.models import Application, ApplicationStatus, Job, User
from backend.tests.conftest import csrf_headers
from backend.tests.test_job_brief import agent, alice  # noqa: F401  (shared fixtures)


def _job(db, title, company="Acme", **extra):
    job = Job(
        platform="naukri", external_id=uuid.uuid4().hex[:12], title=title, company=company, city="Bengaluru",
        job_url=f"https://example.test/{uuid.uuid4().hex[:6]}", listing_status="active", **extra,
    )
    db.add(job)
    db.flush()
    return job


def _send(client, method, path, body=None):
    return client.request(method, path, json=body, headers=csrf_headers(client))


def test_jobs_tab_lists_the_catalogue_with_search_and_paging(alice, agent, db):
    for i in range(5):
        _job(db, f"ServiceNow Admin {i}", company="Acme")
    _job(db, "Java Developer", company="Globex")
    db.commit()
    base = f"/api/staff/candidates/{alice.user.id}/jobs"
    data = agent.get(base, params={"page_size": 4, "scope": "all"}).json()["data"]
    assert data["total"] == 6 and len(data["items"]) == 4
    # A job that names no employer carries its board name as company; that is a source, never shown as a company.
    _job(db, "Opening For CNC Setter", company="Naukri")
    db.commit()
    unnamed = agent.get(base, params={"q": "cnc", "scope": "all"}).json()["data"]["items"][0]
    assert unnamed["company"] == "" and unnamed["source"] == "naukri"
    found = agent.get(base, params={"q": "globex", "scope": "all"}).json()["data"]
    assert [j["title"] for j in found["items"]] == ["Java Developer"]
    assert found["items"][0]["source"] == "naukri" and found["items"][0]["application_status"] is None
    assert found["items"][0]["apply_via"] == "link"

    mail_job = _job(
        db, "HR emailed opening",
        published_contacts=[{"name": "HR", "email": "hr@acme.example", "phone": "", "value": ""}],
    )
    db.commit()
    mail_row = agent.get(base, params={"q": "emailed", "scope": "all"}).json()["data"]["items"][0]
    assert mail_row["id"] == str(mail_job.id) and mail_row["apply_via"] == "both"


def test_applications_tab_lists_applications_with_interview_and_offer_counts(alice, agent, db):
    job = _job(db, "ServiceNow Admin")
    app = Application(user_id=alice.user.id, job_id=job.id, status=ApplicationStatus.APPLIED)
    db.add(app)
    db.commit()
    base = f"/api/staff/candidates/{alice.user.id}"
    rows = agent.get(f"{base}/applications").json()["data"]["items"]
    assert rows[0]["job_title"] == "ServiceNow Admin" and rows[0]["status"] == "applied"
    assert rows[0]["interviews"] == 0 and rows[0]["offers"] == 0

    made = _send(agent, "POST", f"{base}/interviews", {"application_id": str(app.id), "round_name": "Technical", "mode": "video"})
    assert made.status_code == 200, made.text
    assert made.json()["data"]["job_title"] == "ServiceNow Admin" and made.json()["data"]["company"] == "Acme"
    assert _send(agent, "POST", f"{base}/offers", {"application_id": str(app.id), "compensation": "18 LPA"}).status_code == 200
    rows = agent.get(f"{base}/applications").json()["data"]["items"]
    assert rows[0]["interviews"] == 1 and rows[0]["offers"] == 1


def test_interviews_can_be_added_edited_and_removed(alice, agent, db):
    base = f"/api/staff/candidates/{alice.user.id}/interviews"
    assert _send(agent, "POST", base, {"round_name": "HR"}).status_code == 422  # needs a job title or company
    made = _send(agent, "POST", base, {"job_title": "SRE", "company": "Globex", "scheduled_at": "2026-12-10T10:00:00+05:30"})
    assert made.status_code == 200, made.text
    item = made.json()["data"]
    assert item["status"] == "scheduled"
    edited = _send(agent, "PATCH", f"{base}/{item['id']}", {"job_title": "SRE", "company": "Globex", "status": "completed", "notes": "Went well"})
    assert edited.json()["data"]["status"] == "completed"
    assert [i["notes"] for i in agent.get(base).json()["data"]["items"]] == ["Went well"]
    assert _send(agent, "DELETE", f"{base}/{item['id']}").status_code == 200
    assert agent.get(base).json()["data"]["items"] == []


def test_offers_can_be_added_edited_and_removed(alice, agent, db):
    base = f"/api/staff/candidates/{alice.user.id}/offers"
    made = _send(agent, "POST", base, {"job_title": "SRE", "company": "Globex", "compensation": "20 LPA", "joining_on": "2027-01-05"})
    assert made.status_code == 200, made.text
    item = made.json()["data"]
    assert item["status"] == "offered" and item["joining_on"] == "2027-01-05"
    accepted = _send(agent, "PATCH", f"{base}/{item['id']}", {"job_title": "SRE", "company": "Globex", "status": "accepted"})
    assert accepted.json()["data"]["status"] == "accepted"
    assert _send(agent, "DELETE", f"{base}/{item['id']}").status_code == 200


def test_candidate_can_read_own_interviews_and_offers(alice, agent, db):
    base = f"/api/staff/candidates/{alice.user.id}"
    made_i = _send(agent, "POST", f"{base}/interviews", {
        "job_title": "SRE", "company": "Globex", "scheduled_at": "2026-12-10T10:00:00+05:30",
    })
    assert made_i.status_code == 200, made_i.text
    made_o = _send(agent, "POST", f"{base}/offers", {"job_title": "SRE", "company": "Globex", "compensation": "20 LPA"})
    assert made_o.status_code == 200, made_o.text

    interviews = alice.get("/api/pipeline/interviews").json()["data"]["items"]
    offers = alice.get("/api/pipeline/offers").json()["data"]["items"]
    assert len(interviews) == 1 and interviews[0]["job_title"] == "SRE"
    assert len(offers) == 1 and offers[0]["compensation"] == "20 LPA"


def test_an_application_from_another_candidate_is_rejected_and_unassigned_staff_are_blocked(alice, agent, db, make_user):
    other = db.scalar(select(User).where(User.email == "agent@example.com"))
    job = _job(db, "Other job")
    foreign = Application(user_id=other.id, job_id=job.id, status=ApplicationStatus.APPLIED)
    db.add(foreign)
    db.commit()
    base = f"/api/staff/candidates/{alice.user.id}/interviews"
    bad = _send(agent, "POST", base, {"application_id": str(foreign.id), "job_title": "x"})
    assert bad.status_code == 422
    assert agent.get(f"/api/staff/candidates/{uuid.uuid4()}/offers").status_code in {403, 404}
