import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.core.pagination import PageParams, page_params, page_response, paginate
from backend.app.models import Job, User
from backend.app.schemas.activity import ApplicationBrief, JobDetailWithApplication, JobWithApplication
from backend.app.services import application_service, job_match
from automation.options import WORK_SETTINGS

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/catalogue", summary="Canonical job catalogue")
def search_catalogue(
    q: str | None = Query(None, max_length=200),
    company: str | None = Query(None, max_length=255),
    country: str | None = Query(None, max_length=80),
    city: str | None = Query(None, max_length=120),
    skill: str | None = Query(None, max_length=80),
    employment_type: str | None = Query(None, max_length=32),
    work_setting: str | None = Query(None, max_length=32),
    salary_min: int | None = Query(None, ge=0, le=10_000_000),
    salary_max: int | None = Query(None, ge=0, le=10_000_000),
    source: str | None = Query(None, max_length=32),
    status: str | None = Query(None, max_length=32),
    page: PageParams = Depends(page_params),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    del user
    stmt = job_match.catalogue_query(
        q=q, company=company, country=country, city=city, skill=skill, employment_type=employment_type,
        work_setting=work_setting, salary_min=salary_min, salary_max=salary_max, source=source, status=status,
    )
    items, total = paginate(db, stmt, page)
    return ok(page_response([job_match.public_job(job) for job in items], total, page))


@router.get("/catalogue/{job_id}", summary="One canonical catalogue job")
def catalogue_job(job_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    del user
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None or job.verification_status == "needs_review":
        raise AppError("NOT_FOUND", "Job not found", 404)
    return ok(job_match.public_job(job))


@router.get("/matches", summary="Matches for the signed-in candidate")
def list_matches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok({"items": job_match.list_matches(db, user.id)})


@router.post("/matches/refresh", summary="Refresh matches for the signed-in candidate")
def refresh_matches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = job_match.refresh_matches(db, user)
    db.commit()
    return ok({"generated": count})


@router.get("/matches/{match_id}", summary="One match belonging to the signed-in candidate")
def get_match(match_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return ok(job_match.get_match(db, user.id, match_id))


def _with_application(app, schema: type[JobWithApplication] | type[JobDetailWithApplication]) -> dict:
    job_fields = {name: getattr(app.job, name) for name in schema.model_fields if name != "application"}
    return schema(**job_fields, application=ApplicationBrief.model_validate(app)).model_dump(mode="json")


@router.get("", summary="Jobs your automation has encountered (newest first)")
def list_jobs(q: str | None = Query(None, max_length=200), company: str | None = Query(None, max_length=255),
              work_setting: str | None = Query(None, description=", ".join(WORK_SETTINGS)),
              page: PageParams = Depends(page_params), user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    stmt = application_service.jobs_query(user.id, q=q, company=company, work_setting=work_setting)
    items, total = paginate(db, stmt, page)
    return ok(page_response([_with_application(a, JobWithApplication) for a in items], total, page))


@router.get("/{job_id}", summary="One job, if your automation encountered it")
def get_job(job_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    app = application_service.get_job(db, user.id, job_id)
    return ok(_with_application(app, JobDetailWithApplication))
