"""Candidate job-site logins (LinkedIn, Naukri and others). Passwords are write-only."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.models import User
from backend.app.services import job_login_service as svc

router = APIRouter(prefix="/job-logins", tags=["job-logins"])


class LoginIn(BaseModel):
    site_key: str = Field(min_length=1, max_length=48)
    site_name: str = Field(default="", max_length=80)
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(default="", max_length=256)


@router.get("", summary="Your saved job-site logins (passwords are never returned)")
def list_logins(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": svc.list_for_candidate(db, user)})


@router.put("", summary="Save a job-site login. The password is stored encrypted")
def save_login(
    body: LoginIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    limiter.hit("40/hour", "job-login-save", str(user.id))
    items = svc.save(db, user, site_key=body.site_key, site_name=body.site_name, username=body.username, password=body.password)
    return ok({"items": items})


@router.delete("/{site_key}", summary="Remove a saved job-site login")
def delete_login(site_key: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": svc.remove(db, user, site_key)})


@router.get("/profile-completions", summary="Per-site Master Profile → account completeness")
def profile_completions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from backend.app.services import job_site_profile_fill_service

    return ok(job_site_profile_fill_service.report_for_candidate(db, user.id))


@router.post("/{site_key}/profile-fill", summary="Fill this job-site account from your Master Profile")
def profile_fill(
    site_key: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    from backend.app.services import job_site_profile_fill_service

    limiter.hit("20/hour", "job-login-profile-fill", str(user.id))
    result = job_site_profile_fill_service.enqueue_fill(db, user.id, site_key, started_by=user.id)
    db.commit()
    return ok(result)
