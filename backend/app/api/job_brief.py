"""Candidate side of the job-search journey: custom questions -> job brief -> standing consent."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import User
from backend.app.schemas.job_brief import AutoApplyIn, ConfirmQuestionsIn, JobBriefIn
from backend.app.services import job_brief_service as svc
from backend.app.services import support_service

router = APIRouter(prefix="/job-brief", tags=["job-brief"])


@router.get("", summary="Your job-search journey: steps, brief and recent agent searches")
def get_journey(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = svc.journey(db, user)
    db.commit()
    return ok(data)


@router.get("/agent", summary="Your assigned Internal Agent, if any")
def get_agent(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    agents = support_service.agent_names(db, user.id)
    return ok({"agents": agents, "agent_assigned": bool(agents)})


@router.get("/sources", summary="Job sources you can pick for your brief")
def list_sources(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": svc.available_sources(db)})


@router.post("/questions/confirm", summary="Confirm your custom questions are complete")
def confirm_questions(
    body: ConfirmQuestionsIn | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    return ok(svc.confirm_questions(db, user, leave_unanswered=bool(body and body.leave_unanswered)))


@router.post("/suggest", summary="Draft brief values from your resume and master profile (not saved)")
def suggest_brief(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("10/hour", "job-brief-suggest", str(user.id))
    return ok(svc.suggest_from_resume(db, user))


@router.put("", summary="Save your job brief (the exact job requirement)")
def save_brief(body: JobBriefIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.save_brief(db, user, body))


@router.post("/submit", summary="Send your job brief to your agent for cross-checking")
def submit_brief(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("20/hour", "job-brief-submit", str(user.id))
    return ok(svc.submit_brief(db, user))


@router.put("/auto-apply", summary="Give or revoke standing consent for automatic applying")
def set_auto_apply(body: AutoApplyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(svc.set_auto_apply(
        db, user, enabled=body.enabled, consent=body.consent, min_score=body.min_score, daily_cap=body.daily_cap,
    ))
