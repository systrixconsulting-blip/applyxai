"""Internal Agent (staff) portals — paste intake, account tasks, Gmail custody, mail-apply."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_user, require_platform_host, require_staff_member
from backend.app.core.database import get_db
from backend.app.core.errors import AppError, ok
from backend.app.models import ApplicationEmailLog, EmployerPortal, Job, JobSiteLogin, PortalAccountTask, Resume, User
from backend.app.services import browser_pool_service, company_trust_service, gmail_vault_service, mail_apply_service, mailbox_service, portal_service, resume_service, staff_service, telegram_service
from backend.app.services.platform_settings_service import encrypt_secret

router = APIRouter(
    prefix="/internal/portals",
    tags=["internal"],
    dependencies=[Depends(require_platform_host), Depends(require_staff_member)],
)


class PasteIn(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    company_name: str = Field(default="", max_length=255)


class GmailIn(BaseModel):
    address: str = Field(min_length=8, max_length=255)
    app_password: str = Field(min_length=8, max_length=200)


class CompleteTaskIn(BaseModel):
    username: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=200)


class MailApplyIn(BaseModel):
    candidate_id: uuid.UUID
    to_email: str = Field(min_length=8, max_length=255)
    subject: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=1, max_length=20000)
    job_id: uuid.UUID | None = None
    resume_id: uuid.UUID | None = None


def _assert_assigned(db: Session, actor: User, candidate_id: uuid.UUID) -> None:
    staff_service.assert_candidate_assignment(db, actor.id, candidate_id)


@router.get("/catalog")
def catalog(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    del actor
    return ok({"items": portal_service.list_portals(db)})


@router.get("/trust")
def trust(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    del actor
    return ok({"items": company_trust_service.list_trusts(db)})


@router.get("/breaker")
def breaker(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    del actor, db
    return ok(browser_pool_service.breaker_status("general"))


@router.get("/telegram")
def telegram(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    del actor, db
    return ok(telegram_service.new_bot_session())


@router.get("/reveal-approvals")
def reveal_approvals(actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    del actor
    # A candidate asks for the reveal by marking the dedicated Gmail row "pending_reveal" (test_status holds its state).
    rows = db.scalars(select(JobSiteLogin).where(JobSiteLogin.site_key == "dedicated_gmail", JobSiteLogin.test_status == "pending_reveal").limit(50)).all()
    return ok({"items": [{"id": str(r.id), "candidate_user_id": str(r.user_id), "status": r.test_status} for r in rows]})


@router.get("/mail-history")
def mail_history(candidate_id: uuid.UUID, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    rows = db.scalars(select(ApplicationEmailLog).where(ApplicationEmailLog.candidate_user_id == candidate_id).order_by(ApplicationEmailLog.created_at.desc()).limit(50)).all()
    return ok({"items": [
        {
            "id": str(r.id), "to_email": r.to_email, "subject": r.subject, "status": r.status, "error_message": r.error_message,
            "body": r.body or "", "attachment_name": r.attachment_name or "",
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]})


@router.get("/mailbox/{candidate_id}/messages")
def mailbox_messages(
    candidate_id: uuid.UUID, folder: str = "inbox", q: str = "", page: int = 1,
    actor: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    _assert_assigned(db, actor, candidate_id)
    return ok(mailbox_service.list_messages(db, candidate_id, folder=folder, q=q, page=page))


@router.get("/mailbox/{candidate_id}/messages/{uid}")
def mailbox_message(
    candidate_id: uuid.UUID, uid: str, folder: str = "inbox",
    actor: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    _assert_assigned(db, actor, candidate_id)
    return ok(mailbox_service.get_message(db, candidate_id, uid, folder=folder))


@router.post("/paste")
def paste_intake(body: PasteIn, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = portal_service.capture_portal(db, application_url=body.url, employer_website=body.url, company_name=body.company_name, discovered_via="agent_paste")
    db.commit()
    if row is None:
        return ok({"portal": None, "message": "URL is blocked or aggregator; not captured."})
    return ok({"portal": portal_service.public_portal(row)})


@router.get("/tasks")
def list_tasks(candidate_id: uuid.UUID, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    rows = db.scalars(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == candidate_id).order_by(PortalAccountTask.created_at.desc()).limit(50)).all()
    return ok({"items": [
        {"id": str(r.id), "portal_id": str(r.portal_id), "status": r.status, "job_ids": r.job_ids or [], "username": r.username, "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in rows
    ]})


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: uuid.UUID, body: CompleteTaskIn, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(PortalAccountTask, task_id)
    if row is None:
        raise AppError("NOT_FOUND", "Task not found", 404)
    _assert_assigned(db, actor, row.candidate_user_id)
    row.username = body.username.strip()[:255]
    row.password_ciphertext = encrypt_secret(body.password)
    row.status = "created"
    from datetime import datetime, timezone
    row.completed_at = datetime.now(timezone.utc)
    db.commit()
    # Everything that was waiting on this login goes out now; nobody has to press Run.
    from backend.app.services import job_brief_service

    applied = job_brief_service.resume_after_credentials(db, actor, row.candidate_user_id, list(row.job_ids or []))
    return ok({"id": str(row.id), "status": row.status, "username": row.username, "resumed": applied})


@router.post("/gmail/{candidate_id}")
def store_gmail(candidate_id: uuid.UUID, body: GmailIn, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    row = gmail_vault_service.store_gmail(db, candidate_id, body.address, body.app_password)
    db.commit()
    return ok(gmail_vault_service.status(db, candidate_id))


@router.get("/gmail/{candidate_id}")
def gmail_status(candidate_id: uuid.UUID, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    return ok(gmail_vault_service.status(db, candidate_id))


@router.post("/gmail/{candidate_id}/handover")
def gmail_handover(candidate_id: uuid.UUID, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    result = gmail_vault_service.handover(db, candidate_id, actor_user_id=actor.id)
    db.commit()
    return ok(result)


@router.get("")
def list_my_portals(candidate_id: uuid.UUID, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    rows = db.scalars(select(PortalAccountTask).where(PortalAccountTask.candidate_user_id == candidate_id).order_by(PortalAccountTask.created_at.desc()).limit(50)).all()
    return ok({"items": [{"id": str(r.id), "portal_id": str(r.portal_id), "status": r.status} for r in rows]})


@router.get("/mail-apply/options", summary="Resumes and matched jobs to pick from when writing an application email")
def mail_apply_options(candidate_id: uuid.UUID, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, candidate_id)
    from backend.app.models import JobMatch

    resumes = db.scalars(
        select(Resume).where(Resume.user_id == candidate_id).order_by(Resume.is_default.desc(), Resume.created_at.desc()).limit(30)
    ).all()
    jobs = db.execute(
        select(Job, JobMatch.score).join(JobMatch, JobMatch.job_id == Job.id)
        .where(JobMatch.user_id == candidate_id).order_by(JobMatch.score.desc()).limit(40)
    ).all()
    return ok({
        "resumes": [{"id": str(r.id), "name": r.name, "filename": r.filename, "is_default": r.is_default} for r in resumes],
        "jobs": [{"id": str(j.id), "title": j.title, "company": j.company, "score": int(score or 0)} for j, score in jobs],
        "gmail": gmail_vault_service.status(db, candidate_id),
    })


@router.post("/mail-apply")
def mail_apply(body: MailApplyIn, actor: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _assert_assigned(db, actor, body.candidate_id)
    candidate = db.get(User, body.candidate_id)
    if candidate is None:
        raise AppError("NOT_FOUND", "Candidate not found.", 404)
    job = db.get(Job, body.job_id) if body.job_id is not None else None
    if body.job_id is not None and job is None:
        raise AppError("NOT_FOUND", "Job not found.", 404)
    resume = None
    resume_bytes = None
    resume_filename = "resume.pdf"
    resume_mime = "application/pdf"
    if body.resume_id is not None:
        resume = db.get(Resume, body.resume_id)
        if resume is None or resume.user_id != candidate.id:
            raise AppError("NOT_FOUND", "Resume not found.", 404)
        path = resume_service.absolute_path(resume)
        if path.is_file():
            resume_bytes = path.read_bytes()
        resume_filename = resume.filename or "resume.pdf"
        resume_mime = mail_apply_service.MIME_BY_TYPE.get((resume.file_type or "").lower().lstrip("."), "application/octet-stream")
    row = mail_apply_service.send_mail_apply(
        db, candidate=candidate, job=job, to_email=body.to_email, subject=body.subject,
        body=body.body, resume_id=resume.id if resume else None,
        resume_bytes=resume_bytes, resume_filename=resume_filename, resume_mime=resume_mime,
    )
    db.commit()
    return ok({
        "id": str(row.id), "status": row.status, "to_email": row.to_email,
        "message_id": row.message_id, "error_message": row.error_message,
    })
