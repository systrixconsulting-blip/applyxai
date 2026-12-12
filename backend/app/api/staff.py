"""Human internal employee APIs — /api/staff/* (not /api/internal/*)."""

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import require_platform_host, require_staff_member, require_staff_permission
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.core.pagination import PageParams, page_params
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import Application, ApplicationStatus, Job, StaffMember, User
from backend.app.schemas.job_brief import BriefReviewIn
from backend.app.schemas.live_interview import SupportMessageIn
from backend.app.schemas.monetization import StaffCandidateSummaryOut, StaffMeOut
from backend.app.schemas.pipeline import InterviewIn, OfferIn
from backend.app.services.company_names import board_names, employer_or_blank
from backend.app.services import (
    institute_ops_chat_service, job_brief_service, job_login_service, job_match,
    pipeline_service, staff_service, support_service,
)

router = APIRouter(prefix="/staff", tags=["staff"], dependencies=[Depends(require_platform_host)])

_READ = require_staff_permission("candidates.assigned.read")


@router.get("/me")
def staff_me(ctx: tuple[User, StaffMember] = Depends(require_staff_member)):
    user, member = ctx
    return ok(
        StaffMeOut(
            workspace="internal_agent",
            role=member.role.value,
            permissions=sorted(staff_service.effective_permissions(member)),
        ).model_dump(mode="json")
    )


@router.get("/candidates")
def list_candidates(
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    rows = staff_service.list_assigned_candidates(db, user.id)
    items = []
    for row in rows:
        candidate = db.get(User, row.candidate_user_id)
        if candidate is None:
            continue
        items.append(StaffCandidateSummaryOut(**staff_service.candidate_row(db, candidate, row)).model_dump(mode="json"))
    return ok({"items": items})


@router.get("/candidates/{candidate_id}")
def candidate_detail(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    data = staff_service.candidate_summary(db, user.id, candidate_id)
    return ok(StaffCandidateSummaryOut(**data).model_dump(mode="json"))


_OUTCOME_STATUSES = (ApplicationStatus.APPLIED, ApplicationStatus.SKIPPED, ApplicationStatus.FAILED)
_OUTCOME_LIMIT = 200


def _job_location(job: Job | None) -> str:
    return ", ".join(p for p in (job.city, job.country) if p) if job else ""


def _matches_with_jobs(db: Session, candidate_id: uuid.UUID) -> list[dict]:
    """Job matches, each tagged with the candidate's application outcome for that job.

    Jobs the candidate applied to, skipped, or failed on are included even when they are not among
    their top matches (``score`` is null for those), so outcome filters are never empty just because
    the job came from an automation run rather than the match engine. Only the outcome label is
    exposed: no answers, failure reasons, or documents.
    """
    items = job_match.list_matches(db, candidate_id)
    outcomes = {
        row.job_id: row for row in db.scalars(select(Application).where(Application.user_id == candidate_id))
    }
    matched_ids = {m["job_id"] for m in items}
    extra_apps = sorted(
        (row for row in outcomes.values() if row.job_id not in matched_ids and row.status in _OUTCOME_STATUSES),
        key=lambda row: row.updated_at or row.created_at, reverse=True,
    )[:_OUTCOME_LIMIT]
    wanted = list(matched_ids) + [row.job_id for row in extra_apps]
    jobs = {j.id: j for j in db.scalars(select(Job).where(Job.id.in_(wanted or [uuid.uuid4()])))}
    boards = board_names(db)
    for item in items:
        job = jobs.get(item["job_id"])
        item["job_title"] = job.title if job else ""
        item["job_company"] = employer_or_blank(job.company, boards) if job else ""
        item["job_location"] = _job_location(job)
        item["job_url"] = job.job_url if job else ""
        item["job_source"] = job.platform if job else ""
        item["searched_at"] = job.discovered_at if job is not None else item.get("matched_at")
        app = outcomes.get(item["job_id"])
        item["application_status"] = app.status.value if app else None
    for app in extra_apps:
        job = jobs.get(app.job_id)
        items.append({
            "id": app.id, "candidate_id": candidate_id, "job_id": app.job_id,
            "job_title": job.title if job else "", "job_company": employer_or_blank(job.company, boards) if job else "",
            "job_location": _job_location(job), "job_url": job.job_url if job else "",
            "score": None, "confidence": "", "comparable_count": 0, "dimensions_evaluated": 0,
            "matched_skills": [], "missing_skills": [], "positive_matches": [], "mismatches": [],
            "missing_information": [], "explanation": "", "matched_at": None,
            "job_source": job.platform if job else "",
            "searched_at": job.discovered_at if job is not None else None,
            "application_status": app.status.value,
        })
    return items


@router.get("/candidates/{candidate_id}/matches")
def candidate_matches(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    return ok({"items": _matches_with_jobs(db, candidate_id)})


@router.post("/candidates/{candidate_id}/matches/refresh")
def refresh_candidate_matches(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    """Re-run job matching for an assigned candidate from their current profile."""
    user, _member = ctx
    count = job_match.refresh_for_staff(db, user.id, candidate_id)
    db.commit()
    return ok({"refreshed": count, "items": _matches_with_jobs(db, candidate_id)})


@router.get("/candidates/{candidate_id}/brief", summary="Job brief, journey state and searches for an assigned candidate")
def candidate_brief(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    data = job_brief_service.agent_overview(db, user, candidate_id)
    db.commit()
    return ok(data)


@router.post("/candidates/{candidate_id}/brief/review", summary="Verify, ask to clarify, pause or resume a job brief")
def review_candidate_brief(
    candidate_id: uuid.UUID,
    body: BriefReviewIn,
    background: BackgroundTasks,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, _member = ctx
    limiter.hit("120/hour", "agent-brief-review", str(user.id))
    return ok(job_brief_service.agent_review(
        db, user, candidate_id, decision=body.decision, note=body.note, expected_version=body.expected_version,
        background=background,
    ))


@router.post("/candidates/{candidate_id}/brief/search", summary="Run the job search for an assigned candidate")
def run_candidate_search(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, _member = ctx
    limiter.hit("30/hour", "agent-brief-search", str(user.id))
    return ok(job_brief_service.run_search(db, user, candidate_id))


@router.post("/candidates/{candidate_id}/brief/approve-and-run", summary="Approve the candidate brief and match the jobs catalogue")
def approve_and_run_candidate_search(
    candidate_id: uuid.UUID,
    background: BackgroundTasks,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
    scrape_boards: bool = Query(False, description="Force live board scrape; default matches catalogue only"),
):
    """By default matches the shared listings catalogue. Pass scrape_boards=true to force a live board fan-out."""
    user, _member = ctx
    limiter.hit("30/hour", "agent-brief-search", str(user.id))
    return ok(
        job_brief_service.approve_and_run(
            db, user, candidate_id, background=background, scrape_boards=scrape_boards,
        )
    )


@router.get("/candidates/{candidate_id}/logins", summary="Which job-site logins an assigned candidate has added")
def candidate_logins(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    # Status only: neither the password nor the user name is returned to staff.
    return ok({"items": job_login_service.list_for_agent(db, user, candidate_id)})


class AgentLoginIn(BaseModel):
    site_key: str = Field(min_length=1, max_length=48)
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(default="", max_length=256)


class ConnectedIn(BaseModel):
    connected: bool = True


_FULFIL = require_staff_permission("fulfilment.tasks")


@router.put("/candidates/{candidate_id}/logins", summary="Store the login of an account the agent created for the candidate")
def save_candidate_login(
    candidate_id: uuid.UUID,
    body: AgentLoginIn,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, _member = ctx
    limiter.hit("60/hour", "agent-job-login-save", str(user.id))
    items = job_login_service.save_for_agent(
        db, user, candidate_id, site_key=body.site_key, username=body.username, password=body.password,
    )
    return ok({"items": items})


@router.post("/candidates/{candidate_id}/logins/{site_key}/test", summary="Sign in once to check the stored login works")
def test_candidate_login(
    candidate_id: uuid.UUID,
    site_key: str,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, _member = ctx
    limiter.hit("30/hour", "agent-job-login-test", str(user.id))
    return ok({"items": job_login_service.test_login(db, user, candidate_id, site_key)})


@router.post("/candidates/{candidate_id}/logins/{site_key}/connected", summary="Confirm by hand that a login works or does not")
def confirm_candidate_login(
    candidate_id: uuid.UUID,
    site_key: str,
    body: ConnectedIn,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok({"items": job_login_service.set_connected(db, user, candidate_id, site_key, body.connected)})


@router.post(
    "/candidates/{candidate_id}/logins/{site_key}/auto-signup",
    summary="Start automated board account creation (strong password → vault; OTP via Gmail or chat)",
)
def auto_signup_candidate_login(
    candidate_id: uuid.UUID,
    site_key: str,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    from backend.app.services import job_signup_service

    user, _member = ctx
    limiter.hit("20/hour", "agent-job-auto-signup", str(user.id))
    job = job_signup_service.enqueue(db, user, candidate_id, site_key)
    items = job_login_service.list_for_agent(db, user, candidate_id)
    return ok({"job": job, "items": items})


@router.get("/candidates/{candidate_id}/signup-jobs", summary="Auto-signup job status for this candidate")
def list_signup_jobs(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    from backend.app.services import job_signup_service

    user, _member = ctx
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    return ok({"items": job_signup_service.list_jobs(db, candidate_id)})


@router.post(
    "/candidates/{candidate_id}/logins/{site_key}/auto-signup/retry",
    summary="Retry or continue auto-signup (polls email OTP when waiting)",
)
def retry_auto_signup(
    candidate_id: uuid.UUID,
    site_key: str,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    from backend.app.services import job_signup_service

    user, _member = ctx
    limiter.hit("30/hour", "agent-job-auto-signup-retry", str(user.id))
    job = job_signup_service.retry(db, user, candidate_id, site_key)
    items = job_login_service.list_for_agent(db, user, candidate_id)
    return ok({"job": job, "items": items})


@router.post(
    "/candidates/{candidate_id}/profile-sync/start",
    status_code=201,
    summary="Start server LinkedIn profile sync for an assigned candidate",
)
def start_candidate_profile_sync(
    candidate_id: uuid.UUID,
    body: dict | None = None,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    from backend.app.services import automation_service

    user, _member = ctx
    limiter.hit("20/hour", "agent-profile-sync-start", str(user.id))
    run = automation_service.start_profile_sync_for_candidate(db, user, candidate_id, options=body or {})
    db.commit()
    return ok(automation_service.run_out(run))


@router.post(
    "/candidates/{candidate_id}/logins/{site_key}/profile-fill",
    summary="Fill job-site account from Master Profile (server Playwright)",
)
def fill_candidate_site_profile(
    candidate_id: uuid.UUID,
    site_key: str,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    from backend.app.services import job_site_profile_fill_service

    user, _member = ctx
    limiter.hit("30/hour", "agent-profile-fill", str(user.id))
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    result = job_site_profile_fill_service.enqueue_fill(db, candidate_id, site_key, started_by=user.id)
    db.commit()
    return ok(result)


@router.get(
    "/candidates/{candidate_id}/profile-completions",
    summary="Per-site Master Profile → account completeness for a candidate",
)
def candidate_profile_completions(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    from backend.app.services import job_site_profile_fill_service

    user, _member = ctx
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    return ok(job_site_profile_fill_service.report_for_candidate(db, candidate_id))


@router.get("/candidates/{candidate_id}/jobs", summary="Every job the searches found, with this candidate's score and outcome")
def candidate_jobs(
    candidate_id: uuid.UUID,
    q: str | None = None,
    verdict: str | None = None,
    scope: str = "relevant",
    source: str | None = None,
    application: str | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    sort: str = "match",
    params: PageParams = Depends(page_params),
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.list_jobs(
        db, user.id, candidate_id, params, q, verdict,
        scope=scope, source=source or None, application=application or None, min_score=min_score, sort=sort,
    ))


class JobRemoveIn(BaseModel):
    reason: str = Field(default="", max_length=255)


@router.post("/candidates/{candidate_id}/jobs/remove-unrelated", summary="Remove every job that does not fit the candidate's brief")
def candidate_remove_unrelated(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.remove_unrelated(db, user.id, candidate_id))


@router.post("/candidates/{candidate_id}/jobs/{job_id}/remove", summary="Take a job off this candidate's list")
def candidate_job_remove(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    body: JobRemoveIn,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.remove_job(db, user.id, candidate_id, job_id, body.reason))


@router.post("/candidates/{candidate_id}/jobs/{job_id}/restore", summary="Put a removed job back on this candidate's list")
def candidate_job_restore(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.restore_job(db, user.id, candidate_id, job_id))


@router.get("/candidates/{candidate_id}/search-runs/{run_id}/jobs", summary="The jobs one search run looked at, best match first")
def candidate_run_jobs(
    candidate_id: uuid.UUID,
    run_id: uuid.UUID,
    q: str | None = None,
    matched: bool = False,
    params: PageParams = Depends(page_params),
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.run_jobs(db, user.id, candidate_id, run_id, params, q, matched))


class JobDecisionIn(BaseModel):
    note: str = Field(default="", max_length=500)


@router.get("/candidates/{candidate_id}/jobs/{job_id}", summary="One job in full, with the strict genuine / doubt / scam check")
def candidate_job_detail(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.job_detail(db, user.id, candidate_id, job_id))


@router.post("/candidates/{candidate_id}/jobs/{job_id}/verify", summary="Read the posting again and re-run the strict check")
def candidate_job_verify(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok(pipeline_service.verify_job_now(db, user.id, candidate_id, job_id))


@router.post("/candidates/{candidate_id}/jobs/{job_id}/approve", summary="Approve a doubtful job, then prepare the resume and apply")
def candidate_job_approve(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    body: JobDecisionIn,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    from backend.app.services import job_verification_service

    job_brief_service.assert_candidate_assignment(db, user.id, candidate_id)
    job_verification_service.decide(db, user.id, job_id, "approved", body.note)
    db.commit()
    result = job_brief_service.apply_for_candidate(db, user, candidate_id, job_id)
    return ok({"result": result, "job": pipeline_service.job_detail(db, user.id, candidate_id, job_id)})


@router.post("/candidates/{candidate_id}/jobs/{job_id}/reject", summary="Reject a job: it stays blocked from applying")
def candidate_job_reject(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    body: JobDecisionIn,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    from backend.app.services import job_verification_service

    job_brief_service.assert_candidate_assignment(db, user.id, candidate_id)
    job_verification_service.decide(db, user.id, job_id, "rejected", body.note)
    db.commit()
    return ok({"job": pipeline_service.job_detail(db, user.id, candidate_id, job_id)})


@router.post("/candidates/{candidate_id}/jobs/{job_id}/apply", summary="Prepare the resume and apply now (genuine or approved jobs only)")
def candidate_job_apply(
    candidate_id: uuid.UUID,
    job_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_FULFIL),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    result = job_brief_service.apply_for_candidate(db, user, candidate_id, job_id)
    return ok({"result": result, "job": pipeline_service.job_detail(db, user.id, candidate_id, job_id)})


@router.get("/candidates/{candidate_id}/applications", summary="Applications for an assigned candidate")
def candidate_applications(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok({"items": pipeline_service.list_applications(db, user.id, candidate_id)})


@router.get("/candidates/{candidate_id}/interviews", summary="Interviews tracked for an assigned candidate")
def candidate_interviews(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok({"items": pipeline_service.list_interviews(db, user.id, candidate_id)})


@router.post("/candidates/{candidate_id}/interviews", summary="Record an interview")
def add_candidate_interview(
    candidate_id: uuid.UUID,
    body: InterviewIn,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    out = pipeline_service.save_interview(db, user.id, candidate_id, body.model_dump())
    db.commit()
    return ok(out)


@router.patch("/candidates/{candidate_id}/interviews/{interview_id}", summary="Update an interview")
def update_candidate_interview(
    candidate_id: uuid.UUID,
    interview_id: uuid.UUID,
    body: InterviewIn,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    out = pipeline_service.save_interview(db, user.id, candidate_id, body.model_dump(), interview_id)
    db.commit()
    return ok(out)


@router.delete("/candidates/{candidate_id}/interviews/{interview_id}", summary="Remove an interview")
def delete_candidate_interview(
    candidate_id: uuid.UUID,
    interview_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    pipeline_service.delete_entry(db, user.id, candidate_id, "interview", interview_id)
    db.commit()
    return ok({"deleted": True})


@router.get("/candidates/{candidate_id}/offers", summary="Offers tracked for an assigned candidate")
def candidate_offers(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    return ok({"items": pipeline_service.list_offers(db, user.id, candidate_id)})


@router.post("/candidates/{candidate_id}/offers", summary="Record an offer")
def add_candidate_offer(
    candidate_id: uuid.UUID,
    body: OfferIn,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    out = pipeline_service.save_offer(db, user.id, candidate_id, body.model_dump())
    db.commit()
    return ok(out)


@router.patch("/candidates/{candidate_id}/offers/{offer_id}", summary="Update an offer")
def update_candidate_offer(
    candidate_id: uuid.UUID,
    offer_id: uuid.UUID,
    body: OfferIn,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    out = pipeline_service.save_offer(db, user.id, candidate_id, body.model_dump(), offer_id)
    db.commit()
    return ok(out)


@router.delete("/candidates/{candidate_id}/offers/{offer_id}", summary="Remove an offer")
def delete_candidate_offer(
    candidate_id: uuid.UUID,
    offer_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    pipeline_service.delete_entry(db, user.id, candidate_id, "offer", offer_id)
    db.commit()
    return ok({"deleted": True})


@router.get("/chats", summary="Inbox of chats with assigned candidates")
def chat_inbox(ctx: tuple[User, StaffMember] = Depends(_READ), db: Session = Depends(get_db)):
    user, _member = ctx
    return ok({"items": support_service.agent_inbox(db, user)})


@router.get("/candidates/{candidate_id}/chat", summary="Chat with an assigned candidate")
def candidate_chat(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    user, _member = ctx
    data = support_service.agent_thread(db, user, candidate_id)
    db.commit()
    return ok(data)


@router.post("/candidates/{candidate_id}/chat", summary="Send a message to an assigned candidate")
def send_candidate_chat(
    candidate_id: uuid.UUID,
    body: SupportMessageIn,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, _member = ctx
    limiter.hit("120/hour", "agent-chat", str(user.id))
    result = support_service.post_agent_message(
        db, user, candidate_id, body.body, secret=getattr(body, "secret", False),
    )
    db.commit()
    return ok(result)


@router.get("/institute-ops/inbox", summary="Institute agent-channel inbox")
def institute_ops_inbox(ctx: tuple[User, StaffMember] = Depends(_READ), db: Session = Depends(get_db)):
    _user, _member = ctx
    return ok({"items": institute_ops_chat_service.inbox_for_channel(db, "agent")})


@router.get("/institute-ops/{institute_id}", summary="Agent chat with one institute")
def institute_ops_thread(
    institute_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
):
    _user, _member = ctx
    from backend.app.models import Institute

    institute = db.get(Institute, institute_id)
    if institute is None:
        raise AppError("NOT_FOUND", "Institute not found.", 404)
    data = institute_ops_chat_service.thread_payload(db, institute, "agent")
    db.commit()
    return ok(data)


@router.post("/institute-ops/{institute_id}", summary="Agent replies to an institute")
def institute_ops_send(
    institute_id: uuid.UUID,
    body: SupportMessageIn,
    ctx: tuple[User, StaffMember] = Depends(_READ),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    user, _member = ctx
    limiter.hit("120/hour", "agent-institute-ops", str(user.id))
    result = institute_ops_chat_service.post_platform_message(
        db, institute_id=institute_id, channel="agent", sender="agent", actor=user, body=body.body,
    )
    db.commit()
    return ok(result)


# --- MP-S5 dual-system: Candidate Service Management (Internal Agent) ---

_SERVICE_READ = require_staff_permission("candidates.service_mode.read")
_SERVICE_WRITE = require_staff_permission("candidates.service_mode.write")


class ServiceModeAssignIn(BaseModel):
    operating_mode: Literal["STANDARD", "HYBRID", "WORKFORCE"]
    reason: str = Field(min_length=3, max_length=2000)
    enabled_workers: list[str] | None = None
    candidate_budget_usd_monthly: float | None = Field(default=None, ge=0)
    autonomy_level: str | None = None
    workforce_eligible: bool | None = None


class ServicePauseIn(BaseModel):
    paused: bool = True


@router.get("/candidates/{candidate_id}/service-mode", summary="View candidate operating mode configuration")
def get_service_mode(
    candidate_id: uuid.UUID,
    ctx: tuple[User, StaffMember] = Depends(_SERVICE_READ),
    db: Session = Depends(get_db),
):
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.models.ai_workforce import AiQualityReview, AiApproval, AiPortalRegistrationAttempt, AiTask
    from backend.app.core.config import settings as app_settings

    user, _member = ctx
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    cfg = mode_svc.ensure_config(db, candidate_id)
    history = mode_svc.list_assignment_history(db, candidate_id, limit=20)
    pending_approvals = db.scalars(
        select(AiApproval).where(AiApproval.candidate_user_id == candidate_id, AiApproval.status == "pending")
    ).all()
    qc = db.scalars(
        select(AiQualityReview).where(AiQualityReview.candidate_user_id == candidate_id).order_by(AiQualityReview.created_at.desc()).limit(20)
    ).all()
    portals = db.scalars(
        select(AiPortalRegistrationAttempt).where(AiPortalRegistrationAttempt.candidate_user_id == candidate_id).order_by(AiPortalRegistrationAttempt.created_at.desc()).limit(20)
    ).all()
    tasks = db.scalars(
        select(AiTask).where(AiTask.candidate_user_id == candidate_id).order_by(AiTask.created_at.desc()).limit(40)
    ).all()
    snap = provider.provider_runtime_snapshot(db)
    usage = provider.month_usage_summary(db, candidate_user_id=candidate_id)
    return ok(
        {
            "config": mode_svc.config_snapshot(cfg),
            "history": [
                {
                    "id": str(h.id),
                    "previous_mode": h.previous_mode,
                    "new_mode": h.new_mode,
                    "reason": h.reason,
                    "config_revision": h.config_revision,
                    "created_at": h.created_at.isoformat() if h.created_at else None,
                }
                for h in history
            ],
            "pending_approvals": [{"id": str(a.id), "action_type": a.action_type, "status": a.status} for a in pending_approvals],
            "quality_findings": [
                {"id": str(r.id), "decision": r.decision, "stage": r.stage, "warnings": r.warnings} for r in qc
            ],
            "portal_readiness": [
                {"id": str(p.id), "portal_key": p.portal_key, "account_state": p.account_state, "mock": p.mock} for p in portals
            ],
            "worker_activity": [
                {"id": str(t.id), "task_type": t.task_type, "status": t.status, "workflow_id": str(t.workflow_id)} for t in tasks
            ],
            "provider": {
                "execution_mode": snap.get("execution_mode"),
                "live_flag": snap.get("live_flag"),
                "workforce_compatible": snap.get("workforce_compatible"),
                "global_budget_usd_monthly": snap.get("global_budget_usd_monthly"),
            },
            "usage": usage,
            "budget_policy": {
                "candidate_budget_usd_monthly": float(cfg.candidate_budget_usd_monthly or 0),
                "global_budget_usd_monthly": float(app_settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0),
                "note": "IA may allocate candidate budget only within the administrator global ceiling.",
            },
        }
    )


@router.post("/candidates/{candidate_id}/service-mode", summary="Assign candidate operating mode")
def assign_service_mode(
    candidate_id: uuid.UUID,
    body: ServiceModeAssignIn,
    ctx: tuple[User, StaffMember] = Depends(_SERVICE_WRITE),
    db: Session = Depends(get_db),
):
    from backend.app.services import ai_workforce_mode as mode_svc

    user, member = ctx
    staff_service.require_permission(member, "candidates.service_mode.write")
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    cfg = mode_svc.assign_operating_mode(
        db,
        candidate_user_id=candidate_id,
        operating_mode=body.operating_mode,
        assigned_by_user_id=user.id,
        reason=body.reason,
        enabled_workers=body.enabled_workers,
        candidate_budget_usd_monthly=body.candidate_budget_usd_monthly,
        autonomy_level=body.autonomy_level,
        workforce_eligible=body.workforce_eligible,
        responsible_internal_agent_id=user.id,
    )
    db.commit()
    return ok(mode_svc.config_snapshot(cfg))


@router.post("/candidates/{candidate_id}/service-mode/pause", summary="Pause or resume workforce execution")
def pause_service_mode(
    candidate_id: uuid.UUID,
    body: ServicePauseIn,
    ctx: tuple[User, StaffMember] = Depends(_SERVICE_WRITE),
    db: Session = Depends(get_db),
):
    from backend.app.services import ai_workforce_mode as mode_svc

    user, _member = ctx
    staff_service.assert_candidate_assignment(db, user.id, candidate_id)
    cfg = mode_svc.pause_execution(db, candidate_user_id=candidate_id, paused=body.paused, actor_user_id=user.id)
    db.commit()
    return ok(mode_svc.config_snapshot(cfg))
