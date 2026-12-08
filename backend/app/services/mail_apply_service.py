"""Mail apply — compose from real profile only, attach tailored resume, send via dedicated Gmail.

Resumes are never fabricated; the builder caller is responsible for tailor-only input.
"""

from __future__ import annotations

import hashlib
import smtplib
import uuid

from sqlalchemy import select

from backend.app.core.errors import AppError
from backend.app.models import ApplicationEmailLog
from backend.app.services import email_service, gmail_vault_service
from backend.app.services.platform_settings_service import EffectiveSmtp

GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTPS_PORT = 465
MIME_BY_TYPE = {"pdf": "application/pdf", "doc": "application/msword", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def build_subject(title: str, company: str, candidate_name: str = "") -> str:
    return f"Application for {title} at {company}"[:500]


def build_body(candidate_name: str, title: str, company: str, fit_points: list[str], contact_line: str) -> str:
    points = "\n".join(f"- {p}" for p in (fit_points or [])[:4])
    return (
        f"Dear Hiring Team,\n\n"
        f"I am applying for {title} at {company}.\n"
        f"{points}\n\n"
        f"My resume is attached. Available for interview at your convenience.\n\n"
        f"Regards,\n{candidate_name}\n{contact_line}\n"
    )[:20000]


def draft_mail(*, candidate_name: str, title: str, company: str, fit_points: list[str], contact_line: str) -> dict:
    body = build_body(candidate_name, title, company, fit_points, contact_line)
    return {
        "subject": build_subject(title, company, candidate_name),
        "body": body,
        "body_hash": hashlib.sha256(body.encode()).hexdigest(),
    }


def candidate_sender(db, candidate_id: uuid.UUID) -> email_service.SmtpEmailSender:
    """Sender that signs in to the candidate's own dedicated Gmail. Never the platform mail server."""
    status = gmail_vault_service.status(db, candidate_id)
    if not status["configured"]:
        raise AppError("MAILBOX_NOT_CONFIGURED", "Connect the candidate's dedicated Gmail before sending applications.", 409)
    password = gmail_vault_service.app_password_for_worker(db, candidate_id)
    if password.startswith("revoked"):
        raise AppError("MAILBOX_REVOKED", "This Gmail was handed over to the candidate, so applications can no longer be sent from it.", 409)
    address = status["address"]
    return email_service.SmtpEmailSender(EffectiveSmtp(
        host=GMAIL_SMTP_HOST, port=GMAIL_SMTPS_PORT, username=address, password=password, from_address=address,
    ))


def send_mail_apply(db, *, candidate, job, to_email: str, subject: str, body: str, resume_id: uuid.UUID | None, resume_bytes: bytes | None = None, resume_filename: str = "resume.pdf", resume_mime: str = "application/pdf") -> ApplicationEmailLog:
    addr = (to_email or "").strip().lower()
    if "@" not in addr:
        raise AppError("VALIDATION_ERROR", "Recipient email is invalid.", 422)
    if not subject or not body:
        raise AppError("VALIDATION_ERROR", "Subject and body are required.", 422)
    if len(resume_bytes or b"") > 5 * 1024 * 1024:
        raise AppError("VALIDATION_ERROR", "Resume attachment exceeds 5 MB.", 422)
    sender = candidate_sender(db, candidate.id)  # refuses before anything is logged
    log_row = ApplicationEmailLog(candidate_user_id=candidate.id, job_id=getattr(job, "id", None), to_email=addr, subject=subject[:500], body_hash=hashlib.sha256(body.encode()).hexdigest(), body=body[:20000], attachment_name=resume_filename[:255] if resume_bytes else "", resume_id=resume_id, status="queued")
    db.add(log_row)
    db.flush()
    try:
        attachments = ((resume_filename, resume_bytes, resume_mime),) if resume_bytes else ()
        # From the candidate's own address, in their words: no ApplyXAI branding or footer.
        message = email_service.Email(to=addr, subject=subject, body=body, attachments=attachments)
        if hasattr(sender, "deliver"):
            sender.deliver(message)
        else:
            sender.send(message)
        log_row.status = "sent"
    except smtplib.SMTPAuthenticationError:
        log_row.status = "failed"
        log_row.error_message = "Gmail rejected the stored app password. Store a new one to reconnect."
    except Exception as exc:  # noqa: BLE001
        log_row.status = "failed"
        log_row.error_message = str(exc)[:1000]
    db.flush()
    return log_row


def requires_approval(job) -> bool:
    """Mail apply always needs agent approval unless standing mail consent was explicitly enabled."""
    return True
