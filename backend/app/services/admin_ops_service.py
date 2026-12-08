"""Admin operations beyond reading: refunds, removing jobs, editing and merging companies, entitlements, exports.

Every change writes an `AdminAction` so the audit log shows who did it and why.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import (
    CompanyAiReview, CompanyDirectoryProfile, Entitlement, EntitlementStatus, Job, Payment, SearchConfig, User,
)
from backend.app.services import company_directory_service, entitlement_service
from backend.app.services.admin_service import _audit, _iso, _like
from backend.app.services.notification_service import notify

REFUNDABLE = {"captured", "paid", "succeeded"}
REMOVED = "removed"
LIVE = ("active", "updated", "discovered")


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------------------------------ csv
def csv_text(header: list[str], rows: list[list]) -> str:
    """CSV that spreadsheets will not run as a formula, whatever a company or job title says."""
    def safe(value) -> str:
        text = "" if value is None else str(value)
        return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe(v) for v in row])
    return out.getvalue()


# ------------------------------------------------------------------------------------------ refunds
def refund_payment(db: Session, admin: User, payment_id: uuid.UUID, *, amount_cents: int | None, reason: str,
                   record_only: bool, provider) -> dict:
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise AppError("NOT_FOUND", "Payment not found.", 404)
    if (payment.status or "") not in REFUNDABLE:
        raise AppError("REFUND_NOT_ALLOWED", "Only a paid payment can be refunded.", 409)
    reason = (reason or "").strip()
    if len(reason) < 4:
        raise AppError("VALIDATION_ERROR", "Say why the refund is being made.", 422)
    remaining = (payment.amount_cents or 0) - (payment.refunded_cents or 0)
    amount = remaining if amount_cents is None else int(amount_cents)
    if amount <= 0 or amount > remaining:
        raise AppError("VALIDATION_ERROR", f"Refund between 1 and {remaining} (in the smallest currency unit).", 422)
    reference = ""
    if not record_only:
        if payment.provider != getattr(provider, "name", ""):
            raise AppError("REFUND_PROVIDER_MISMATCH", "The payment provider in use is not the one that took this payment. Refund it there and record it here.", 409)
        refund = getattr(provider, "refund_payment", None)
        if refund is None:
            raise AppError("REFUND_NOT_SUPPORTED", "This provider cannot refund from here. Refund it in its dashboard, then record it here.", 409)
        reference = refund(payment.provider_payment_id, amount, reason)
    payment.refunded_cents = (payment.refunded_cents or 0) + amount
    payment.refunded_at = _now()
    if payment.refunded_cents >= (payment.amount_cents or 0):
        payment.status = "refunded"
    owner = db.get(User, payment.user_id)
    _audit(db, admin, "payment.refund", owner, payment_id=str(payment.id), amount_cents=amount, reason=reason,
           provider_reference=reference, recorded_only=record_only)
    notify(db, payment.user_id, "billing", "A refund was issued",
           f"{amount / 100:.2f} {payment.currency} was refunded for {payment.description or 'your payment'}.", "/app/billing")
    db.flush()
    from backend.app.services import billing_service

    return {**billing_service.payment_out(payment), "provider": payment.provider, "reference": reference}


# ------------------------------------------------------------------------------------------ jobs
def set_job_listing(db: Session, admin: User, job_id: uuid.UUID, *, removed: bool, reason: str = "") -> dict:
    job = db.get(Job, job_id)
    if job is None or job.canonical_job_id is not None:
        raise AppError("NOT_FOUND", "Job not found", 404)
    if removed:
        job.listing_status = REMOVED
    elif job.listing_status == REMOVED:
        job.listing_status = "active"
    _audit(db, admin, "job.remove" if removed else "job.restore", None, target_label=f"{job.title} · {job.company}"[:300], job_id=str(job.id), reason=reason[:300])
    db.flush()
    return {"id": str(job.id), "listing_status": job.listing_status}


def export_jobs(db: Session, *, q: str | None = None, source: str | None = None, listing: str = "listed", limit: int = 10000) -> str:
    stmt = select(Job).where(Job.canonical_job_id.is_(None))
    if listing == "listed":
        stmt = stmt.where(Job.listing_status.in_(LIVE))
    elif listing == "closed":
        stmt = stmt.where(Job.listing_status.not_in(LIVE))
    if source:
        stmt = stmt.where(Job.platform == source)
    if q and q.strip():
        term = _like(q)
        stmt = stmt.where(or_(func.lower(Job.title).like(term, escape="\\"), func.lower(Job.company).like(term, escape="\\"),
                              func.lower(Job.location).like(term, escape="\\")))
    rows = db.scalars(stmt.order_by(Job.discovered_at.desc()).limit(limit)).all()
    return csv_text(
        ["id", "title", "company", "location", "source", "listing_status", "verification_status", "discovered_at", "job_url", "application_url"],
        [[str(j.id), j.title, j.company, j.location, j.platform, j.listing_status, j.verification_status, _iso(j.discovered_at), j.job_url, j.application_url] for j in rows],
    )


# ------------------------------------------------------------------------------------------ companies
def update_company(db: Session, admin: User, name: str, *, company_name: str | None = None, website: str | None = None,
                   location: str | None = None, industry: str | None = None, about: str | None = None) -> dict:
    key = company_directory_service.company_key(name)
    if not key:
        raise AppError("NOT_FOUND", "Company not found", 404)
    profile = company_directory_service.get_or_create_profile(db, name)
    changes = {}
    for field, value in (("company_name", company_name), ("website", website), ("location", location), ("industry", industry), ("about", about)):
        if value is None:
            continue
        cleaned = value.strip()
        if field == "company_name" and not cleaned:
            raise AppError("VALIDATION_ERROR", "A company needs a name.", 422)
        if getattr(profile, field) != cleaned:
            changes[field] = [getattr(profile, field), cleaned[:2000]]
            setattr(profile, field, cleaned[:2000])
    if "website" in changes and changes["website"][1] and not changes["website"][1].lower().startswith(("http://", "https://")):
        raise AppError("VALIDATION_ERROR", "The website must start with http:// or https://.", 422)
    _audit(db, admin, "company.update", None, target_label=profile.company_name[:300], **changes)
    db.flush()
    # A new website is the best seed for HR profiling — queue it when Firecrawl is configured.
    if "website" in changes and changes["website"][1]:
        company_directory_service.schedule_enrichment(profile.company_name, force=False)
    return {"company": profile.company_name, "website": profile.website, "location": profile.location,
            "industry": profile.industry, "about": profile.about}


def merge_companies(db: Session, admin: User, source: str, target: str) -> dict:
    """Fold one spelling of a company into another: jobs, saved search filters, and the directory profile."""
    source_key = company_directory_service.company_key(source)
    target_name = (target or "").strip()
    target_key = company_directory_service.company_key(target_name)
    if not source_key or not target_key:
        raise AppError("VALIDATION_ERROR", "Choose the company to merge and the one to keep.", 422)
    if source_key == target_key:
        raise AppError("VALIDATION_ERROR", "Those are the same company.", 422)
    jobs = db.scalars(select(Job).where(func.lower(func.trim(Job.company)) == source_key)).all()
    for job in jobs:
        job.company = target_name
        job.company_key = target_key
    filters = 0
    for config in db.scalars(select(SearchConfig)).all():
        names = list(config.companies) if isinstance(config.companies, list) else []
        if any(str(n).strip().lower() == source_key for n in names):
            kept, seen = [], set()
            for n in names:
                label = target_name if str(n).strip().lower() == source_key else str(n)
                if label.strip().lower() not in seen:
                    seen.add(label.strip().lower())
                    kept.append(label)
            config.companies = kept
            filters += 1
    old = company_directory_service.get_profile(db, source)
    keep = company_directory_service.get_or_create_profile(db, target_name)
    if old is not None and old.id != keep.id:
        for field in ("website", "location", "industry", "about"):
            if not (getattr(keep, field) or "").strip() and (getattr(old, field) or "").strip():
                setattr(keep, field, getattr(old, field))
        merged = {c.get("email") or c.get("name") or str(c): c for c in (keep.contacts or [])}
        for contact in old.contacts or []:
            merged.setdefault(contact.get("email") or contact.get("name") or str(contact), contact)
        keep.contacts = list(merged.values())
        links = {l.get("url"): l for l in (keep.job_links or []) if isinstance(l, dict)}
        for link in old.job_links or []:
            if isinstance(link, dict):
                links.setdefault(link.get("url"), link)
        keep.job_links = list(links.values())
        db.delete(old)
    for review in db.scalars(select(CompanyAiReview).where(CompanyAiReview.company_key == source_key)).all():
        db.delete(review)
    _audit(db, admin, "company.merge", None, target_label=f"{source.strip()} -> {target_name}"[:300], jobs=len(jobs), search_filters=filters)
    db.flush()
    return {"company": target_name, "jobs_moved": len(jobs), "search_filters_updated": filters}


# ------------------------------------------------------------------------------------------ entitlements
def entitlement_out(row: Entitlement, email: str = "") -> dict:
    ends = row.ends_at
    expired = row.status == EntitlementStatus.ACTIVE and ends is not None and (ends if ends.tzinfo else ends.replace(tzinfo=timezone.utc)) < _now()
    return {
        "id": str(row.id), "user_id": str(row.user_id), "user_email": email, "sku": row.sku,
        "status": "expired" if expired else row.status.value, "source_type": row.source_type, "source_id": row.source_id,
        "starts_at": _iso(row.starts_at), "ends_at": _iso(row.ends_at), "limits": row.limits or {},
    }


def list_entitlements(db: Session, params, *, status: str | None = None, q: str | None = None) -> dict:
    from backend.app.core.pagination import page_response

    stmt = select(Entitlement, User.email).join(User, User.id == Entitlement.user_id).order_by(Entitlement.created_at.desc(), Entitlement.id)
    if status:
        try:
            stmt = stmt.where(Entitlement.status == EntitlementStatus(status))
        except ValueError:
            raise AppError("VALIDATION_ERROR", "Unknown status.", 422) from None
    if q and q.strip():
        term = _like(q)
        stmt = stmt.where(or_(func.lower(User.email).like(term, escape="\\"), func.lower(Entitlement.sku).like(term, escape="\\")))
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.execute(stmt.limit(params.page_size).offset((params.page - 1) * params.page_size)).all()
    return page_response([entitlement_out(e, email) for e, email in rows], total, params)


def grant_entitlement(db: Session, admin: User, user_id: uuid.UUID, *, sku: str, ends_at: datetime | None, note: str) -> dict:
    user = db.get(User, user_id)
    if user is None:
        raise AppError("NOT_FOUND", "User not found", 404)
    sku = (sku or "").strip()
    if not sku:
        raise AppError("VALIDATION_ERROR", "Enter the product code to grant.", 422)
    if ends_at is not None and (ends_at if ends_at.tzinfo else ends_at.replace(tzinfo=timezone.utc)) <= _now():
        raise AppError("VALIDATION_ERROR", "The end date must be in the future.", 422)
    row = entitlement_service.grant_entitlement(db, user, sku=sku[:64], source_type="admin", source_id=str(admin.id)[:64], ends_at=ends_at)
    _audit(db, admin, "entitlement.grant", user, sku=sku, ends_at=_iso(ends_at) or "", note=(note or "")[:300])
    return entitlement_out(row, user.email)


def revoke_entitlement(db: Session, admin: User, entitlement_id: uuid.UUID, *, note: str = "") -> dict:
    row = entitlement_service.revoke_entitlement(db, entitlement_id)
    if row is None:
        raise AppError("NOT_FOUND", "Entitlement not found", 404)
    owner = db.get(User, row.user_id)
    _audit(db, admin, "entitlement.revoke", owner, sku=row.sku, note=(note or "")[:300])
    db.flush()
    return entitlement_out(row, owner.email if owner else "")


# ------------------------------------------------------------------------------------------ outreach exports
def export_outreach_leads(db: Session, *, status: str | None = None, limit: int = 10000) -> str:
    from backend.app.models.outreach import InstituteLead
    from sqlalchemy.orm import selectinload

    stmt = (select(InstituteLead).options(selectinload(InstituteLead.profile))
            .order_by(InstituteLead.created_at.desc()).limit(limit))
    if status:
        stmt = stmt.where(InstituteLead.status == status)
    rows = db.scalars(stmt).all()
    out = []
    for lead in rows:
        payload = lead.profile.payload if lead.profile and isinstance(lead.profile.payload, dict) else {}
        emails = payload.get("emails") or []
        phones = payload.get("phones") or []
        out.append([
            str(lead.id), lead.display_name, lead.status, lead.source_platform, lead.source_url,
            lead.completeness_score, lead.whatsapp_phone,
            ", ".join(emails) if isinstance(emails, list) else emails,
            ", ".join(phones) if isinstance(phones, list) else phones,
            str(lead.institute_id or ""), _iso(lead.created_at),
        ])
    return csv_text(
        ["id", "name", "status", "source", "source_url", "completeness", "whatsapp", "emails", "phones", "institute_id", "created_at"],
        out,
    )


def export_outreach_sends(db: Session, *, limit: int = 10000) -> str:
    from backend.app.models.outreach import InstituteOutreachMessage
    from sqlalchemy.orm import joinedload

    rows = db.scalars(
        select(InstituteOutreachMessage)
        .options(joinedload(InstituteOutreachMessage.lead))
        .where(InstituteOutreachMessage.status == "sent")
        .order_by(InstituteOutreachMessage.created_at.desc())
        .limit(limit)
    ).all()
    out = []
    for msg in rows:
        lead = msg.lead
        out.append([
            str(msg.id), str(msg.lead_id), (lead.display_name if lead else ""), msg.channel, msg.subject,
            msg.status, _iso(msg.sent_at), _iso(msg.created_at),
        ])
    return csv_text(
        ["id", "lead_id", "lead_name", "channel", "subject", "status", "sent_at", "created_at"],
        out,
    )
