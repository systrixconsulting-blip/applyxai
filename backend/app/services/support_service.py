"""Private candidate–admin chat, including the live-interview payment link and token."""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import (
    LiveInterviewOrder, LiveInterviewToken, SupportMessage, SupportThread, User,
)
from backend.app.services import platform_settings_service as ps
from backend.app.services.payments.base import PaymentError, PaymentProvider


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _rupees(cents: int) -> str:
    return f"₹{cents / 100:,.2f}"


def ensure_thread(db: Session, user_id: uuid.UUID) -> SupportThread:
    thread = db.scalar(select(SupportThread).where(SupportThread.user_id == user_id))
    if thread is None:
        thread = SupportThread(user_id=user_id, last_message_at=_now())
        db.add(thread)
        db.flush()
    return thread


def _add_message(
    db: Session, thread: SupportThread, *, sender: str, kind: str, body: str, meta: dict | None = None,
) -> SupportMessage:
    msg = SupportMessage(thread_id=thread.id, sender=sender, kind=kind, body=body, meta=meta or {})
    thread.last_message_at = _now()
    db.add(msg)
    db.flush()
    return msg


def message_out(msg: SupportMessage) -> dict:
    from backend.app.services import chat_secret_service

    secret = chat_secret_service.apply_secret_policy(msg, persist=True)
    return {
        "id": str(msg.id),
        "sender": msg.sender,
        "kind": secret["kind"],
        "body": secret["body"],
        "meta": secret["meta"],
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def thread_out(db: Session, thread: SupportThread, user: User | None = None) -> dict:
    if user is None:
        user = db.get(User, thread.user_id)
    return {
        "id": str(thread.id),
        "user_id": str(thread.user_id),
        "email": user.email if user else "",
        "name": f"{user.first_name} {user.last_name}".strip() if user else "",
        "last_message_at": thread.last_message_at.isoformat() if thread.last_message_at else None,
    }


def messages_for(db: Session, thread: SupportThread) -> list[dict]:
    rows = db.scalars(
        select(SupportMessage).where(SupportMessage.thread_id == thread.id).order_by(SupportMessage.created_at)
    ).all()
    codes = [str((m.meta or {}).get("token") or "") for m in rows if m.kind == "token"]
    codes = [code for code in codes if code]
    statuses: dict[str, str] = {}
    if codes:
        for token in db.scalars(select(LiveInterviewToken).where(LiveInterviewToken.code.in_(codes))):
            statuses[token.code] = token.status
    out = []
    for msg in rows:
        data = message_out(msg)
        if msg.kind == "token":
            code = str((msg.meta or {}).get("token") or "")
            data["meta"] = {**data["meta"], "token_status": statuses.get(code, "unused")}
        out.append(data)
    return out


def post_user_message(db: Session, user: User, body: str, *, secret: bool = False) -> dict:
    from backend.app.services import chat_secret_service, mobile_push_service

    text = body.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "Write a message first.", 422)
    if len(text) > 4000:
        raise AppError("VALIDATION_ERROR", "Message is too long.", 422)

    # If an auto-signup job is waiting for SMS OTP and the message is digits, consume it.
    signup_meta = None if secret else _try_consume_signup_sms_otp(db, user, text)

    thread = ensure_thread(db, user.id)
    kind = "secret" if secret else "text"
    meta = chat_secret_service.secret_meta(signup_meta) if secret else (signup_meta or None)
    msg = _add_message(
        db, thread, sender="user", kind=kind, body=text,
        meta=meta,
    )
    from backend.app.services.notification_service import notify

    name = _person_name(user)
    preview = "New secure message" if secret else text[:140]
    for agent in assigned_agents(db, user.id):
        notify(db, agent.id, "support_message", f"{name} sent a message", preview, f"/internal/candidates/{user.id}?tab=chat")
        mobile_push_service.notify_user(
            db, agent.id, title=f"{name} sent a message", body=preview,
            data={"deeplink": f"/internal/candidates/{user.id}?tab=chat", "event": "support_chat"},
        )
    return {"thread": thread_out(db, thread, user), "message": message_out(msg)}


def post_user_attachment(
    db: Session, user: User, *, filename: str, content_type: str, data: bytes, caption: str = "",
) -> dict:
    from backend.app.services import chat_attachment_service, mobile_push_service
    from backend.app.services.notification_service import notify

    thread = ensure_thread(db, user.id)
    stored = chat_attachment_service.save_attachment(
        channel="support", thread_id=thread.id, filename=filename, content_type=content_type, data=data,
    )
    body = (caption or "").strip() or stored["filename"]
    msg = _add_message(db, thread, sender="user", kind="attachment", body=body, meta=stored)
    name = _person_name(user)
    for agent in assigned_agents(db, user.id):
        notify(
            db, agent.id, "support_message", f"{name} sent a file", body[:140],
            f"/internal/candidates/{user.id}?tab=chat",
        )
        mobile_push_service.notify_user(
            db, agent.id, title=f"{name} sent a file", body=body[:140],
            data={"deeplink": f"/internal/candidates/{user.id}?tab=chat", "event": "support_chat"},
        )
    return {"thread": thread_out(db, thread, user), "message": message_out(msg)}


def find_support_attachment(db: Session, user: User, message_id: uuid.UUID) -> tuple[SupportMessage, str]:
    msg = db.get(SupportMessage, message_id)
    if msg is None or msg.kind != "attachment":
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    thread = db.get(SupportThread, msg.thread_id)
    if thread is None:
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    if thread.user_id != user.id:
        # Staff / admin may download when assigned or admin.
        from backend.app.services import staff_service
        if not user.is_admin:
            member = staff_service.active_membership(db, user.id)
            if member is None:
                raise AppError("FORBIDDEN", "You cannot download that file.", 403)
            agents = {a.id for a in assigned_agents(db, thread.user_id)}
            if user.id not in agents:
                raise AppError("FORBIDDEN", "You cannot download that file.", 403)
    rel = str((msg.meta or {}).get("storage_path") or "")
    if not rel:
        raise AppError("NOT_FOUND", "Attachment not found.", 404)
    return msg, rel


def _try_consume_signup_sms_otp(db: Session, user: User, text: str) -> dict | None:
    """When the candidate replies with OTP digits, resume the waiting signup job."""
    import re

    digits = "".join(ch for ch in text if ch.isdigit())
    # Only treat short numeric replies as OTPs (avoid eating normal chat).
    if not re.fullmatch(r"\s*\d{4,8}\s*", text) or len(digits) < 4:
        return None
    from backend.app.models import JobSiteSignupJob
    from backend.app.services import job_signup_service

    job = db.scalar(
        select(JobSiteSignupJob).where(
            JobSiteSignupJob.candidate_user_id == user.id,
            JobSiteSignupJob.status == "waiting_sms_otp",
        ).order_by(JobSiteSignupJob.created_at.desc())
    )
    if job is None:
        return None
    try:
        updated = job_signup_service.resume_with_sms_otp(db, user, job_id=job.id, code=digits)
        return {
            "signup_otp_reply": {
                "job_id": str(job.id),
                "site_key": job.site_key,
                "status": updated.status,
            }
        }
    except AppError:
        return None


def post_admin_message(db: Session, thread_id: uuid.UUID, body: str) -> dict:
    text = body.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "Write a message first.", 422)
    thread = db.get(SupportThread, thread_id)
    if thread is None:
        raise AppError("NOT_FOUND", "That conversation was not found.", 404)
    msg = _add_message(db, thread, sender="admin", kind="text", body=text)
    return {"message": message_out(msg)}


def list_threads(db: Session) -> list[dict]:
    rows = db.scalars(select(SupportThread).order_by(SupportThread.last_message_at.desc())).all()
    return [thread_out(db, t) for t in rows]


# ----------------------------------------------------------------------------- assigned agent chat
# An assigned Internal Agent shares the candidate's support thread, but only sees plain text.
# Payment links and live-interview tokens stay between the candidate and the admin team.
AGENT_VISIBLE_KINDS = {"text", "secret", "attachment"}


def _person_name(user: User | None, fallback: str = "") -> str:
    if user is None:
        return fallback
    return f"{user.first_name} {user.last_name}".strip() or fallback or user.email.split("@")[0]


def assigned_agents(db: Session, candidate_id: uuid.UUID) -> list[User]:
    """Active, unexpired staff assigned to this candidate. Used to name the agent in the candidate's chat."""
    from backend.app.models import StaffCandidateAssignment, StaffAssignmentStatus
    from backend.app.services import staff_service

    now = _now()
    rows = db.scalars(select(StaffCandidateAssignment).where(
        StaffCandidateAssignment.candidate_user_id == candidate_id,
        StaffCandidateAssignment.status == StaffAssignmentStatus.ACTIVE,
    ).order_by(StaffCandidateAssignment.created_at)).all()
    agents: list[User] = []
    for row in rows:
        if row.valid_until is not None and row.valid_until < now:
            continue
        if staff_service.active_membership(db, row.staff_user_id) is None:
            continue
        user = db.get(User, row.staff_user_id)
        if user is not None and user.is_active and user not in agents:
            agents.append(user)
    return agents


def agent_names(db: Session, candidate_id: uuid.UUID) -> list[dict]:
    return [{"name": _person_name(a, "Your agent")} for a in assigned_agents(db, candidate_id)]


def _last_text(db: Session, thread: SupportThread) -> SupportMessage | None:
    return db.scalar(
        select(SupportMessage)
        .where(SupportMessage.thread_id == thread.id, SupportMessage.kind.in_(AGENT_VISIBLE_KINDS))
        .order_by(SupportMessage.created_at.desc()).limit(1)
    )


def agent_thread(db: Session, staff: User, candidate_id: uuid.UUID) -> dict:
    from backend.app.services import staff_service

    staff_service.assert_candidate_assignment(db, staff.id, candidate_id)
    thread = ensure_thread(db, candidate_id)
    messages = [m for m in messages_for(db, thread) if m["kind"] in AGENT_VISIBLE_KINDS]
    return {"thread": thread_out(db, thread), "messages": messages, "me": str(staff.id)}


def post_agent_message(
    db: Session,
    staff: User,
    candidate_id: uuid.UUID,
    body: str,
    extra_meta: dict | None = None,
    *,
    secret: bool = False,
) -> dict:
    from backend.app.services import chat_secret_service, mobile_push_service, staff_service
    from backend.app.services.notification_service import notify

    staff_service.assert_candidate_assignment(db, staff.id, candidate_id)
    text = body.strip()
    if not text:
        raise AppError("VALIDATION_ERROR", "Write a message first.", 422)
    if len(text) > 4000:
        raise AppError("VALIDATION_ERROR", "Message is too long.", 422)
    thread = ensure_thread(db, candidate_id)
    name = _person_name(staff, "Your agent")
    kind = "secret" if secret else "text"
    base_meta = {**(extra_meta or {}), "staff_user_id": str(staff.id), "staff_name": name}
    meta = chat_secret_service.secret_meta(base_meta) if secret else base_meta
    msg = _add_message(db, thread, sender="agent", kind=kind, body=text, meta=meta)
    preview = "New secure message" if secret else text[:140]
    notify(db, candidate_id, "support_message", f"{name} sent you a message", preview, "/app/support")
    mobile_push_service.notify_user(
        db, candidate_id, title=f"{name} sent you a message", body=preview,
        data={
            "link": "/app/support",
            "deeplink": "careerconnect://chat/agent",
            "event": "support_chat",
        },
    )
    return {"message": message_out(msg)}


def agent_inbox(db: Session, staff: User) -> list[dict]:
    """One row per assigned candidate: the latest plain-text message and whether the candidate is waiting."""
    from backend.app.services import staff_service

    items = []
    for row in staff_service.list_assigned_candidates(db, staff.id):
        candidate = db.get(User, row.candidate_user_id)
        if candidate is None:
            continue
        thread = db.scalar(select(SupportThread).where(SupportThread.user_id == candidate.id))
        last = _last_text(db, thread) if thread is not None else None
        items.append({
            "candidate_id": str(candidate.id),
            "email": candidate.email,
            "name": _person_name(candidate),
            "last_message": last.body[:160] if last else "",
            "last_sender": last.sender if last else "",
            "last_message_at": last.created_at.isoformat() if last and last.created_at else None,
            "awaiting_reply": bool(last and last.sender == "user"),
        })
    items.sort(key=lambda i: (not i["awaiting_reply"], -(datetime.fromisoformat(i["last_message_at"]).timestamp() if i["last_message_at"] else 0)))
    return items


def _new_code(db: Session) -> str:
    for _ in range(20):
        code = f"{secrets.randbelow(90_000_000) + 10_000_000:08d}"
        if db.scalar(select(LiveInterviewToken.id).where(LiveInterviewToken.code == code)) is None:
            return code
    raise AppError("TOKEN_EXHAUSTED", "Could not issue a token. Try again.", 503)


def issue_token(db: Session, order: LiveInterviewOrder) -> LiveInterviewToken:
    existing = db.scalar(select(LiveInterviewToken).where(LiveInterviewToken.order_id == order.id))
    if existing is not None:
        return existing
    token = LiveInterviewToken(user_id=order.user_id, order_id=order.id, code=_new_code(db), status="unused")
    db.add(token)
    db.flush()
    return token


def _post_token(db: Session, thread: SupportThread, token: LiveInterviewToken, offer: dict) -> None:
    _add_message(
        db, thread, sender="system", kind="token",
        body=f"Payment received. Your live interview token is {token.code}. Enter it in the desktop agent under Live interview.",
        meta={"token": token.code, "display_name": offer["display_name"]},
    )


def fulfill_order(db: Session, order_id: str) -> bool:
    """Mark a live-interview order paid and post the 8-digit token. Safe to call twice."""
    try:
        oid = uuid.UUID(order_id)
    except ValueError:
        return False
    order = db.get(LiveInterviewOrder, oid)
    if order is None:
        return False
    thread = db.get(SupportThread, order.thread_id)
    if thread is None:
        return False
    offer = ps.get_live_interview(db)
    if order.status != "paid":
        order.status = "paid"
    token = issue_token(db, order)
    posted = db.scalars(
        select(SupportMessage).where(SupportMessage.thread_id == thread.id, SupportMessage.kind == "token")
    ).all()
    if not any((m.meta or {}).get("token") == token.code for m in posted):
        _post_token(db, thread, token, offer)
    return True


def request_live_interview(db: Session, user: User, provider: PaymentProvider) -> dict:
    """Live interviews are included in every plan — issue a free token (no payment)."""
    _ = provider  # call-site still passes the payment provider
    offer = ps.get_live_interview(db)
    if not offer.get("enabled", True):
        raise AppError("LIVE_INTERVIEW_DISABLED", "Live interview is not available right now.", 403)
    thread = ensure_thread(db, user.id)
    _add_message(
        db, thread, sender="user", kind="text",
        body="I'd like to start a live interview (included in my plan).",
    )
    order = LiveInterviewOrder(
        user_id=user.id,
        thread_id=thread.id,
        amount_cents=0,
        currency=offer.get("currency") or "INR",
        provider="included",
        status="paid",
    )
    db.add(order)
    db.flush()
    token = issue_token(db, order)
    _add_message(
        db, thread, sender="system", kind="token",
        body="Live interview is included in your plan. Start anytime — no payment needed.",
        meta={"token": token.code, "display_name": offer.get("display_name") or "Live interview", "included": True},
    )
    return {"thread": thread_out(db, thread, user), "messages": messages_for(db, thread), "token": token.code, "included": True}
