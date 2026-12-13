"""CRUD and workflows for Campus OS Learning / Growth / Commerce modules."""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.campus_modules import (
    MODULE_ASSESSMENTS,
    MODULE_ATTENDANCE,
    MODULE_BLOG,
    MODULE_CERTIFICATES,
    MODULE_COURSES,
    MODULE_DOCUMENT_VAULT,
    MODULE_EVENTS,
    MODULE_FEE_PLANS,
    MODULE_FEE_REMINDERS,
    MODULE_LEGAL_PAGES,
    MODULE_LIVE_CLASSES,
    MODULE_LOCATIONS,
    MODULE_PARENT_PORTAL,
    MODULE_PAYMENTS_BYOK,
    MODULE_REFERRALS,
    MODULE_REGISTRATION,
    MODULE_SOCIAL,
    MODULE_TRAINERS,
)
from backend.app.core.errors import AppError
from backend.app.models.campus_os import (
    InstituteAssessment,
    InstituteAssessmentAttempt,
    InstituteAssessmentQuestion,
    InstituteAttendance,
    InstituteBatch,
    InstituteBatchEnrollment,
    InstituteBlogPost,
    InstituteCertificate,
    InstituteCertificateTemplate,
    InstituteCourse,
    InstituteDocument,
    InstituteEvent,
    InstituteFeePlan,
    InstituteLegalPage,
    InstituteLiveClass,
    InstituteLocation,
    InstituteMediaAsset,
    InstituteParentLink,
    InstituteReferralCode,
    InstituteSocialAccount,
    InstituteSocialDelivery,
    InstituteSocialPost,
    InstituteStudentFee,
    InstituteTrainer,
)
from backend.app.models.enums import AssignmentStatus
from backend.app.models.institute import Institute, InstituteAssignment
from backend.app.models.institute_contact import InstituteContactRequest
from backend.app.services import campus_entitlements_service as entitlements
from backend.app.services import institute_service
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret

LEGAL_TEMPLATES = {
    "privacy": (
        "Privacy Policy",
        """
<h2>1. Who we are</h2>
<p>This Privacy Policy explains how <strong>{institute_name}</strong> (“we”, “us”, “our”) collects, uses, stores, and shares personal information when you visit our campus website, enquire about programmes, register as a student, or use placement-related tools we provide.</p>
<p>For privacy questions, contact us at <a href="mailto:{support_email}">{support_email}</a>.</p>

<h2>2. Information we collect</h2>
<ul>
  <li><strong>Identity &amp; contact data</strong> — name, email, phone number, city, and messages you send through contact or enquiry forms.</li>
  <li><strong>Admissions &amp; student data</strong> — programme interest, education background, resume/CV details, and documents you upload for enrolment or placement support.</li>
  <li><strong>Account data</strong> — login identifiers, preferences, and activity inside the student workspace when you create an account.</li>
  <li><strong>Usage data</strong> — pages viewed, device/browser type, approximate location derived from IP, and diagnostic logs needed to keep the site secure and working.</li>
  <li><strong>Payment-related data</strong> — fee status and transaction references processed through our payment provider (we do not store full card numbers on campus servers).</li>
</ul>

<h2>3. How we use your information</h2>
<ul>
  <li>Respond to enquiries, schedule counselling, and share programme details.</li>
  <li>Process admissions, batch allocation, attendance, assessments, and certificates.</li>
  <li>Provide placement preparation, interview practice, and employer-facing materials you choose to share.</li>
  <li>Send operational messages (batch updates, fee receipts, schedule changes). Marketing messages are sent only where allowed and with an easy opt-out where required.</li>
  <li>Improve our website, detect abuse, and meet legal or regulatory obligations.</li>
</ul>

<h2>4. Legal bases</h2>
<p>Where applicable law requires a lawful basis, we rely on: performing a contract with you (admissions and training), our legitimate interests in operating a secure campus platform, your consent (where we ask for it), and compliance with legal duties.</p>

<h2>5. Sharing</h2>
<p>We may share personal data with:</p>
<ul>
  <li>Campus staff and authorised mentors who need it for teaching or placement support.</li>
  <li>Service providers that host email, payments, analytics, or infrastructure under confidentiality obligations.</li>
  <li>Employers or partners only when you ask us to share a profile, resume, or certificate for a drive or opportunity.</li>
  <li>Authorities when required by law or to protect rights, safety, or the integrity of our services.</li>
</ul>
<p>We do not sell your personal information.</p>

<h2>6. Retention</h2>
<p>We keep personal data only as long as needed for the purposes above — typically for the duration of your relationship with {institute_name} plus a reasonable period for records, dispute handling, and legal requirements. Enquiry messages may be retained shorter; student academic and fee records may be retained longer as required for certificates and audits.</p>

<h2>7. Security</h2>
<p>We use administrative, technical, and organisational measures appropriate to the risk, including access controls and encrypted transport where supported. No method of transmission or storage is perfectly secure; please use strong passwords and protect your login.</p>

<h2>8. Your choices</h2>
<ul>
  <li>Request access, correction, or deletion of personal data we hold about you, subject to legal exceptions.</li>
  <li>Withdraw consent where processing is based on consent.</li>
  <li>Opt out of non-essential marketing communications.</li>
</ul>
<p>To exercise these rights, email <a href="mailto:{support_email}">{support_email}</a>. We may need to verify your identity before acting on a request.</p>

<h2>9. Children</h2>
<p>Our programmes are aimed at students and career seekers. If you believe we have collected data from a child without appropriate consent, contact us and we will take reasonable steps to delete it.</p>

<h2>10. Updates</h2>
<p>We may update this Privacy Policy from time to time. The “effective” or “last reviewed” date on this page will change when we do. Continued use of the site after updates means you acknowledge the revised policy.</p>
""",
    ),
    "terms": (
        "Terms of Use",
        """
<h2>1. Agreement</h2>
<p>These Terms of Use govern access to the public website, student registration flows, and related online services operated by <strong>{institute_name}</strong>. By using this site you agree to these Terms. If you do not agree, please do not use the site.</p>

<h2>2. Who may use the site</h2>
<p>You must provide accurate information when submitting enquiries, registering, or creating an account. You are responsible for keeping login credentials confidential and for activity under your account. Notify us promptly at <a href="mailto:{support_email}">{support_email}</a> if you suspect unauthorised access.</p>

<h2>3. Campus services</h2>
<ul>
  <li>Programme descriptions, schedules, fees, trainers, and placement outcomes on this site are informational and may change.</li>
  <li>Enrolment, seat confirmation, and fee payment are governed by the offer letter, invoice, or enrolment agreement issued by {institute_name}.</li>
  <li>Placement support, mock interviews, and coaching tools are educational aids. They do not guarantee a job, interview shortlist, or specific package.</li>
  <li>Certificates are issued only after completing the requirements published for that programme.</li>
</ul>

<h2>4. Acceptable use</h2>
<p>You agree not to:</p>
<ul>
  <li>Misuse forms, scrape the site aggressively, or attempt to disrupt security or availability.</li>
  <li>Upload unlawful, infringing, defamatory, or harmful content.</li>
  <li>Share another person’s personal data without authority.</li>
  <li>Impersonate the campus, staff, or other students.</li>
  <li>Reverse engineer or circumvent access controls on campus software, except where law expressly allows.</li>
</ul>

<h2>5. Intellectual property</h2>
<p>Site design, logos, course materials, templates, and written content belong to {institute_name} or its licensors. You may view and download materials only for personal learning related to an enrolled programme, unless we grant written permission otherwise. You may not republish paid course content or assessment materials.</p>

<h2>6. Third-party links and tools</h2>
<p>The site may link to employer portals, payment gateways, or partner tools. Those services have their own terms and privacy practices. {institute_name} is not responsible for third-party sites you choose to visit.</p>

<h2>7. Fees and taxes</h2>
<p>Fees, taxes, and payment schedules are shown at checkout or in campus invoices. Refund eligibility is described in our <a href="/legal/refund">Refund Policy</a>. Chargebacks filed in bad faith may lead to account suspension and collection of amounts still owed.</p>

<h2>8. Disclaimers</h2>
<p>The site and educational tools are provided on an “as available” basis. To the fullest extent permitted by law, {institute_name} disclaims warranties of uninterrupted access, error-free operation, or fitness for a particular hiring outcome. Learning outcomes depend on student effort, attendance, and market conditions.</p>

<h2>9. Limitation of liability</h2>
<p>To the fullest extent permitted by law, {institute_name} is not liable for indirect, incidental, special, or consequential damages, or for lost profits, data, or opportunities arising from use of the site or training services. Our aggregate liability for claims relating to the site in any twelve-month period is limited to the fees you paid to {institute_name} for the programme giving rise to the claim (or INR 5,000 if no fees were paid).</p>

<h2>10. Suspension and termination</h2>
<p>We may suspend or terminate access for policy violations, non-payment, security risk, or legal requirement. Provisions that by nature should survive (including IP, disclaimers, and liability limits) continue after termination.</p>

<h2>11. Governing law</h2>
<p>These Terms are governed by the laws of India, without regard to conflict-of-law rules. Courts at the campus’s primary operating city have exclusive jurisdiction, unless mandatory consumer law says otherwise.</p>

<h2>12. Contact</h2>
<p>Questions about these Terms: <a href="mailto:{support_email}">{support_email}</a>.</p>
""",
    ),
    "refund": (
        "Refund Policy",
        """
<h2>1. Scope</h2>
<p>This Refund Policy applies to course fees and related charges paid to <strong>{institute_name}</strong> for programmes marketed on this campus website. It does not cover third-party exam fees, employer assessments, or tools billed directly by other providers.</p>

<h2>2. Cooling-off for new enrolments</h2>
<p>If you cancel in writing within <strong>7 days</strong> of fee payment <em>and</em> before the batch start date (or before accessing paid live sessions / downloadable course kits, whichever is earlier), you may request a full refund of the programme fee paid, minus any non-refundable registration or gateway charges clearly disclosed at checkout.</p>

<h2>3. Withdrawal after batch start</h2>
<ul>
  <li><strong>Before 10% of scheduled sessions</strong> (or within 14 days of start, whichever is earlier): up to 70% of the programme fee may be refunded.</li>
  <li><strong>Between 10% and 25% of sessions completed</strong>: up to 40% of the programme fee may be refunded.</li>
  <li><strong>After 25% of sessions completed</strong>, or after certificate eligibility work has begun: fees are generally non-refundable.</li>
</ul>
<p>Percentages are calculated on the published programme fee for your batch, excluding taxes already remitted where law does not allow reclaim, and excluding discounts that were conditional on completion.</p>

<h2>4. Non-refundable items</h2>
<ul>
  <li>Registration / admission processing fees marked as non-refundable.</li>
  <li>Payment gateway, bank, or EMI interest charges already levied by the processor.</li>
  <li>Books, kits, or hardware once dispatched or collected.</li>
  <li>Fees for completed mock-interview packs, one-to-one coaching hours already delivered, or externally proctored exams.</li>
</ul>

<h2>5. Campus-initiated changes</h2>
<p>If {institute_name} cancels a batch or significantly changes schedule, mode, or curriculum before you complete a material portion, you may choose: (a) transfer to another batch/programme of equal value, or (b) a refund of unused fees. We will communicate options by email or phone on file.</p>

<h2>6. How to request a refund</h2>
<ol>
  <li>Email <a href="mailto:{support_email}">{support_email}</a> with your full name, registered phone/email, programme name, payment reference, and reason.</li>
  <li>Our accounts team confirms eligibility against attendance and access logs.</li>
  <li>Approved refunds are initiated to the original payment method within <strong>7–14 business days</strong> after approval (banks may take additional time to post the credit).</li>
</ol>

<h2>7. Chargebacks</h2>
<p>Please contact us before raising a payment dispute. Unauthorised chargebacks for delivered training may be contested with evidence of enrolment and attendance, and can result in suspension of campus account access until resolved.</p>

<h2>8. Transfers and credits</h2>
<p>At our discretion, unused fee value may be converted to a campus credit valid for 6 months toward another programme, instead of a cash refund, when that better matches your goals.</p>

<h2>9. Contact</h2>
<p>Refund desk: <a href="mailto:{support_email}">{support_email}</a>. Include “Refund request” in the subject line for faster routing.</p>
""",
    ),
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (s or "item")[:140]


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


# ---- serializers ----
def location_out(row: InstituteLocation) -> dict:
    return {
        "id": str(row.id), "name": row.name, "address_line": row.address_line, "city": row.city,
        "state": row.state, "postal_code": row.postal_code, "phone": row.phone,
        "is_primary": row.is_primary, "hostname": row.hostname, "status": row.status,
    }


def _trainer_details(row: InstituteTrainer) -> dict:
    raw = getattr(row, "details", None)
    details = dict(raw) if isinstance(raw, dict) else {}
    # Never return decrypted bank account; only configured flag.
    comp = details.get("compensation") if isinstance(details.get("compensation"), dict) else {}
    if comp.get("bank_account_number_encrypted") or comp.get("bank_account_number"):
        comp = {
            **{k: v for k, v in comp.items() if k not in ("bank_account_number", "bank_account_number_encrypted")},
            "bank_account_configured": True,
        }
        details = {**details, "compensation": comp}
    return details


def trainer_out(row: InstituteTrainer) -> dict:
    return {
        "id": str(row.id),
        "trainer_code": getattr(row, "trainer_code", "") or "",
        "first_name": getattr(row, "first_name", "") or "",
        "middle_name": getattr(row, "middle_name", "") or "",
        "last_name": getattr(row, "last_name", "") or "",
        "name": row.name, "title": row.title, "bio": row.bio,
        "photo_url": row.photo_url, "email": row.email, "phone": row.phone,
        "is_public": row.is_public, "status": row.status,
        "location_id": str(row.location_id) if row.location_id else None,
        "user_id": str(row.user_id) if row.user_id else None,
        "details": _trainer_details(row),
        "created_at": _iso(row.created_at) if getattr(row, "created_at", None) else None,
        "updated_at": _iso(row.updated_at) if getattr(row, "updated_at", None) else None,
    }


def _gen_trainer_code(first: str, last: str = "") -> str:
    base = _slugify(f"{first}{last}".strip() or "trainer").upper().replace("-", "")[:8] or "TRAINER"
    return f"TRN-{base}-{secrets.token_hex(2).upper()}"


def _normalize_course_attachments(raw) -> list[dict]:
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "").strip().lower()
        if kind not in ("image", "video", "pdf"):
            continue
        url = str(item.get("url") or "").strip()[:500]
        if not url:
            continue
        out.append({
            "id": str(item.get("id") or uuid.uuid4()),
            "kind": kind,
            "url": url,
            "name": str(item.get("name") or "")[:200],
        })
    return out[:40]


def _sync_course_primary_media(row: InstituteCourse, attachments: list[dict]) -> None:
    images = [a["url"] for a in attachments if a["kind"] == "image"]
    videos = [a["url"] for a in attachments if a["kind"] == "video"]
    pdfs = [a["url"] for a in attachments if a["kind"] == "pdf"]
    if images:
        row.cover_url = images[0][:500]
    if videos:
        row.video_url = videos[0][:500]
    if pdfs:
        row.brochure_pdf_url = pdfs[0][:500]


def _course_details(row: InstituteCourse) -> dict:
    raw = getattr(row, "details", None)
    return dict(raw) if isinstance(raw, dict) else {}


def course_out(row: InstituteCourse) -> dict:
    attachments = _normalize_course_attachments(getattr(row, "attachments", None) or [])
    if not attachments:
        # Back-compat: surface legacy single fields as attachment list.
        if row.cover_url:
            attachments.append({"id": "legacy-cover", "kind": "image", "url": row.cover_url, "name": "Cover"})
        if getattr(row, "video_url", None):
            attachments.append({"id": "legacy-video", "kind": "video", "url": row.video_url, "name": "Video"})
        if getattr(row, "brochure_pdf_url", None):
            attachments.append({"id": "legacy-pdf", "kind": "pdf", "url": row.brochure_pdf_url, "name": "Brochure"})
    return {
        "id": str(row.id), "slug": row.slug, "title": row.title, "summary": row.summary,
        "description": row.description, "duration_label": row.duration_label,
        "fee_cents": row.fee_cents, "currency": row.currency, "cover_url": row.cover_url,
        "video_url": getattr(row, "video_url", "") or "",
        "brochure_pdf_url": getattr(row, "brochure_pdf_url", "") or "",
        "attachments": attachments,
        "course_code": getattr(row, "course_code", "") or "",
        "category": getattr(row, "category", "") or "",
        "subcategory": getattr(row, "subcategory", "") or "",
        "course_type": getattr(row, "course_type", "") or "",
        "level": getattr(row, "level", "") or "",
        "visibility": getattr(row, "visibility", "") or "public",
        "details": _course_details(row),
        "is_published": row.is_published, "status": row.status,
        "trainer_id": str(row.trainer_id) if row.trainer_id else None,
        "location_id": str(row.location_id) if row.location_id else None,
        "created_at": _iso(row.created_at) if getattr(row, "created_at", None) else None,
        "updated_at": _iso(row.updated_at) if getattr(row, "updated_at", None) else None,
    }


def _gen_course_code(title: str) -> str:
    base = _slugify(title).upper().replace("-", "")[:10] or "COURSE"
    return f"CRS-{base}-{secrets.token_hex(2).upper()}"


def batch_out(row: InstituteBatch) -> dict:
    return {
        "id": str(row.id), "name": row.name, "course_id": str(row.course_id),
        "location_id": str(row.location_id) if row.location_id else None,
        "starts_on": _iso(row.starts_on), "ends_on": _iso(row.ends_on), "status": row.status,
    }


def live_out(row: InstituteLiveClass) -> dict:
    invitees = getattr(row, "invitee_user_ids", None)
    if not isinstance(invitees, list):
        invitees = []
    return {
        "id": str(row.id), "title": row.title, "course_id": str(row.course_id) if row.course_id else None,
        "batch_id": str(row.batch_id) if row.batch_id else None,
        "trainer_id": str(row.trainer_id) if row.trainer_id else None,
        "starts_at": _iso(row.starts_at), "ends_at": _iso(row.ends_at),
        "join_url": row.join_url, "zoom_meeting_id": row.zoom_meeting_id, "status": row.status,
        "invitee_user_ids": [str(x) for x in invitees],
        "invitee_count": len(invitees),
        "agenda": getattr(row, "agenda", "") or "",
        "meeting_mode": getattr(row, "meeting_mode", "online") or "online",
    }


def _assessment_details(row: InstituteAssessment) -> dict:
    raw = getattr(row, "details", None)
    return dict(raw) if isinstance(raw, dict) else {}


def _gen_assessment_code(title: str) -> str:
    base = _slugify(title).upper().replace("-", "")[:10] or "TEST"
    return f"ASM-{base}-{secrets.token_hex(2).upper()}"


def question_out(row: InstituteAssessmentQuestion, *, with_answers: bool = False) -> dict:
    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    out = {
        "id": str(row.id),
        "title": getattr(row, "title", "") or "",
        "question_type": getattr(row, "question_type", "mcq") or "mcq",
        "prompt": row.prompt,
        "choices": row.choices or [],
        "points": row.points,
        "sort_order": row.sort_order,
        "details": details,
    }
    if with_answers:
        out["correct_choice_ids"] = row.correct_choice_ids or []
    return out


def assessment_out(row: InstituteAssessment, *, with_answers: bool = False) -> dict:
    return {
        "id": str(row.id),
        "title": row.title,
        "assessment_code": getattr(row, "assessment_code", "") or "",
        "assessment_type": getattr(row, "assessment_type", "") or "",
        "category": getattr(row, "category", "") or "",
        "difficulty": getattr(row, "difficulty", "") or "",
        "language": getattr(row, "language", "") or "English",
        "instructions": row.instructions,
        "pass_percent": row.pass_percent,
        "time_limit_minutes": row.time_limit_minutes,
        "max_attempts": row.max_attempts,
        "total_marks": getattr(row, "total_marks", 0) or 0,
        "shuffle_questions": row.shuffle_questions,
        "is_published": row.is_published,
        "status": row.status,
        "course_id": str(row.course_id) if row.course_id else None,
        "batch_id": str(row.batch_id) if row.batch_id else None,
        "trainer_id": str(row.trainer_id) if getattr(row, "trainer_id", None) else None,
        "location_id": str(row.location_id) if getattr(row, "location_id", None) else None,
        "starts_at": _iso(getattr(row, "starts_at", None)),
        "ends_at": _iso(getattr(row, "ends_at", None)),
        "details": _assessment_details(row),
        "with_answers": with_answers,
    }


def cert_template_out(row: InstituteCertificateTemplate) -> dict:
    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    return {
        "id": str(row.id),
        "name": row.name,
        "title_line": getattr(row, "title_line", "") or "Certificate of Completion",
        "subtitle": getattr(row, "subtitle", "") or "",
        "signatory_name": row.signatory_name or "",
        "signatory_title": row.signatory_title or "",
        "secondary_signatory_name": getattr(row, "secondary_signatory_name", "") or "",
        "secondary_signatory_title": getattr(row, "secondary_signatory_title", "") or "",
        "body_html": row.body_html or "",
        "logo_url": getattr(row, "logo_url", "") or "",
        "seal_url": getattr(row, "seal_url", "") or "",
        "accent_color": getattr(row, "accent_color", "") or "#284878",
        "footer_text": getattr(row, "footer_text", "") or "",
        "show_qr": bool(getattr(row, "show_qr", True)),
        "show_verify_url": bool(getattr(row, "show_verify_url", True)),
        "is_default": bool(row.is_default),
        "status": getattr(row, "status", "active") or "active",
        "details": details,
    }


def cert_out(row: InstituteCertificate) -> dict:
    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    return {
        "id": str(row.id),
        "public_code": row.public_code,
        "certificate_number": getattr(row, "certificate_number", "") or "",
        "student_name": row.student_name,
        "course_title": row.course_title,
        "grade": getattr(row, "grade", "") or "",
        "score_percent": getattr(row, "score_percent", 0) or 0,
        "completion_date": getattr(row, "completion_date", "") or "",
        "validity": getattr(row, "validity", "") or "",
        "batch_name": getattr(row, "batch_name", "") or "",
        "trainer_name": getattr(row, "trainer_name", "") or "",
        "duration_text": getattr(row, "duration_text", "") or "",
        "skills_text": getattr(row, "skills_text", "") or "",
        "remarks": getattr(row, "remarks", "") or "",
        "issued_at": _iso(row.issued_at),
        "status": row.status,
        "revoke_reason": row.revoke_reason,
        "user_id": str(row.user_id),
        "course_id": str(row.course_id) if row.course_id else None,
        "template_id": str(row.template_id) if row.template_id else None,
        "content_hash": row.content_hash or "",
        "details": details,
        "pdf_url": f"/api/site/campus-os/certificates/{row.public_code}/pdf" if row.public_code else "",
    }


def blog_out(row: InstituteBlogPost) -> dict:
    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    gallery = details.get("gallery") if isinstance(details.get("gallery"), list) else []
    tags = details.get("tags") if isinstance(details.get("tags"), list) else []
    return {
        "id": str(row.id),
        "slug": row.slug,
        "title": row.title,
        "excerpt": row.excerpt,
        "body_html": row.body_html,
        "cover_url": row.cover_url,
        "author_name": getattr(row, "author_name", "") or "",
        "category": getattr(row, "category", "") or "",
        "status": getattr(row, "status", "") or ("published" if row.is_published else "draft"),
        "seo_title": getattr(row, "seo_title", "") or "",
        "seo_description": getattr(row, "seo_description", "") or "",
        "is_published": row.is_published,
        "published_at": _iso(row.published_at),
        "details": details,
        "tags": tags,
        "gallery": gallery,
        "featured": bool(details.get("featured")),
        "allow_comments": bool(details.get("allow_comments")),
        "created_at": _iso(getattr(row, "created_at", None)),
    }


def _legal_details(row: InstituteLegalPage) -> dict:
    raw = getattr(row, "details", None)
    return dict(raw) if isinstance(raw, dict) else {}


def legal_out(row: InstituteLegalPage) -> dict:
    details = _legal_details(row)
    return {
        "id": str(row.id),
        "page_key": row.page_key,
        "title": row.title,
        "summary": getattr(row, "summary", "") or "",
        "body_html": row.body_html,
        "version": getattr(row, "version", "") or "1.0",
        "effective_on": getattr(row, "effective_on", "") or "",
        "last_reviewed_on": getattr(row, "last_reviewed_on", "") or "",
        "legal_entity_name": getattr(row, "legal_entity_name", "") or "",
        "jurisdiction": getattr(row, "jurisdiction", "") or "",
        "contact_email": getattr(row, "contact_email", "") or "",
        "contact_phone": getattr(row, "contact_phone", "") or "",
        "seo_title": getattr(row, "seo_title", "") or "",
        "seo_description": getattr(row, "seo_description", "") or "",
        "governing_law": str(details.get("governing_law") or ""),
        "data_controller": str(details.get("data_controller") or ""),
        "retention_note": str(details.get("retention_note") or ""),
        "complaint_process": str(details.get("complaint_process") or ""),
        "details": details,
        "is_published": row.is_published,
        "updated_at": _iso(getattr(row, "updated_at", None)),
    }


def social_account_out(row: InstituteSocialAccount) -> dict:
    authenticated = bool(getattr(row, "token_ciphertext", None))
    # Never report "connected" without a stored access token (OAuth / pasted token).
    status = str(row.status or "")
    if status == "connected" and not authenticated:
        status = "local"
    return {
        "id": str(row.id),
        "network": row.network,
        "account_name": row.account_name,
        "external_id": row.external_id,
        "status": status,
        "last_error": row.last_error,
        "authenticated": authenticated,
        "connected": authenticated,
        "auth_mode": "token" if authenticated else "local",
    }


def _social_variants_clean(variants: dict | None) -> dict:
    raw = dict(variants or {})
    raw.pop("__meta", None)
    return raw


def _social_account_ids(variants: dict | None) -> list[str]:
    meta = (variants or {}).get("__meta") if isinstance(variants, dict) else None
    if not isinstance(meta, dict):
        return []
    ids = meta.get("account_ids")
    if not isinstance(ids, list):
        return []
    return [str(x) for x in ids if x]


def social_post_out(row: InstituteSocialPost) -> dict:
    variants = dict(row.variants or {})
    return {
        "id": str(row.id),
        "body": row.body,
        "variants": _social_variants_clean(variants),
        "media_urls": row.media_urls or [],
        "account_ids": _social_account_ids(variants),
        "scheduled_at": _iso(row.scheduled_at),
        "status": row.status,
        "created_at": _iso(getattr(row, "created_at", None)),
        "updated_at": _iso(getattr(row, "updated_at", None)),
        "ai_assisted": bool((variants.get("__meta") or {}).get("ai_assisted")) if isinstance(variants.get("__meta"), dict) else False,
    }


def _event_details(row: InstituteEvent) -> dict:
    raw = getattr(row, "details", None)
    return dict(raw) if isinstance(raw, dict) else {}


def _gen_event_code(title: str) -> str:
    base = _slugify(title).upper().replace("-", "")[:10] or "EVENT"
    return f"EVT-{base}-{secrets.token_hex(2).upper()}"


def event_out(row: InstituteEvent) -> dict:
    return {
        "id": str(row.id),
        "event_code": getattr(row, "event_code", "") or "",
        "event_type": getattr(row, "event_type", "") or "",
        "category": getattr(row, "category", "") or "",
        "slug": row.slug,
        "title": row.title,
        "summary": row.summary,
        "body_html": row.body_html,
        "cover_url": getattr(row, "cover_url", "") or "",
        "meeting_url": getattr(row, "meeting_url", "") or "",
        "venue": getattr(row, "venue", "") or "",
        "starts_at": _iso(row.starts_at),
        "ends_at": _iso(row.ends_at),
        "capacity": getattr(row, "capacity", 0) or 0,
        "status": getattr(row, "status", "draft") or "draft",
        "is_published": row.is_published,
        "location_id": str(row.location_id) if row.location_id else None,
        "details": _event_details(row),
    }


def fee_plan_out(row: InstituteFeePlan) -> dict:
    return {
        "id": str(row.id), "name": row.name, "total_cents": row.total_cents,
        "currency": row.currency, "installment_count": row.installment_count,
        "status": row.status, "course_id": str(row.course_id) if row.course_id else None,
    }


def student_fee_out(row: InstituteStudentFee) -> dict:
    return {
        "id": str(row.id), "label": row.label, "amount_cents": row.amount_cents,
        "currency": row.currency, "due_at": _iso(row.due_at), "paid_at": _iso(row.paid_at),
        "refunded_cents": row.refunded_cents, "refund_note": row.refund_note,
        "status": row.status, "user_id": str(row.user_id),
        "course_id": str(row.course_id) if row.course_id else None,
    }


# ---- locations ----
def list_locations(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteLocation).where(InstituteLocation.institute_id == institute.id)
                      .order_by(InstituteLocation.is_primary.desc(), InstituteLocation.name)).all()
    return [location_out(r) for r in rows]


def get_location(db: Session, institute: Institute, location_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_LOCATIONS)
    row = db.scalar(select(InstituteLocation).where(
        InstituteLocation.id == location_id, InstituteLocation.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Location not found.", 404)
    return location_out(row)


def create_location(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_LOCATIONS)
    count = db.scalar(select(func.count()).select_from(InstituteLocation)
                      .where(InstituteLocation.institute_id == institute.id)) or 0
    entitlements.assert_cap(db, institute, "locations_max", int(count))
    status = str(body.get("status") or "active").strip().lower()[:16]
    if status not in ("active", "inactive", "archived"):
        status = "active"
    is_primary = bool(body.get("is_primary"))
    if is_primary:
        # Only one primary branch per institute.
        for other in db.scalars(select(InstituteLocation).where(
            InstituteLocation.institute_id == institute.id,
            InstituteLocation.is_primary.is_(True),
        )).all():
            other.is_primary = False
    elif count == 0:
        is_primary = True
    row = InstituteLocation(
        institute_id=institute.id,
        name=str(body.get("name") or "").strip()[:120] or "Branch",
        address_line=str(body.get("address_line") or "")[:255],
        city=str(body.get("city") or "")[:100],
        state=str(body.get("state") or "")[:100],
        postal_code=str(body.get("postal_code") or "")[:16],
        phone=str(body.get("phone") or "")[:40],
        is_primary=is_primary,
        hostname=str(body.get("hostname") or "")[:253],
        status=status,
    )
    db.add(row)
    db.flush()
    return location_out(row)


def update_location(db: Session, institute: Institute, location_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_LOCATIONS)
    row = db.scalar(select(InstituteLocation).where(
        InstituteLocation.id == location_id, InstituteLocation.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Location not found.", 404)
    if body.get("name") is not None:
        row.name = str(body.get("name") or "").strip()[:120] or row.name
    for field, maxlen in (
        ("address_line", 255),
        ("city", 100),
        ("state", 100),
        ("postal_code", 16),
        ("phone", 40),
        ("hostname", 253),
    ):
        if field in body:
            setattr(row, field, str(body.get(field) or "")[:maxlen])
    if body.get("status") is not None:
        status = str(body.get("status") or "active").strip().lower()[:16]
        if status not in ("active", "inactive", "archived"):
            status = "active"
        row.status = status
    if "is_primary" in body:
        is_primary = bool(body.get("is_primary"))
        if is_primary:
            for other in db.scalars(select(InstituteLocation).where(
                InstituteLocation.institute_id == institute.id,
                InstituteLocation.is_primary.is_(True),
                InstituteLocation.id != row.id,
            )).all():
                other.is_primary = False
            row.is_primary = True
        else:
            row.is_primary = False
    db.flush()
    return location_out(row)


# ---- trainers / courses ----
def _public_trainer_details(raw) -> dict:
    """Only publish profile sections safe for the public campus site."""
    details = dict(raw) if isinstance(raw, dict) else {}
    out: dict = {}
    for key in (
        "skills",
        "experience_years",
        "professional",
        "education",
        "certifications",
        "capabilities",
        "availability",
    ):
        if key in details:
            out[key] = details[key]
    # Never expose compensation / documents / employment / portal / home address.
    return out


def public_trainer_out(row: InstituteTrainer) -> dict:
    return {
        "id": str(row.id),
        "trainer_code": getattr(row, "trainer_code", "") or "",
        "first_name": getattr(row, "first_name", "") or "",
        "middle_name": getattr(row, "middle_name", "") or "",
        "last_name": getattr(row, "last_name", "") or "",
        "name": row.name,
        "title": row.title,
        "bio": row.bio,
        "photo_url": row.photo_url,
        "location_id": str(row.location_id) if row.location_id else None,
        "details": _public_trainer_details(_trainer_details(row)),
    }


def list_trainers(db: Session, institute: Institute, *, public_only: bool = False) -> list[dict]:
    stmt = select(InstituteTrainer).where(InstituteTrainer.institute_id == institute.id)
    if public_only:
        stmt = stmt.where(InstituteTrainer.is_public.is_(True), InstituteTrainer.status == "active")
    rows = db.scalars(stmt.order_by(InstituteTrainer.name)).all()
    if public_only:
        return [public_trainer_out(r) for r in rows]
    return [trainer_out(r) for r in rows]


def get_public_trainer(db: Session, institute: Institute, trainer_id: str) -> dict:
    try:
        tid = uuid.UUID(str(trainer_id))
    except ValueError as exc:
        raise AppError("NOT_FOUND", "Trainer not found.", 404) from exc
    row = db.scalar(
        select(InstituteTrainer).where(
            InstituteTrainer.id == tid,
            InstituteTrainer.institute_id == institute.id,
            InstituteTrainer.is_public.is_(True),
            InstituteTrainer.status == "active",
        )
    )
    if row is None:
        raise AppError("NOT_FOUND", "Trainer not found.", 404)
    return public_trainer_out(row)


def get_trainer(db: Session, institute: Institute, trainer_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_TRAINERS)
    row = db.scalar(select(InstituteTrainer).where(
        InstituteTrainer.id == trainer_id, InstituteTrainer.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Trainer not found.", 404)
    return trainer_out(row)


def upsert_trainer(db: Session, institute: Institute, body: dict, trainer_id: uuid.UUID | None = None) -> dict:
    entitlements.assert_module(db, institute, MODULE_TRAINERS)
    creating = trainer_id is None
    if trainer_id:
        row = db.scalar(select(InstituteTrainer).where(
            InstituteTrainer.id == trainer_id, InstituteTrainer.institute_id == institute.id))
        if row is None:
            raise AppError("NOT_FOUND", "Trainer not found.", 404)
    else:
        row = InstituteTrainer(institute_id=institute.id)
        db.add(row)

    first = str(body.get("first_name") or getattr(row, "first_name", "") or "").strip()[:80]
    middle = str(body.get("middle_name") or getattr(row, "middle_name", "") or "").strip()[:80]
    last = str(body.get("last_name") or getattr(row, "last_name", "") or "").strip()[:80]
    if "first_name" in body or "last_name" in body or "middle_name" in body:
        row.first_name = first
        row.middle_name = middle
        row.last_name = last
        composed = " ".join(p for p in (first, middle, last) if p).strip()
        if composed:
            row.name = composed[:120]
    elif "name" in body:
        row.name = str(body.get("name") or "")[:120]

    if creating or "trainer_code" in body:
        code = str(body.get("trainer_code") or getattr(row, "trainer_code", "") or "").strip()[:64]
        row.trainer_code = code or _gen_trainer_code(first or row.name, last)

    for key in ("title", "bio", "photo_url", "email", "phone", "status"):
        if key in body:
            setattr(row, key, str(body.get(key) or "")[:320 if key == "email" else (500 if key == "photo_url" else 255)])
    if "email" in body and not str(body.get("email") or "").strip():
        raise AppError("VALIDATION", "Email address is required.", 422)
    if creating and not (row.email or "").strip():
        raise AppError("VALIDATION", "Email address is required.", 422)
    if "phone" in body and creating and not str(body.get("phone") or "").strip():
        raise AppError("VALIDATION", "Mobile number is required.", 422)
    if creating and not (row.first_name or row.name):
        raise AppError("VALIDATION", "First name is required.", 422)

    if "status" in body:
        status = str(body.get("status") or "active").strip().lower()[:16]
        if status not in ("active", "inactive", "on_leave", "archived"):
            status = "active"
        row.status = status
    if "is_public" in body:
        row.is_public = bool(body["is_public"])
    if body.get("location_id"):
        row.location_id = uuid.UUID(str(body["location_id"]))
    elif "location_id" in body and not body.get("location_id"):
        row.location_id = None

    if "details" in body and isinstance(body.get("details"), dict):
        details = dict(body["details"])
        comp = details.get("compensation") if isinstance(details.get("compensation"), dict) else None
        if isinstance(comp, dict):
            comp = dict(comp)
            raw_acct = str(comp.pop("bank_account_number", "") or "").strip()
            if raw_acct:
                comp["bank_account_number_encrypted"] = encrypt_secret(raw_acct)
            elif body.get("clear_bank_account"):
                comp.pop("bank_account_number_encrypted", None)
            details["compensation"] = comp
        # Sync designation into title when provided
        prof = details.get("professional") if isinstance(details.get("professional"), dict) else {}
        if prof.get("designation") and "title" not in body:
            row.title = str(prof.get("designation") or "")[:120]
        if prof.get("summary") and "bio" not in body:
            row.bio = str(prof.get("summary") or "")
        if prof.get("photo_url") and "photo_url" not in body:
            row.photo_url = str(prof.get("photo_url") or "")[:500]
        personal = details.get("personal") if isinstance(details.get("personal"), dict) else {}
        if personal.get("whatsapp") and not row.phone:
            pass
        row.details = details

    db.flush()
    return trainer_out(row)


def list_courses(db: Session, institute: Institute, *, published_only: bool = False) -> list[dict]:
    stmt = select(InstituteCourse).where(InstituteCourse.institute_id == institute.id)
    if published_only:
        stmt = stmt.where(InstituteCourse.is_published.is_(True))
    rows = db.scalars(stmt.order_by(InstituteCourse.created_at.desc())).all()
    return [course_out(r) for r in rows]


def get_course(db: Session, institute: Institute, course_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_COURSES)
    row = db.scalar(select(InstituteCourse).where(
        InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Course not found.", 404)
    return course_out(row)


def get_public_course(db: Session, institute: Institute, slug_or_id: str) -> dict:
    """Published course by slug or UUID for the public campus site."""
    key = str(slug_or_id or "").strip()
    if not key:
        raise AppError("NOT_FOUND", "Course not found.", 404)
    stmt = select(InstituteCourse).where(
        InstituteCourse.institute_id == institute.id,
        InstituteCourse.is_published.is_(True),
    )
    row = None
    try:
        course_id = uuid.UUID(key)
        row = db.scalar(stmt.where(InstituteCourse.id == course_id))
    except (TypeError, ValueError):
        row = None
    if row is None:
        row = db.scalar(stmt.where(InstituteCourse.slug == key))
    if row is None:
        raise AppError("NOT_FOUND", "Course not found.", 404)
    return course_out(row)


def upsert_course(db: Session, institute: Institute, body: dict, course_id: uuid.UUID | None = None) -> dict:
    entitlements.assert_module(db, institute, MODULE_COURSES)
    creating = course_id is None
    if course_id:
        row = db.scalar(select(InstituteCourse).where(
            InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
        if row is None:
            raise AppError("NOT_FOUND", "Course not found.", 404)
    else:
        count = db.scalar(select(func.count()).select_from(InstituteCourse)
                          .where(InstituteCourse.institute_id == institute.id)) or 0
        entitlements.assert_cap(db, institute, "courses_max", int(count))
        row = InstituteCourse(institute_id=institute.id)
        db.add(row)
    title = str(body.get("title") or row.title or "Course").strip()[:200]
    if not title:
        raise AppError("VALIDATION", "Course name is required.", 422)
    row.title = title
    row.slug = _slugify(str(body.get("slug") or row.slug or title))
    row.summary = str(body.get("summary") or row.summary or "")
    row.description = str(body.get("description") or row.description or "")
    row.duration_label = str(body.get("duration_label") or row.duration_label or "")[:80]
    if "fee_cents" in body:
        row.fee_cents = max(0, int(body.get("fee_cents") or 0))
    if "currency" in body:
        row.currency = str(body.get("currency") or "INR")[:3].upper()
    if "course_code" in body or creating:
        code = str(body.get("course_code") or getattr(row, "course_code", "") or "").strip()[:64]
        row.course_code = code or _gen_course_code(title)
    for key in ("category", "subcategory", "course_type", "level", "visibility"):
        if key in body:
            setattr(row, key, str(body.get(key) or "")[:120 if key in ("category", "subcategory") else 64])
    if "details" in body and isinstance(body.get("details"), dict):
        row.details = body["details"]
        delivery = body["details"].get("delivery") if isinstance(body["details"].get("delivery"), dict) else {}
        if delivery.get("duration_value") is not None:
            unit = str(delivery.get("duration_unit") or "weeks")
            row.duration_label = f"{delivery.get('duration_value')} {unit}"[:80]
        fees = body["details"].get("fees") if isinstance(body["details"].get("fees"), dict) else {}
        if fees.get("course_fee_rupees") is not None and "fee_cents" not in body:
            try:
                row.fee_cents = max(0, int(round(float(fees.get("course_fee_rupees") or 0) * 100)))
            except (TypeError, ValueError):
                pass
        if fees.get("currency"):
            row.currency = str(fees.get("currency") or "INR")[:3].upper()
    if "attachments" in body:
        attachments = _normalize_course_attachments(body.get("attachments"))
        row.attachments = attachments
        _sync_course_primary_media(row, attachments)
        if not attachments:
            if "cover_url" not in body:
                row.cover_url = ""
            if "video_url" not in body:
                row.video_url = ""
            if "brochure_pdf_url" not in body:
                row.brochure_pdf_url = ""
    if "cover_url" in body and "attachments" not in body:
        row.cover_url = str(body.get("cover_url") or "")[:500]
    if "video_url" in body and "attachments" not in body:
        row.video_url = str(body.get("video_url") or "")[:500]
    if "brochure_pdf_url" in body and "attachments" not in body:
        row.brochure_pdf_url = str(body.get("brochure_pdf_url") or "")[:500]
    if "status" in body:
        status = str(body.get("status") or "draft").strip().lower()[:16]
        if status not in ("draft", "active", "inactive", "archived", "published"):
            status = "draft"
        if status == "published":
            status = "active"
        row.status = status
        row.is_published = status == "active"
    elif "is_published" in body:
        row.is_published = bool(body["is_published"])
        row.status = "active" if row.is_published else "draft"
    if body.get("trainer_id"):
        row.trainer_id = uuid.UUID(str(body["trainer_id"]))
    elif body.get("trainer_id") == "" or body.get("trainer_id") is None:
        if "trainer_id" in body:
            row.trainer_id = None
    if body.get("location_id"):
        row.location_id = uuid.UUID(str(body["location_id"]))
    elif "location_id" in body and not body.get("location_id"):
        row.location_id = None
    db.flush()

    # Optional inline batches on create/update
    batches = body.get("batches")
    if isinstance(batches, list):
        for raw_batch in batches:
            if not isinstance(raw_batch, dict):
                continue
            name = str(raw_batch.get("name") or "").strip()
            if not name:
                continue
            payload = {**raw_batch, "course_id": str(row.id)}
            try:
                create_batch(db, institute, payload)
            except AppError:
                continue

    return course_out(row)


def list_batches(db: Session, institute: Institute, course_id: uuid.UUID | None = None) -> list[dict]:
    stmt = select(InstituteBatch).where(InstituteBatch.institute_id == institute.id)
    if course_id:
        stmt = stmt.where(InstituteBatch.course_id == course_id)
    return [batch_out(r) for r in db.scalars(stmt.order_by(InstituteBatch.created_at.desc())).all()]


def create_batch(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_COURSES)
    course_id = uuid.UUID(str(body.get("course_id")))
    course = db.scalar(select(InstituteCourse).where(
        InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
    if course is None:
        raise AppError("NOT_FOUND", "Course not found.", 404)
    row = InstituteBatch(
        institute_id=institute.id, course_id=course_id,
        name=str(body.get("name") or "Batch")[:120],
        status=str(body.get("status") or "upcoming")[:16],
    )
    if body.get("location_id"):
        row.location_id = uuid.UUID(str(body["location_id"]))
    for key, attr in (("starts_on", "starts_on"), ("start_date", "starts_on"), ("ends_on", "ends_on"), ("end_date", "ends_on")):
        raw = body.get(key)
        if not raw:
            continue
        try:
            setattr(row, attr, datetime.fromisoformat(str(raw).replace("Z", "+00:00")))
        except ValueError:
            pass
    db.add(row)
    db.flush()
    return batch_out(row)


def attendance_out(db: Session, row: InstituteAttendance) -> dict:
    from backend.app.models import User

    batch = db.get(InstituteBatch, row.batch_id)
    user = db.get(User, row.user_id)
    student_name = ""
    student_email = ""
    if user is not None:
        student_name = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
        student_email = getattr(user, "email", "") or ""
    return {
        "id": str(row.id),
        "batch_id": str(row.batch_id),
        "batch_name": (batch.name if batch is not None else "") or "",
        "course_id": str(batch.course_id) if batch is not None and batch.course_id else None,
        "user_id": str(row.user_id),
        "student_name": student_name,
        "student_email": student_email,
        "session_date": row.session_date or "",
        "present": bool(row.present),
        "note": row.note or "",
        "created_at": _iso(getattr(row, "created_at", None)),
        "updated_at": _iso(getattr(row, "updated_at", None)),
    }


def mark_attendance(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_ATTENDANCE)
    batch_id = uuid.UUID(str(body["batch_id"]))
    user_id = uuid.UUID(str(body["user_id"]))
    session_date = str(body.get("session_date") or _now().date().isoformat())[:10]
    batch = db.scalar(select(InstituteBatch).where(
        InstituteBatch.id == batch_id,
        InstituteBatch.institute_id == institute.id,
    ))
    if batch is None:
        raise AppError("NOT_FOUND", "Batch not found.", 404)
    row = db.scalar(select(InstituteAttendance).where(
        InstituteAttendance.batch_id == batch_id,
        InstituteAttendance.user_id == user_id,
        InstituteAttendance.session_date == session_date,
    ))
    if row is None:
        row = InstituteAttendance(
            institute_id=institute.id, batch_id=batch_id, user_id=user_id, session_date=session_date,
        )
        db.add(row)
    row.present = bool(body.get("present", True))
    row.note = str(body.get("note") or "")[:255]
    db.flush()
    return attendance_out(db, row)


def _parse_iso_dt(value) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _normalize_user_ids(raw) -> list[uuid.UUID]:
    out: list[uuid.UUID] = []
    seen: set[str] = set()
    if not isinstance(raw, list):
        return out
    for item in raw:
        try:
            uid = uuid.UUID(str(item))
        except (TypeError, ValueError):
            continue
        key = str(uid)
        if key in seen:
            continue
        seen.add(key)
        out.append(uid)
    return out


def enrollment_out(row: InstituteBatchEnrollment) -> dict:
    return {
        "id": str(row.id),
        "batch_id": str(row.batch_id),
        "course_id": str(row.course_id),
        "user_id": str(row.user_id),
        "status": row.status,
    }


def list_batch_enrollments(
    db: Session,
    institute: Institute,
    *,
    course_id: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_COURSES)
    stmt = select(InstituteBatchEnrollment).where(InstituteBatchEnrollment.institute_id == institute.id)
    if course_id:
        stmt = stmt.where(InstituteBatchEnrollment.course_id == course_id)
    if batch_id:
        stmt = stmt.where(InstituteBatchEnrollment.batch_id == batch_id)
    rows = db.scalars(stmt.order_by(InstituteBatchEnrollment.created_at.desc())).all()
    return [enrollment_out(r) for r in rows]


def enroll_batch_students(db: Session, institute: Institute, body: dict) -> dict:
    """Add campus students to a course batch (idempotent)."""
    entitlements.assert_module(db, institute, MODULE_COURSES)
    batch_id = uuid.UUID(str(body["batch_id"]))
    batch = db.scalar(select(InstituteBatch).where(
        InstituteBatch.id == batch_id, InstituteBatch.institute_id == institute.id))
    if batch is None:
        raise AppError("NOT_FOUND", "Batch not found.", 404)
    user_ids = _normalize_user_ids(body.get("user_ids") or body.get("student_user_ids") or [])
    if not user_ids:
        raise AppError("VALIDATION", "Select at least one student.", 422)
    active = set(institute_service.active_student_user_ids(db, institute.id))
    added = 0
    skipped = 0
    for uid in user_ids:
        if uid not in active:
            skipped += 1
            continue
        existing = db.scalar(select(InstituteBatchEnrollment).where(
            InstituteBatchEnrollment.batch_id == batch_id,
            InstituteBatchEnrollment.user_id == uid,
        ))
        if existing:
            existing.status = "active"
            skipped += 1
            continue
        db.add(InstituteBatchEnrollment(
            institute_id=institute.id,
            batch_id=batch_id,
            course_id=batch.course_id,
            user_id=uid,
            status="active",
        ))
        added += 1
    db.flush()
    return {
        "batch_id": str(batch_id),
        "course_id": str(batch.course_id),
        "added": added,
        "skipped": skipped,
        "items": list_batch_enrollments(db, institute, batch_id=batch_id),
    }


def list_course_students(
    db: Session,
    institute: Institute,
    *,
    course_id: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
) -> list[dict]:
    """Campus students with course/batch enrollment hints for live class invite picking."""
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    from backend.app.models import User
    from backend.app.models.enums import AssignmentStatus
    from backend.app.models.institute import InstituteAssignment

    assignments = db.scalars(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.status.in_((AssignmentStatus.ACTIVE, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE)),
            InstituteAssignment.student_user_id.is_not(None),
        ).order_by(InstituteAssignment.created_at.desc())
    ).all()

    fee_user_ids: set[str] = set()
    if course_id:
        fee_user_ids = {
            str(uid) for uid in db.scalars(
                select(InstituteStudentFee.user_id).where(
                    InstituteStudentFee.institute_id == institute.id,
                    InstituteStudentFee.course_id == course_id,
                )
            ).all()
        }

    enrolled_user_ids: set[str] = set()
    batch_enrolled: set[str] = set()
    enr_stmt = select(InstituteBatchEnrollment).where(
        InstituteBatchEnrollment.institute_id == institute.id,
        InstituteBatchEnrollment.status == "active",
    )
    if course_id:
        enr_stmt = enr_stmt.where(InstituteBatchEnrollment.course_id == course_id)
    if batch_id:
        enr_stmt = enr_stmt.where(InstituteBatchEnrollment.batch_id == batch_id)
    for enr in db.scalars(enr_stmt).all():
        key = str(enr.user_id)
        enrolled_user_ids.add(key)
        if batch_id and enr.batch_id == batch_id:
            batch_enrolled.add(key)

    items: list[dict] = []
    for row in assignments:
        uid = row.student_user_id
        if uid is None:
            continue
        user = db.get(User, uid)
        name = ""
        email = ""
        if user is not None:
            name = f"{user.first_name} {user.last_name}".strip()
            email = user.email or ""
        key = str(uid)
        on_course = key in fee_user_ids or key in enrolled_user_ids
        items.append({
            "user_id": key,
            "assignment_id": str(row.id),
            "name": name or row.candidate_email or "Student",
            "email": email or row.candidate_email or "",
            "status": row.status.value if hasattr(row.status, "value") else str(row.status),
            "on_course": bool(on_course) if course_id else True,
            "on_batch": key in batch_enrolled if batch_id else key in enrolled_user_ids,
            "suggested": bool(on_course) if course_id else False,
        })

    if course_id:
        items.sort(key=lambda x: (0 if x["suggested"] or x["on_batch"] else 1, (x["name"] or "").lower()))
    return items


def create_live_class(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    join_url = str(body.get("join_url") or "")[:500]
    zoom_meeting_id = str(body.get("zoom_meeting_id") or "")[:64]
    title = str(body.get("title") or "Live class").strip()[:200] or "Live class"
    starts_at = _parse_iso_dt(body.get("starts_at"))
    ends_at = _parse_iso_dt(body.get("ends_at"))
    if starts_at and ends_at and ends_at <= starts_at:
        raise AppError("VALIDATION", "End time must be after start time.", 422)
    if not body.get("course_id"):
        raise AppError("VALIDATION", "Select a course for this live class.", 422)
    if not starts_at:
        raise AppError("VALIDATION", "Schedule start date and time is required.", 422)

    course_id = uuid.UUID(str(body["course_id"]))
    course = db.scalar(select(InstituteCourse).where(
        InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
    if course is None:
        raise AppError("NOT_FOUND", "Course not found.", 404)

    batch_id = None
    if body.get("batch_id"):
        batch_id = uuid.UUID(str(body["batch_id"]))
        batch = db.scalar(select(InstituteBatch).where(
            InstituteBatch.id == batch_id,
            InstituteBatch.institute_id == institute.id,
            InstituteBatch.course_id == course_id,
        ))
        if batch is None:
            raise AppError("NOT_FOUND", "Batch not found for this course.", 404)

    invitee_ids = _normalize_user_ids(body.get("invitee_user_ids") or body.get("student_user_ids") or [])
    if not invitee_ids:
        if batch_id:
            invitee_ids = list(db.scalars(
                select(InstituteBatchEnrollment.user_id).where(
                    InstituteBatchEnrollment.batch_id == batch_id,
                    InstituteBatchEnrollment.status == "active",
                )
            ).all())
        if not invitee_ids:
            invitee_ids = list(db.scalars(
                select(InstituteStudentFee.user_id).where(
                    InstituteStudentFee.institute_id == institute.id,
                    InstituteStudentFee.course_id == course_id,
                )
            ).all())
        if not invitee_ids and body.get("invite_all_course_students"):
            invitee_ids = [
                uuid.UUID(s["user_id"])
                for s in list_course_students(db, institute, course_id=course_id, batch_id=batch_id)
                if s.get("suggested") or s.get("on_batch")
            ]

    if not invitee_ids:
        raise AppError("VALIDATION", "Add at least one student for this live class.", 422)

    active = set(institute_service.active_student_user_ids(db, institute.id))
    invitee_ids = [uid for uid in invitee_ids if uid in active]
    if not invitee_ids:
        raise AppError("VALIDATION", "Selected students are not active on this campus.", 422)

    if batch_id and body.get("enroll_students", True):
        enroll_batch_students(db, institute, {
            "batch_id": str(batch_id),
            "user_ids": [str(uid) for uid in invitee_ids],
        })

    create_zoom = bool(body.get("create_zoom")) or (
        not join_url and bool(dict((institute.settings or {}).get("zoom") or {}).get("enabled"))
    )
    meeting_mode = str(body.get("meeting_mode") or "online").strip().lower()[:16]
    if meeting_mode not in ("online", "offline", "hybrid"):
        meeting_mode = "online"
    if create_zoom and not join_url and meeting_mode in ("online", "hybrid"):
        from backend.app.services import campus_complete_service
        try:
            meeting = campus_complete_service.create_zoom_meeting(
                institute,
                topic=title,
                start_iso=starts_at.isoformat() if starts_at else None,
            )
            join_url = str(meeting.get("join_url") or "")[:500]
            zoom_meeting_id = str(meeting.get("zoom_meeting_id") or "")[:64]
        except AppError:
            if not body.get("join_url") and bool(body.get("require_zoom")):
                raise

    row = InstituteLiveClass(
        institute_id=institute.id,
        course_id=course_id,
        title=title,
        join_url=join_url,
        zoom_meeting_id=zoom_meeting_id,
        status=str(body.get("status") or "scheduled")[:16],
        starts_at=starts_at,
        ends_at=ends_at,
        invitee_user_ids=[str(uid) for uid in invitee_ids],
        agenda=str(body.get("agenda") or "")[:5000],
        meeting_mode=meeting_mode,
    )
    if batch_id:
        row.batch_id = batch_id
    if body.get("trainer_id"):
        trainer_id = uuid.UUID(str(body["trainer_id"]))
        trainer = db.scalar(select(InstituteTrainer).where(
            InstituteTrainer.id == trainer_id, InstituteTrainer.institute_id == institute.id))
        if trainer is None:
            raise AppError("NOT_FOUND", "Trainer not found.", 404)
        row.trainer_id = trainer_id
    db.add(row)
    db.flush()

    from backend.app.services import notification_service
    for uid in invitee_ids[:100]:
        when = starts_at.strftime("%d %b %Y %H:%M") if starts_at else ""
        notification_service.notify_event(
            db, uid, "live_class",
            link="/app/campus-live",
            variables={
                "title": title,
                "message": f"Live class scheduled: {title}" + (f" · {when}" if when else ""),
            },
        )
    return live_out(row)


def list_live_classes(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteLiveClass).where(InstituteLiveClass.institute_id == institute.id)
                      .order_by(InstituteLiveClass.starts_at.desc().nullslast())).all()
    return [live_out(r) for r in rows]


def get_live_class(db: Session, institute: Institute, live_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    row = db.scalar(select(InstituteLiveClass).where(
        InstituteLiveClass.id == live_id, InstituteLiveClass.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Live class not found.", 404)
    return live_out(row)


def update_live_class(db: Session, institute: Institute, live_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    row = db.scalar(select(InstituteLiveClass).where(
        InstituteLiveClass.id == live_id, InstituteLiveClass.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Live class not found.", 404)

    if body.get("title") is not None:
        row.title = str(body.get("title") or "Live class").strip()[:200] or row.title
    if body.get("agenda") is not None:
        row.agenda = str(body.get("agenda") or "")[:5000]
    if body.get("join_url") is not None:
        row.join_url = str(body.get("join_url") or "")[:500]
    if body.get("status") is not None:
        row.status = str(body.get("status") or "scheduled")[:16]
    if body.get("meeting_mode") is not None:
        meeting_mode = str(body.get("meeting_mode") or "online").strip().lower()[:16]
        if meeting_mode not in ("online", "offline", "hybrid"):
            meeting_mode = "online"
        row.meeting_mode = meeting_mode

    starts_at = _parse_iso_dt(body.get("starts_at")) if "starts_at" in body else row.starts_at
    ends_at = _parse_iso_dt(body.get("ends_at")) if "ends_at" in body else row.ends_at
    if "starts_at" in body and body.get("starts_at") and not starts_at:
        raise AppError("VALIDATION", "Schedule start date and time is required.", 422)
    if starts_at and ends_at and ends_at <= starts_at:
        raise AppError("VALIDATION", "End time must be after start time.", 422)
    if "starts_at" in body:
        row.starts_at = starts_at
    if "ends_at" in body:
        row.ends_at = ends_at

    course_id = row.course_id
    if body.get("course_id"):
        course_id = uuid.UUID(str(body["course_id"]))
        course = db.scalar(select(InstituteCourse).where(
            InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
        if course is None:
            raise AppError("NOT_FOUND", "Course not found.", 404)
        row.course_id = course_id

    if "batch_id" in body:
        if body.get("batch_id"):
            batch_id = uuid.UUID(str(body["batch_id"]))
            batch = db.scalar(select(InstituteBatch).where(
                InstituteBatch.id == batch_id,
                InstituteBatch.institute_id == institute.id,
                InstituteBatch.course_id == course_id,
            ))
            if batch is None:
                raise AppError("NOT_FOUND", "Batch not found for this course.", 404)
            row.batch_id = batch_id
        else:
            row.batch_id = None

    if "trainer_id" in body:
        if body.get("trainer_id"):
            trainer_id = uuid.UUID(str(body["trainer_id"]))
            trainer = db.scalar(select(InstituteTrainer).where(
                InstituteTrainer.id == trainer_id, InstituteTrainer.institute_id == institute.id))
            if trainer is None:
                raise AppError("NOT_FOUND", "Trainer not found.", 404)
            row.trainer_id = trainer_id
        else:
            row.trainer_id = None

    prev_invitees = {str(x) for x in (row.invitee_user_ids or [])}
    if "invitee_user_ids" in body or "student_user_ids" in body:
        invitee_ids = _normalize_user_ids(body.get("invitee_user_ids") or body.get("student_user_ids") or [])
        if not invitee_ids:
            raise AppError("VALIDATION", "Add at least one student for this live class.", 422)
        active = set(institute_service.active_student_user_ids(db, institute.id))
        invitee_ids = [uid for uid in invitee_ids if uid in active]
        if not invitee_ids:
            raise AppError("VALIDATION", "Selected students are not active on this campus.", 422)
        row.invitee_user_ids = [str(uid) for uid in invitee_ids]
        new_ids = [uid for uid in invitee_ids if str(uid) not in prev_invitees]
        if new_ids:
            from backend.app.services import notification_service
            when = row.starts_at.strftime("%d %b %Y %H:%M") if row.starts_at else ""
            for uid in new_ids[:100]:
                notification_service.notify_event(
                    db, uid, "live_class",
                    link="/app/campus-live",
                    variables={
                        "title": row.title,
                        "message": f"Live class updated: {row.title}" + (f" · {when}" if when else ""),
                    },
                )

    db.flush()
    return live_out(row)


def save_zoom_settings(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_LIVE_CLASSES)
    settings = dict(institute.settings or {})
    zoom = dict(settings.get("zoom") or {})
    if body.get("account_id") is not None:
        zoom["account_id"] = str(body.get("account_id") or "")[:120]
    if body.get("client_id") is not None:
        zoom["client_id"] = str(body.get("client_id") or "")[:120]
    if body.get("client_secret"):
        zoom["client_secret_encrypted"] = encrypt_secret(str(body["client_secret"]))
    zoom["enabled"] = bool(body.get("enabled", zoom.get("enabled", False)))
    settings["zoom"] = zoom
    institute.settings = settings
    db.flush()
    return zoom_settings_out(institute)


def zoom_settings_out(institute: Institute) -> dict:
    zoom = dict((institute.settings or {}).get("zoom") or {})
    return {
        "enabled": bool(zoom.get("enabled")),
        "account_id": zoom.get("account_id") or "",
        "client_id": zoom.get("client_id") or "",
        "client_secret_configured": bool(zoom.get("client_secret_encrypted")),
    }


# ---- assessments ----
def list_assessments(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteAssessment).where(InstituteAssessment.institute_id == institute.id)
                      .order_by(InstituteAssessment.created_at.desc())).all()
    return [assessment_out(r) for r in rows]


def get_assessment(db: Session, institute: Institute, assessment_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    row = db.scalar(select(InstituteAssessment).where(
        InstituteAssessment.id == assessment_id, InstituteAssessment.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Assessment not found.", 404)
    return assessment_out(row)


def upsert_assessment(db: Session, institute: Institute, body: dict, assessment_id: uuid.UUID | None = None) -> dict:
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    creating = assessment_id is None
    if assessment_id:
        row = db.scalar(select(InstituteAssessment).where(
            InstituteAssessment.id == assessment_id, InstituteAssessment.institute_id == institute.id))
        if row is None:
            raise AppError("NOT_FOUND", "Assessment not found.", 404)
    else:
        count = db.scalar(select(func.count()).select_from(InstituteAssessment)
                          .where(InstituteAssessment.institute_id == institute.id)) or 0
        entitlements.assert_cap(db, institute, "tests_max", int(count))
        row = InstituteAssessment(institute_id=institute.id)
        db.add(row)

    title = str(body.get("title") or row.title or "Assessment").strip()[:200] or "Assessment"
    if not title and creating:
        raise AppError("VALIDATION", "Assessment name is required.", 422)
    row.title = title
    if "instructions" in body or creating:
        row.instructions = str(body.get("instructions") or "")[:20000]

    code = str(body.get("assessment_code") or getattr(row, "assessment_code", "") or "").strip()[:64]
    row.assessment_code = code or _gen_assessment_code(title)
    if "assessment_type" in body or creating:
        row.assessment_type = str(body.get("assessment_type") or "")[:64]
    if "category" in body or creating:
        row.category = str(body.get("category") or "")[:120]
    if "difficulty" in body or creating:
        row.difficulty = str(body.get("difficulty") or "")[:32]
    if "language" in body or creating:
        row.language = str(body.get("language") or "English")[:40]

    if "pass_percent" in body:
        row.pass_percent = max(0, min(100, int(body["pass_percent"])))
    if "time_limit_minutes" in body:
        row.time_limit_minutes = max(0, int(body["time_limit_minutes"]))
    if "max_attempts" in body:
        row.max_attempts = max(1, int(body["max_attempts"]))
    if "total_marks" in body:
        row.total_marks = max(0, int(body["total_marks"]))
    if "shuffle_questions" in body:
        row.shuffle_questions = bool(body["shuffle_questions"])

    status = str(body.get("status") or row.status or "draft").strip().lower()[:16]
    if status not in ("draft", "published", "archived", "scheduled"):
        status = "draft"
    if "is_published" in body:
        row.is_published = bool(body["is_published"])
        if row.is_published and status == "draft":
            status = "published"
        if not row.is_published and status == "published":
            status = "draft"
    elif status == "published":
        row.is_published = True
    row.status = status

    if body.get("course_id"):
        course_id = uuid.UUID(str(body["course_id"]))
        course = db.scalar(select(InstituteCourse).where(
            InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
        if course is None:
            raise AppError("NOT_FOUND", "Course not found.", 404)
        row.course_id = course_id
    elif "course_id" in body and not body.get("course_id"):
        row.course_id = None

    if body.get("batch_id"):
        batch_id = uuid.UUID(str(body["batch_id"]))
        batch = db.scalar(select(InstituteBatch).where(
            InstituteBatch.id == batch_id, InstituteBatch.institute_id == institute.id))
        if batch is None:
            raise AppError("NOT_FOUND", "Batch not found.", 404)
        if row.course_id and batch.course_id != row.course_id:
            raise AppError("VALIDATION", "Batch does not belong to the selected course.", 422)
        row.batch_id = batch_id
    elif "batch_id" in body and not body.get("batch_id"):
        row.batch_id = None

    if body.get("trainer_id"):
        trainer_id = uuid.UUID(str(body["trainer_id"]))
        trainer = db.scalar(select(InstituteTrainer).where(
            InstituteTrainer.id == trainer_id, InstituteTrainer.institute_id == institute.id))
        if trainer is None:
            raise AppError("NOT_FOUND", "Trainer not found.", 404)
        row.trainer_id = trainer_id
    elif "trainer_id" in body and not body.get("trainer_id"):
        row.trainer_id = None

    if body.get("location_id"):
        location_id = uuid.UUID(str(body["location_id"]))
        loc = db.scalar(select(InstituteLocation).where(
            InstituteLocation.id == location_id, InstituteLocation.institute_id == institute.id))
        if loc is None:
            raise AppError("NOT_FOUND", "Branch not found.", 404)
        row.location_id = location_id
    elif "location_id" in body and not body.get("location_id"):
        row.location_id = None

    if "starts_at" in body:
        row.starts_at = _parse_iso_dt(body.get("starts_at"))
    if "ends_at" in body:
        row.ends_at = _parse_iso_dt(body.get("ends_at"))
    if row.starts_at and row.ends_at and row.ends_at <= row.starts_at:
        raise AppError("VALIDATION", "End date/time must be after start.", 422)

    if "details" in body and isinstance(body.get("details"), dict):
        row.details = body["details"]

    # Sync common schedule/config flags from details when columns empty
    details = _assessment_details(row)
    grading = details.get("grading") if isinstance(details.get("grading"), dict) else {}
    if grading.get("total_marks") is not None and "total_marks" not in body:
        try:
            row.total_marks = max(0, int(grading.get("total_marks") or 0))
        except (TypeError, ValueError):
            pass
    if grading.get("passing_percent") is not None and "pass_percent" not in body:
        try:
            row.pass_percent = max(0, min(100, int(grading.get("passing_percent") or 50)))
        except (TypeError, ValueError):
            pass
    schedule = details.get("schedule") if isinstance(details.get("schedule"), dict) else {}
    if schedule.get("duration_minutes") is not None and "time_limit_minutes" not in body:
        try:
            row.time_limit_minutes = max(0, int(schedule.get("duration_minutes") or 0))
        except (TypeError, ValueError):
            pass
    if schedule.get("max_attempts") is not None and "max_attempts" not in body:
        try:
            row.max_attempts = max(1, int(schedule.get("max_attempts") or 1))
        except (TypeError, ValueError):
            pass
    config = details.get("configuration") if isinstance(details.get("configuration"), dict) else {}
    if "randomize_questions" in config and "shuffle_questions" not in body:
        row.shuffle_questions = bool(config.get("randomize_questions"))

    db.flush()

    questions = body.get("questions")
    created_questions: list[dict] = []
    if isinstance(questions, list):
        if not creating:
            # Replace questions when provided on update
            existing = db.scalars(select(InstituteAssessmentQuestion).where(
                InstituteAssessmentQuestion.assessment_id == row.id)).all()
            for q in existing:
                db.delete(q)
            db.flush()
        for idx, raw in enumerate(questions):
            if not isinstance(raw, dict):
                continue
            created_questions.append(add_question(db, institute, row.id, {**raw, "sort_order": raw.get("sort_order", idx)}))

    # Auto total marks from questions if still zero
    if created_questions and not row.total_marks:
        row.total_marks = sum(int(q.get("points") or 0) for q in created_questions)
        db.flush()

    out = assessment_out(row)
    if created_questions:
        out["questions"] = created_questions
    return out


def add_question(db: Session, institute: Institute, assessment_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    assessment = db.scalar(select(InstituteAssessment).where(
        InstituteAssessment.id == assessment_id, InstituteAssessment.institute_id == institute.id))
    if assessment is None:
        raise AppError("NOT_FOUND", "Assessment not found.", 404)
    choices = body.get("choices") if isinstance(body.get("choices"), list) else []
    # Normalize choices to {id, text}
    norm_choices = []
    for i, c in enumerate(choices):
        if isinstance(c, dict):
            cid = str(c.get("id") or f"opt-{i + 1}")
            norm_choices.append({"id": cid, "text": str(c.get("text") or "")[:1000]})
        else:
            norm_choices.append({"id": f"opt-{i + 1}", "text": str(c)[:1000]})
    details = body.get("details") if isinstance(body.get("details"), dict) else {}
    qtype = str(body.get("question_type") or details.get("question_type") or "mcq")[:40]
    title = str(body.get("title") or details.get("title") or "")[:200]
    prompt = str(body.get("prompt") or body.get("description") or details.get("description") or "")[:5000]
    row = InstituteAssessmentQuestion(
        institute_id=institute.id,
        assessment_id=assessment_id,
        title=title,
        question_type=qtype,
        prompt=prompt,
        choices=norm_choices,
        correct_choice_ids=body.get("correct_choice_ids") if isinstance(body.get("correct_choice_ids"), list) else [],
        points=max(0, int(body.get("points") or body.get("maximum_marks") or 1)),
        sort_order=int(body.get("sort_order") or body.get("question_order") or 0),
        details=details,
    )
    db.add(row)
    db.flush()
    return question_out(row, with_answers=True)


def submit_attempt(db: Session, institute: Institute, assessment_id: uuid.UUID, user_id: uuid.UUID, answers: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_ASSESSMENTS)
    assessment = db.scalar(select(InstituteAssessment).where(
        InstituteAssessment.id == assessment_id, InstituteAssessment.institute_id == institute.id,
        InstituteAssessment.is_published.is_(True)))
    if assessment is None:
        raise AppError("NOT_FOUND", "Assessment not found.", 404)
    questions = db.scalars(select(InstituteAssessmentQuestion).where(
        InstituteAssessmentQuestion.assessment_id == assessment_id)).all()
    total = sum(max(1, q.points) for q in questions) or 1
    earned = 0
    for q in questions:
        given = answers.get(str(q.id)) or answers.get(q.id)  # type: ignore[arg-type]
        correct = set(str(x) for x in (q.correct_choice_ids or []))
        got = set(str(x) for x in (given if isinstance(given, list) else [given] if given is not None else []))
        if got and got == correct:
            earned += max(1, q.points)
    score = int(round(100 * earned / total))
    passed = score >= int(assessment.pass_percent or 50)
    attempt = InstituteAssessmentAttempt(
        institute_id=institute.id, assessment_id=assessment_id, user_id=user_id,
        answers=answers or {}, score_percent=score, passed=passed,
        started_at=_now(), submitted_at=_now(), status="submitted",
    )
    db.add(attempt)
    db.flush()
    return {
        "id": str(attempt.id), "score_percent": score, "passed": passed,
        "pass_percent": assessment.pass_percent,
    }


# ---- certificates ----
def list_certificate_templates(db: Session, institute: Institute) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    rows = db.scalars(
        select(InstituteCertificateTemplate)
        .where(InstituteCertificateTemplate.institute_id == institute.id)
        .order_by(InstituteCertificateTemplate.is_default.desc(), InstituteCertificateTemplate.created_at.desc())
    ).all()
    return [cert_template_out(r) for r in rows]


def ensure_default_certificate_template(db: Session, institute: Institute) -> InstituteCertificateTemplate:
    existing = db.scalar(
        select(InstituteCertificateTemplate).where(
            InstituteCertificateTemplate.institute_id == institute.id,
            InstituteCertificateTemplate.is_default.is_(True),
        )
    )
    if existing:
        return existing
    any_row = db.scalar(
        select(InstituteCertificateTemplate).where(InstituteCertificateTemplate.institute_id == institute.id)
    )
    if any_row:
        any_row.is_default = True
        db.flush()
        return any_row
    row = InstituteCertificateTemplate(
        institute_id=institute.id,
        name="Default",
        title_line="Certificate of Completion",
        body_html="This certifies that {student_name} has successfully completed {course_title}.",
        signatory_name="",
        signatory_title="Director",
        is_default=True,
        status="active",
    )
    db.add(row)
    db.flush()
    return row


def upsert_certificate_template(
    db: Session, institute: Institute, body: dict, template_id: uuid.UUID | None = None,
) -> dict:
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    if template_id:
        row = db.scalar(select(InstituteCertificateTemplate).where(
            InstituteCertificateTemplate.id == template_id,
            InstituteCertificateTemplate.institute_id == institute.id,
        ))
        if row is None:
            raise AppError("NOT_FOUND", "Certificate template not found.", 404)
    else:
        row = InstituteCertificateTemplate(institute_id=institute.id, is_default=False)
        db.add(row)

    name = str(body.get("name") or row.name or "Template").strip()[:120] or "Template"
    row.name = name
    if "title_line" in body or not getattr(row, "title_line", None):
        row.title_line = str(body.get("title_line") or row.title_line or "Certificate of Completion")[:200]
    if "subtitle" in body:
        row.subtitle = str(body.get("subtitle") or "")[:255]
    if "signatory_name" in body:
        row.signatory_name = str(body.get("signatory_name") or "")[:120]
    if "signatory_title" in body:
        row.signatory_title = str(body.get("signatory_title") or "")[:120]
    if "secondary_signatory_name" in body:
        row.secondary_signatory_name = str(body.get("secondary_signatory_name") or "")[:120]
    if "secondary_signatory_title" in body:
        row.secondary_signatory_title = str(body.get("secondary_signatory_title") or "")[:120]
    if "body_html" in body:
        row.body_html = str(body.get("body_html") or "")
    if "logo_url" in body:
        row.logo_url = str(body.get("logo_url") or "")[:500]
    if "seal_url" in body:
        row.seal_url = str(body.get("seal_url") or "")[:500]
    if "accent_color" in body:
        row.accent_color = str(body.get("accent_color") or "#284878")[:16]
    if "footer_text" in body:
        row.footer_text = str(body.get("footer_text") or "")[:255]
    if "show_qr" in body:
        row.show_qr = bool(body.get("show_qr"))
    if "show_verify_url" in body:
        row.show_verify_url = bool(body.get("show_verify_url"))
    if "status" in body:
        status = str(body.get("status") or "active").strip().lower()[:16]
        row.status = status if status in ("active", "archived") else "active"
    if "details" in body and isinstance(body.get("details"), dict):
        row.details = body["details"]

    db.flush()
    siblings = db.scalars(
        select(InstituteCertificateTemplate).where(InstituteCertificateTemplate.institute_id == institute.id)
    ).all()
    make_default = bool(body.get("is_default")) or len(siblings) <= 1
    if make_default:
        for other in siblings:
            other.is_default = other.id == row.id
        row.is_default = True
    elif "is_default" in body:
        row.is_default = False

    db.flush()
    return cert_template_out(row)


def issue_certificate(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    year_start = _now().replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    issued = db.scalar(select(func.count()).select_from(InstituteCertificate).where(
        InstituteCertificate.institute_id == institute.id,
        InstituteCertificate.issued_at >= year_start,
        InstituteCertificate.status == "issued",
    )) or 0
    entitlements.assert_cap(db, institute, "certs_per_year_max", int(issued))
    if not body.get("user_id"):
        raise AppError("VALIDATION", "Select a student.", 422)
    user_id = uuid.UUID(str(body["user_id"]))
    if not institute_service.student_on_institute_roster(db, institute.id, user_id):
        raise AppError("FORBIDDEN", "That student is not on your campus roster.", 403)

    student_name = str(body.get("student_name") or "").strip()[:120]
    if not student_name:
        from backend.app.models import User
        user = db.get(User, user_id)
        if user is not None:
            student_name = f"{user.first_name} {user.last_name}".strip() or user.email
        student_name = student_name or "Student"

    course_title = str(body.get("course_title") or "").strip()[:200]
    course_id = None
    if body.get("course_id"):
        course_id = uuid.UUID(str(body["course_id"]))
        course = db.scalar(select(InstituteCourse).where(
            InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id))
        if course is None:
            raise AppError("NOT_FOUND", "Course not found.", 404)
        if not course_title:
            course_title = course.title or "Course"
    course_title = course_title or "Course"

    template = None
    if body.get("template_id"):
        template = db.scalar(select(InstituteCertificateTemplate).where(
            InstituteCertificateTemplate.id == uuid.UUID(str(body["template_id"])),
            InstituteCertificateTemplate.institute_id == institute.id,
        ))
        if template is None:
            raise AppError("NOT_FOUND", "Certificate template not found.", 404)
    else:
        template = ensure_default_certificate_template(db, institute)

    public_code = f"AX-{(secrets.token_hex(4) + secrets.token_hex(2)).upper()}"
    cert_number = str(body.get("certificate_number") or "").strip()[:64] or public_code[:32]
    issued_at = _parse_iso_dt(body.get("issued_at")) or _now()
    payload = f"{institute.id}|{user_id}|{course_title}|{public_code}|{cert_number}"
    details = body.get("details") if isinstance(body.get("details"), dict) else {}
    row = InstituteCertificate(
        institute_id=institute.id,
        template_id=template.id if template else None,
        user_id=user_id,
        public_code=public_code[:32],
        certificate_number=cert_number,
        student_name=student_name,
        course_title=course_title,
        grade=str(body.get("grade") or "")[:40],
        score_percent=max(0, min(100, int(body.get("score_percent") or 0))),
        completion_date=str(body.get("completion_date") or "")[:20],
        validity=str(body.get("validity") or "")[:80],
        batch_name=str(body.get("batch_name") or "")[:120],
        trainer_name=str(body.get("trainer_name") or "")[:120],
        duration_text=str(body.get("duration_text") or "")[:80],
        skills_text=str(body.get("skills_text") or "")[:500],
        remarks=str(body.get("remarks") or "")[:5000],
        issued_at=issued_at,
        content_hash=hashlib.sha256(payload.encode()).hexdigest(),
        status="issued",
        details=details,
    )
    if course_id:
        row.course_id = course_id
    db.add(row)
    db.flush()
    try:
        from backend.app.services import campus_complete_service
        campus_complete_service.store_certificate_pdf(db, row)
    except Exception:
        pass

    if body.get("notify_student", True):
        from backend.app.services.notification_service import notify
        notify(
            db, user_id, "support_message",
            f"Certificate issued: {course_title}",
            f"Your certificate {cert_number} is ready.",
            "/app/campus-certificates",
        )
    return cert_out(row)


def revoke_certificate(db: Session, institute: Institute, cert_id: uuid.UUID, reason: str = "") -> dict:
    entitlements.assert_module(db, institute, MODULE_CERTIFICATES)
    row = db.scalar(select(InstituteCertificate).where(
        InstituteCertificate.id == cert_id, InstituteCertificate.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Certificate not found.", 404)
    row.status = "revoked"
    row.revoked_at = _now()
    row.revoke_reason = (reason or "")[:255]
    db.flush()
    return cert_out(row)


def verify_certificate(db: Session, public_code: str) -> dict:
    code = (public_code or "").strip().upper()
    row = db.scalar(select(InstituteCertificate).where(InstituteCertificate.public_code == code))
    if row is None:
        return {"valid": False, "status": "not_found"}
    institute = db.get(Institute, row.institute_id)
    return {
        "valid": row.status == "issued",
        "status": row.status,
        "student_name": row.student_name,
        "course_title": row.course_title,
        "issued_at": _iso(row.issued_at),
        "institute_name": institute.name if institute else "",
        "public_code": row.public_code,
        "revoke_reason": row.revoke_reason if row.status == "revoked" else "",
    }


def list_certificates(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteCertificate).where(InstituteCertificate.institute_id == institute.id)
                      .order_by(InstituteCertificate.issued_at.desc().nullslast())).all()
    return [cert_out(r) for r in rows]


# ---- blog / legal ----
def list_blog(db: Session, institute: Institute, *, published_only: bool = False) -> list[dict]:
    stmt = select(InstituteBlogPost).where(InstituteBlogPost.institute_id == institute.id)
    if published_only:
        stmt = stmt.where(InstituteBlogPost.is_published.is_(True))
    rows = db.scalars(
        stmt.order_by(
            InstituteBlogPost.published_at.desc().nullslast(),
            InstituteBlogPost.created_at.desc(),
        )
    ).all()
    return [blog_out(r) for r in rows]


def get_blog_post(db: Session, institute: Institute, post_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_BLOG)
    row = db.scalar(select(InstituteBlogPost).where(
        InstituteBlogPost.id == post_id, InstituteBlogPost.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Blog post not found.", 404)
    return blog_out(row)


def get_public_blog_post(db: Session, institute: Institute, slug_or_id: str) -> dict:
    """Published blog post by slug or UUID for the public campus site."""
    key = str(slug_or_id or "").strip()
    if not key:
        raise AppError("NOT_FOUND", "Post not found.", 404)
    stmt = select(InstituteBlogPost).where(
        InstituteBlogPost.institute_id == institute.id,
        InstituteBlogPost.is_published.is_(True),
    )
    row = None
    try:
        post_id = uuid.UUID(key)
        row = db.scalar(stmt.where(InstituteBlogPost.id == post_id))
    except (TypeError, ValueError):
        row = None
    if row is None:
        row = db.scalar(stmt.where(InstituteBlogPost.slug == key))
    if row is None:
        raise AppError("NOT_FOUND", "Post not found.", 404)
    return blog_out(row)


def upsert_blog(db: Session, institute: Institute, body: dict, post_id: uuid.UUID | None = None) -> dict:
    entitlements.assert_module(db, institute, MODULE_BLOG)
    if post_id:
        row = db.scalar(select(InstituteBlogPost).where(
            InstituteBlogPost.id == post_id, InstituteBlogPost.institute_id == institute.id))
        if row is None:
            raise AppError("NOT_FOUND", "Post not found.", 404)
    else:
        count = db.scalar(select(func.count()).select_from(InstituteBlogPost)
                          .where(InstituteBlogPost.institute_id == institute.id)) or 0
        entitlements.assert_cap(db, institute, "blog_posts_max", int(count))
        row = InstituteBlogPost(institute_id=institute.id)
        db.add(row)
    title = str(body.get("title") or row.title or "Post")[:200]
    row.title = title
    if "slug" in body or not row.slug:
        row.slug = _slugify(str(body.get("slug") or row.slug or title))
    if "excerpt" in body or not row.excerpt:
        row.excerpt = str(body.get("excerpt") or row.excerpt or "")
    if "body_html" in body or not row.body_html:
        row.body_html = str(body.get("body_html") or row.body_html or "")
    if "cover_url" in body:
        row.cover_url = str(body.get("cover_url") or "")[:500]
    if "author_name" in body or not getattr(row, "author_name", ""):
        row.author_name = str(body.get("author_name") or getattr(row, "author_name", "") or "")[:120]
    if "category" in body or not getattr(row, "category", ""):
        row.category = str(body.get("category") or getattr(row, "category", "") or "")[:80]
    if "seo_title" in body:
        row.seo_title = str(body.get("seo_title") or "")[:200]
    if "seo_description" in body:
        row.seo_description = str(body.get("seo_description") or "")[:320]

    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    details_in = body.get("details") if isinstance(body.get("details"), dict) else {}
    details.update(details_in)
    if "featured" in body:
        details["featured"] = bool(body.get("featured"))
    if "allow_comments" in body:
        details["allow_comments"] = bool(body.get("allow_comments"))
    tags = body.get("tags")
    if isinstance(tags, list):
        details["tags"] = [str(t).strip()[:40] for t in tags if str(t).strip()][:20]
    elif isinstance(tags, str) and tags.strip():
        details["tags"] = [t.strip()[:40] for t in tags.split(",") if t.strip()][:20]
    gallery = body.get("gallery")
    if isinstance(gallery, list):
        clean = []
        for item in gallery[:12]:
            if isinstance(item, str) and item.strip():
                clean.append({"url": item.strip()[:500], "alt": ""})
            elif isinstance(item, dict) and item.get("url"):
                clean.append({"url": str(item["url"])[:500], "alt": str(item.get("alt") or "")[:120]})
        details["gallery"] = clean
    row.details = details

    status = str(body.get("status") or getattr(row, "status", "") or "").strip().lower()[:16]
    if "is_published" in body:
        row.is_published = bool(body["is_published"])
        status = "published" if row.is_published else (status if status and status != "published" else "draft")
    if status in ("draft", "scheduled", "published", "archived"):
        row.status = status
        row.is_published = status == "published"
    if row.is_published and not row.published_at:
        row.published_at = _now()
    if body.get("published_at"):
        try:
            row.published_at = datetime.fromisoformat(str(body["published_at"]).replace("Z", "+00:00"))
        except ValueError:
            pass
    db.flush()
    return blog_out(row)


def _seed_legal_page(db: Session, institute: Institute, page_key: str) -> InstituteLegalPage:
    key = str(page_key or "").strip().lower()
    title, body = LEGAL_TEMPLATES[key]
    support = str((institute.settings or {}).get("support_email") or institute.email or "")
    today = _now().date().isoformat()
    row = InstituteLegalPage(
        institute_id=institute.id,
        page_key=key,
        title=title,
        summary=f"Official {title.lower()} for {institute.name}.",
        body_html=body.format(institute_name=institute.name, support_email=support),
        version="1.0",
        effective_on=today,
        last_reviewed_on=today,
        legal_entity_name=str(institute.name or "")[:200],
        jurisdiction="",
        contact_email=support[:200],
        contact_phone=str(getattr(institute, "phone", "") or "")[:40],
        seo_title=title[:200],
        seo_description=f"{title} for {institute.name}"[:320],
        details={
            "governing_law": "",
            "data_controller": institute.name or "",
            "retention_note": "",
            "complaint_process": "",
        },
        is_published=False,
    )
    db.add(row)
    db.flush()
    return row


def ensure_legal_templates(db: Session, institute: Institute, *, fill_missing: bool = True) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    existing = {
        r.page_key: r
        for r in db.scalars(
            select(InstituteLegalPage).where(InstituteLegalPage.institute_id == institute.id)
        ).all()
    }
    if fill_missing:
        # First visit: seed all. After a delete, missing keys stay gone until re-added.
        if not existing:
            for key in LEGAL_TEMPLATES:
                existing[key] = _seed_legal_page(db, institute, key)
    order = list(LEGAL_TEMPLATES.keys())
    rows = sorted(existing.values(), key=lambda r: order.index(r.page_key) if r.page_key in order else 99)
    return [legal_out(r) for r in rows]


def get_legal_page(db: Session, institute: Institute, page_key: str) -> dict:
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    key = str(page_key or "").strip().lower()
    row = db.scalar(select(InstituteLegalPage).where(
        InstituteLegalPage.institute_id == institute.id, InstituteLegalPage.page_key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Legal page not found.", 404)
    return legal_out(row)


def delete_legal_page(db: Session, institute: Institute, page_key: str) -> dict:
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    key = str(page_key or "").strip().lower()
    row = db.scalar(select(InstituteLegalPage).where(
        InstituteLegalPage.institute_id == institute.id, InstituteLegalPage.page_key == key))
    if row is None:
        raise AppError("NOT_FOUND", "Legal page not found.", 404)
    db.delete(row)
    db.flush()
    return {"deleted": key}


def save_legal_page(db: Session, institute: Institute, page_key: str, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    key = str(page_key or "").strip().lower()
    if key not in LEGAL_TEMPLATES:
        raise AppError("INVALID_PAGE", "Use privacy, terms, or refund.", 422)
    row = db.scalar(select(InstituteLegalPage).where(
        InstituteLegalPage.institute_id == institute.id, InstituteLegalPage.page_key == key))
    if row is None:
        row = _seed_legal_page(db, institute, key)
    if "title" in body:
        row.title = str(body["title"] or row.title)[:200]
    if "summary" in body:
        row.summary = str(body.get("summary") or "")
    if "body_html" in body:
        row.body_html = str(body["body_html"] or "")
    if "version" in body:
        row.version = str(body.get("version") or "1.0")[:32]
    if "effective_on" in body:
        row.effective_on = str(body.get("effective_on") or "")[:32]
    if "last_reviewed_on" in body:
        row.last_reviewed_on = str(body.get("last_reviewed_on") or "")[:32]
    if "legal_entity_name" in body:
        row.legal_entity_name = str(body.get("legal_entity_name") or "")[:200]
    if "jurisdiction" in body:
        row.jurisdiction = str(body.get("jurisdiction") or "")[:120]
    if "contact_email" in body:
        row.contact_email = str(body.get("contact_email") or "")[:200]
    if "contact_phone" in body:
        row.contact_phone = str(body.get("contact_phone") or "")[:40]
    if "seo_title" in body:
        row.seo_title = str(body.get("seo_title") or "")[:200]
    if "seo_description" in body:
        row.seo_description = str(body.get("seo_description") or "")[:320]
    if "is_published" in body:
        row.is_published = bool(body["is_published"])
    details = _legal_details(row)
    for field in ("governing_law", "data_controller", "retention_note", "complaint_process"):
        if field in body:
            details[field] = str(body.get(field) or "")
    if isinstance(body.get("details"), dict):
        details.update({str(k): v for k, v in body["details"].items()})
    row.details = details
    db.flush()
    return legal_out(row)


def consume_ai_generation(db: Session, institute: Institute) -> None:
    """Enforce and increment monthly AI generation cap on the institute settings blob."""
    settings_dict = dict(institute.settings or {})
    bucket = dict(settings_dict.get("ai_gens_month") or {})
    month = _now().strftime("%Y-%m")
    if bucket.get("month") != month:
        bucket = {"month": month, "count": 0}
    used = int(bucket.get("count") or 0)
    entitlements.assert_cap(db, institute, "ai_gens_per_month_max", used)
    bucket["count"] = used + 1
    settings_dict["ai_gens_month"] = bucket
    institute.settings = settings_dict
    db.flush()


_HOME_SECTION_AI_FIELDS: dict[str, list[str]] = {
    "hero": ["site_headline", "site_tagline", "site_cta_label", "site_seo_title"],
    "courses": ["site_courses_title", "site_courses_intro"],
    "advantage": [
        "site_advantages_title",
        "site_advantage_1_title", "site_advantage_1_body",
        "site_advantage_2_title", "site_advantage_2_body",
        "site_advantage_3_title", "site_advantage_3_body",
    ],
    "placements": [
        "site_placements_title",
        "site_placement_1_role", "site_placement_1_company", "site_placement_1_student", "site_placement_1_year",
        "site_placement_2_role", "site_placement_2_company", "site_placement_2_student", "site_placement_2_year",
        "site_placement_3_role", "site_placement_3_company", "site_placement_3_student", "site_placement_3_year",
    ],
    "reviews": [
        "site_reviews_title",
        "site_review_1_quote", "site_review_1_name", "site_review_1_detail",
        "site_review_2_quote", "site_review_2_name", "site_review_2_detail",
        "site_review_3_quote", "site_review_3_name", "site_review_3_detail",
    ],
    "join": ["site_steps_title", "site_step_1", "site_step_2", "site_step_3"],
    "contact": [
        "site_contact_title",
        "site_contact_note",
        "site_contact_email",
        "site_contact_phone",
        "site_contact_address",
        "site_contact_hours",
        "site_contact_cta_label",
    ],
    "footer": ["site_copyright"],
    "gallery": ["site_gallery_title", "site_gallery_intro"],
    "features": [
        "site_features_title",
        "site_features_eyebrow",
        "site_features_body",
        "site_feature_1_title", "site_feature_1_body",
        "site_feature_2_title", "site_feature_2_body",
        "site_feature_3_title", "site_feature_3_body",
        "site_feature_4_title", "site_feature_4_body",
        "site_feature_5_title", "site_feature_5_body",
        "site_feature_6_title", "site_feature_6_body",
    ],
    "how": [
        "site_how_title",
        "site_how_eyebrow",
        "site_how_body",
        "site_how_step_1_title", "site_how_step_1_body",
        "site_how_step_2_title", "site_how_step_2_body",
        "site_how_step_3_title", "site_how_step_3_body",
        "site_how_step_4_title", "site_how_step_4_body",
    ],
    "interview": [
        "site_interview_title",
        "site_interview_eyebrow",
        "site_interview_body",
        "site_interview_visual_label",
        "site_interview_mock_title",
        "site_interview_mock_body",
        "site_interview_live_title",
        "site_interview_live_body",
        "site_interview_highlight_1_label",
        "site_interview_highlight_1_text",
        "site_interview_highlight_2_label",
        "site_interview_highlight_2_text",
        "site_interview_highlight_3_label",
        "site_interview_highlight_3_text",
    ],
    "look": ["site_seo_title"],
}


def ai_home_section_draft(db: Session, institute: Institute, section: str, body: dict | None = None) -> dict:
    """Draft CMS home-section fields with institute OpenAI (BYOK)."""
    from backend.app.core.campus_modules import MODULE_WHITE_LABEL_SITE
    from backend.app.core.campus_site_sections import SITE_SECTION_KEYS

    entitlements.assert_module(db, institute, MODULE_WHITE_LABEL_SITE)
    key = str(section or "").strip().lower()
    if key not in _HOME_SECTION_AI_FIELDS and key not in SITE_SECTION_KEYS and key != "look":
        raise AppError("INVALID_SECTION", "Unknown home page section.", 422)
    fields = _HOME_SECTION_AI_FIELDS.get(key) or ["site_seo_title"]
    consume_ai_generation(db, institute)
    body = body or {}
    brief = str(body.get("brief") or "").strip()
    tone = str(body.get("tone") or "").strip()[:80]
    from backend.app.services import ai_service

    cfg = require_institute_ai_cfg(institute)
    system = (
        "You write concise campus website copy for an Indian training institute. "
        f"Return JSON with exactly these keys: {', '.join(fields)}. "
        "Keep strings short and practical. Do not invent fake student names unless the brief asks for sample reviews."
    )
    user = (
        f"Institute: {institute.name}\nSection: {key}\n"
        f"{'Tone: ' + tone if tone else ''}\nBrief:\n{brief or 'Write clear default copy for this section.'}"
    )
    model = (cfg.models or {}).get("fast") or "gpt-4o-mini"
    raw = ai_service.complete_json_messages(
        cfg,
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    ) or {}
    out = {field: str(raw.get(field) or "").strip()[:400] for field in fields}
    return {"section": key, "fields": out, "ai": True}


def ai_legal_draft(db: Session, institute: Institute, page_key: str, body: dict | None = None) -> dict:
    """Draft a legal page with institute OpenAI (BYOK). Falls back to expanded template text."""
    entitlements.assert_module(db, institute, MODULE_LEGAL_PAGES)
    consume_ai_generation(db, institute)
    key = str(page_key or "").strip().lower()
    if key not in LEGAL_TEMPLATES:
        raise AppError("INVALID_PAGE", "Use privacy, terms, or refund.", 422)
    body = body or {}
    support = str(
        body.get("contact_email")
        or (institute.settings or {}).get("support_email")
        or institute.email
        or ""
    )
    entity = str(body.get("legal_entity_name") or institute.name or "")[:200]
    jurisdiction = str(body.get("jurisdiction") or "")[:120]
    brief = str(body.get("brief") or "").strip()
    page_label = LEGAL_TEMPLATES[key][0]

    from backend.app.services import ai_service

    try:
        cfg = require_institute_ai_cfg(institute)
        system = (
            "You write clear, professional legal pages for training institutes in India and similar markets. "
            "Return JSON with keys: title, summary, body_html, seo_title, seo_description, "
            "governing_law, retention_note, complaint_process. "
            "body_html must be semantic HTML using <h2>, <p>, <ul>, <li> only — no scripts or styles. "
            "Do not invent licenses or claim attorney-client advice; keep language practical and readable."
        )
        user = (
            f"Page type: {key} ({page_label})\n"
            f"Institute / legal entity: {entity}\n"
            f"Support email: {support}\n"
            f"Jurisdiction: {jurisdiction or 'not specified'}\n"
            f"Extra brief from institute:\n{brief or '(none)'}"
        )
        model = (cfg.models or {}).get("fast") or "gpt-4o-mini"
        raw = ai_service.complete_json_messages(
            cfg,
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        ) or {}
        return {
            "ai": True,
            "title": str(raw.get("title") or page_label)[:200],
            "summary": str(raw.get("summary") or "")[:1000],
            "body_html": str(raw.get("body_html") or ""),
            "seo_title": str(raw.get("seo_title") or page_label)[:200],
            "seo_description": str(raw.get("seo_description") or "")[:320],
            "governing_law": str(raw.get("governing_law") or jurisdiction)[:200],
            "retention_note": str(raw.get("retention_note") or "")[:1000],
            "complaint_process": str(raw.get("complaint_process") or "")[:1000],
        }
    except AppError:
        # Expanded local fallback when AI key missing / disabled
        tmpl_title, tmpl_body = LEGAL_TEMPLATES[key]
        sections = {
            "privacy": (
                "<h2>Information we collect</h2>"
                f"<p>{entity} may collect contact details, application data, and usage information when you use our campus site.</p>"
                "<h2>How we use information</h2>"
                "<p>We use personal data to deliver training services, communicate with candidates, and improve our programmes.</p>"
                "<h2>Sharing</h2>"
                "<p>We do not sell personal data. We may share information with service providers who help operate the platform, under appropriate controls.</p>"
                "<h2>Your choices</h2>"
                f"<p>Contact us at {support or 'our support desk'} to request access, correction, or deletion where applicable.</p>"
            ),
            "terms": (
                "<h2>Acceptance</h2>"
                f"<p>By accessing {entity}'s website and services, you agree to these Terms of Use.</p>"
                "<h2>Services</h2>"
                "<p>Course content, schedules, and fees may change. Enrolment is subject to institute policies and applicable law.</p>"
                "<h2>Acceptable use</h2>"
                "<p>You agree not to misuse the site, attempt unauthorised access, or upload harmful content.</p>"
                "<h2>Limitation</h2>"
                "<p>To the extent permitted by law, liability for indirect or consequential losses is excluded.</p>"
            ),
            "refund": (
                "<h2>Eligibility</h2>"
                f"<p>Refund requests for {entity} course fees are reviewed under this policy and the specific course terms at enrolment.</p>"
                "<h2>Timeline</h2>"
                "<p>Approved refunds are typically processed to the original payment method within a reasonable business period.</p>"
                "<h2>Non-refundable items</h2>"
                "<p>Registration fees, completed modules, or third-party exam fees may be non-refundable when disclosed at purchase.</p>"
                "<h2>How to request</h2>"
                f"<p>Email {support or 'our support desk'} with your enrolment details and reason for the request.</p>"
            ),
        }
        body_html = sections.get(key, tmpl_body.format(institute_name=entity, support_email=support))
        return {
            "ai": False,
            "title": tmpl_title,
            "summary": f"Official {tmpl_title.lower()} for {entity}.",
            "body_html": body_html,
            "seo_title": tmpl_title,
            "seo_description": f"{tmpl_title} for {entity}"[:320],
            "governing_law": jurisdiction,
            "retention_note": "",
            "complaint_process": f"Contact {support or 'support'} to raise a concern.",
        }


def _rendered_legal_template(institute: Institute, page_key: str) -> dict | None:
    key = str(page_key or "").strip().lower()
    if key not in LEGAL_TEMPLATES:
        return None
    title, body = LEGAL_TEMPLATES[key]
    support = str((institute.settings or {}).get("support_email") or institute.email or "").strip()
    if not support:
        support = "admissions@" + (institute.name or "campus").lower().replace(" ", "") + ".test"
    today = _now().date().isoformat()
    html = body.format(institute_name=institute.name or "Campus", support_email=support)
    return {
        "id": None,
        "page_key": key,
        "title": title,
        "summary": f"Official {title.lower()} for {institute.name}.",
        "body_html": html,
        "version": "1.0",
        "effective_on": today,
        "last_reviewed_on": today,
        "legal_entity_name": str(institute.name or "")[:200],
        "jurisdiction": "",
        "contact_email": support[:200],
        "contact_phone": str(getattr(institute, "phone", "") or "")[:40],
        "seo_title": title[:200],
        "seo_description": f"{title} for {institute.name}"[:320],
        "details": {},
        "is_published": True,
    }


def public_legal(db: Session, institute: Institute, page_key: str) -> dict | None:
    key = str(page_key or "").strip().lower()
    if key in ("refunds", "refund-policy"):
        key = "refund"
    row = db.scalar(select(InstituteLegalPage).where(
        InstituteLegalPage.institute_id == institute.id,
        InstituteLegalPage.page_key == key,
        InstituteLegalPage.is_published.is_(True),
    ))
    if row is not None:
        return legal_out(row)
    # Unpublished / missing CMS page: still show the detailed campus template publicly.
    return _rendered_legal_template(institute, key)


# ---- social ----
def list_social_accounts(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteSocialAccount).where(
        InstituteSocialAccount.institute_id == institute.id)).all()
    dirty = False
    for row in rows:
        # Repair rows that were marked connected without a real token
        if row.status == "connected" and not row.token_ciphertext:
            row.status = "local"
            dirty = True
        elif row.token_ciphertext and row.status not in ("connected", "revoked", "error"):
            row.status = "connected"
            dirty = True
    if dirty:
        db.flush()
    return [social_account_out(r) for r in rows]


# Networks commonly used by Indian institutes for campus marketing / Social Studio
SOCIAL_NETWORKS = (
    "linkedin",
    "facebook",
    "instagram",
    "youtube",
    "whatsapp",
    "telegram",
    "x",
    "threads",
    "snapchat",
    "pinterest",
    "sharechat",
    "google_business",
)

SOCIAL_NETWORK_LABELS = {
    "linkedin": "LinkedIn",
    "facebook": "Facebook",
    "instagram": "Instagram",
    "youtube": "YouTube",
    "whatsapp": "WhatsApp Business",
    "telegram": "Telegram",
    "x": "X (Twitter)",
    "threads": "Threads",
    "snapchat": "Snapchat",
    "pinterest": "Pinterest",
    "sharechat": "ShareChat",
    "google_business": "Google Business",
}


def _social_account_count(db: Session, institute: Institute) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(InstituteSocialAccount).where(
                InstituteSocialAccount.institute_id == institute.id,
                InstituteSocialAccount.status.in_(("connected", "local")),
            )
        )
        or 0
    )


def connect_social_account(db: Session, institute: Institute, user_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    entitlements.assert_cap(db, institute, "social_accounts_max", _social_account_count(db, institute))
    network = str(body.get("network") or "").strip().lower()
    if network not in SOCIAL_NETWORKS:
        raise AppError(
            "INVALID_NETWORK",
            "Supported: " + ", ".join(SOCIAL_NETWORKS) + ".",
            422,
        )
    access_token = str(body.get("access_token") or "").strip()
    if not access_token:
        raise AppError(
            "TOKEN_REQUIRED",
            "Paste an access token from the network’s developer app after you authorize. Accounts without a token are not Connected.",
            422,
        )
    # Upsert: upgrade existing local row for this network when authenticating
    row = db.scalar(
        select(InstituteSocialAccount).where(
            InstituteSocialAccount.institute_id == institute.id,
            InstituteSocialAccount.network == network,
        ).order_by(InstituteSocialAccount.created_at.desc())
    )
    if row is None:
        row = InstituteSocialAccount(
            institute_id=institute.id,
            network=network,
            connected_by_user_id=user_id,
        )
        db.add(row)
    row.account_name = str(body.get("account_name") or row.account_name or network)[:200]
    if body.get("external_id"):
        row.external_id = str(body.get("external_id") or "")[:128]
    row.token_ciphertext = encrypt_secret(access_token)
    if body.get("refresh_token"):
        row.refresh_ciphertext = encrypt_secret(str(body["refresh_token"]))
    row.status = "connected"
    row.last_error = ""
    row.connected_by_user_id = user_id
    db.flush()
    return social_account_out(row)


def auto_connect_social_accounts(db: Session, institute: Institute, user_id: uuid.UUID, body: dict | None = None) -> dict:
    """Add local placeholder accounts for Social Studio previews (not authenticated).

    Without an access token, status is `local` — never `connected`. Pass access_token
    to mark networks as truly connected.
    """
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    body = body or {}
    requested = body.get("networks") if isinstance(body.get("networks"), list) else list(SOCIAL_NETWORKS)
    networks = []
    for n in requested:
        key = str(n or "").strip().lower()
        if key in SOCIAL_NETWORKS and key not in networks:
            networks.append(key)
    if not networks:
        raise AppError("INVALID_NETWORK", "Select at least one network.", 422)

    access_token = str(body.get("access_token") or "").strip()
    existing_rows = db.scalars(
        select(InstituteSocialAccount).where(InstituteSocialAccount.institute_id == institute.id)
    ).all()
    by_network = {r.network: r for r in existing_rows}
    brand = str(body.get("account_name") or institute.name or "Campus").strip()[:180] or "Campus"
    created: list[dict] = []
    skipped: list[str] = []
    for network in networks:
        existing = by_network.get(network)
        if existing is not None and (existing.token_ciphertext or not access_token):
            # Already authenticated, or local placeholder already exists
            if existing.token_ciphertext and existing.status != "connected":
                existing.status = "connected"
            elif not existing.token_ciphertext and existing.status == "connected":
                existing.status = "local"
            skipped.append(network)
            continue
        if existing is None:
            entitlements.assert_cap(db, institute, "social_accounts_max", _social_account_count(db, institute))
            label = SOCIAL_NETWORK_LABELS.get(network, network)
            existing = InstituteSocialAccount(
                institute_id=institute.id,
                network=network,
                account_name=f"{brand} · {label}"[:200],
                external_id=f"auto-{network}",
                connected_by_user_id=user_id,
            )
            db.add(existing)
            created.append(network)
        if access_token:
            existing.token_ciphertext = encrypt_secret(access_token)
            existing.status = "connected"
            existing.last_error = ""
        else:
            existing.status = "local"
            existing.last_error = ""
        existing.connected_by_user_id = user_id
        by_network[network] = existing
        db.flush()
    return {
        "created": [social_account_out(by_network[n]) for n in created if n in by_network],
        "skipped": skipped,
        "items": list_social_accounts(db, institute),
    }


def ai_social_draft(db: Session, institute: Institute, brief: str, networks: list[str]) -> dict:
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    consume_ai_generation(db, institute)
    from backend.app.services import ai_service

    cfg = require_institute_ai_cfg(institute)
    system = (
        "You write social posts for a training institute. Return JSON with key variants, "
        "each network mapped to {text} or {caption, hashtags}."
    )
    user = f"Institute: {institute.name}\nNetworks: {', '.join(networks)}\nBrief:\n{brief}"
    model = (cfg.models or {}).get("fast") or "gpt-4o-mini"
    raw = ai_service.complete_json_messages(
        cfg,
        model=model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return {"variants": (raw or {}).get("variants") or {}, "ai": True}


def list_social_posts(db: Session, institute: Institute) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    rows = db.scalars(
        select(InstituteSocialPost)
        .where(InstituteSocialPost.institute_id == institute.id)
        .order_by(InstituteSocialPost.created_at.desc())
    ).all()
    return [social_post_out(r) for r in rows]


def _parse_scheduled_at(value) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def get_social_post(db: Session, institute: Institute, post_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    row = db.scalar(select(InstituteSocialPost).where(
        InstituteSocialPost.id == post_id,
        InstituteSocialPost.institute_id == institute.id,
    ))
    if row is None:
        raise AppError("NOT_FOUND", "Post not found.", 404)
    return social_post_out(row)


def create_social_post(db: Session, institute: Institute, user_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    variants = body.get("variants") if isinstance(body.get("variants"), dict) else {}
    variants = dict(variants)
    account_ids = body.get("account_ids") if isinstance(body.get("account_ids"), list) else []
    account_ids = [str(x) for x in account_ids if x]
    ai_assisted = bool(body.get("ai_assisted"))
    action = str(body.get("action") or "").strip().lower()
    # action: draft | pending_approval | schedule | publish_now
    if not action:
        if body.get("scheduled_at"):
            action = "schedule"
        elif ai_assisted:
            action = "pending_approval"
        else:
            action = "draft"

    meta = variants.get("__meta") if isinstance(variants.get("__meta"), dict) else {}
    meta = dict(meta)
    if account_ids:
        meta["account_ids"] = account_ids
    if ai_assisted:
        meta["ai_assisted"] = True
    if meta:
        variants["__meta"] = meta

    scheduled_at = _parse_scheduled_at(body.get("scheduled_at"))
    if action == "schedule":
        if not scheduled_at:
            raise AppError("SCHEDULE_REQUIRED", "Pick a date and time to schedule this post.", 422)
        status = "scheduled"
    elif action == "pending_approval":
        status = "pending_approval"
        scheduled_at = scheduled_at  # may be set for after-approval schedule hint
    elif action == "publish_now":
        status = "draft"  # publish endpoint sets final status
    else:
        status = "draft"
        if scheduled_at:
            status = "scheduled"

    row = InstituteSocialPost(
        institute_id=institute.id,
        created_by_user_id=user_id,
        body=str(body.get("body") or ""),
        variants=variants,
        media_urls=body.get("media_urls") if isinstance(body.get("media_urls"), list) else [],
        scheduled_at=scheduled_at,
        status=status,
    )
    db.add(row)
    db.flush()

    if action == "publish_now":
        if not account_ids:
            raise AppError("NO_ACCOUNTS", "Select at least one connected social account.", 422)
        return publish_social_post_now(db, institute, row.id, account_ids)

    return social_post_out(row)


def update_social_post(db: Session, institute: Institute, post_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    row = db.scalar(select(InstituteSocialPost).where(
        InstituteSocialPost.id == post_id,
        InstituteSocialPost.institute_id == institute.id,
    ))
    if row is None:
        raise AppError("NOT_FOUND", "Post not found.", 404)
    if str(row.status or "") in ("published", "publishing", "partial"):
        raise AppError("INVALID_STATUS", "Published posts cannot be edited.", 422)

    variants = body.get("variants") if isinstance(body.get("variants"), dict) else dict(row.variants or {})
    variants = dict(variants)
    account_ids = body.get("account_ids") if isinstance(body.get("account_ids"), list) else _social_account_ids(variants)
    account_ids = [str(x) for x in account_ids if x]
    ai_assisted = bool(body.get("ai_assisted")) if "ai_assisted" in body else bool(
        isinstance(variants.get("__meta"), dict) and (variants.get("__meta") or {}).get("ai_assisted")
    )
    action = str(body.get("action") or "").strip().lower()

    meta = variants.get("__meta") if isinstance(variants.get("__meta"), dict) else {}
    meta = dict(meta)
    if account_ids:
        meta["account_ids"] = account_ids
    if ai_assisted:
        meta["ai_assisted"] = True
    if meta:
        variants["__meta"] = meta

    scheduled_at = _parse_scheduled_at(body.get("scheduled_at")) if "scheduled_at" in body else row.scheduled_at
    if not action:
        action = "draft"
        if scheduled_at and str(row.status or "") == "scheduled":
            action = "schedule"

    if action == "schedule":
        if not scheduled_at:
            raise AppError("SCHEDULE_REQUIRED", "Pick a date and time to schedule this post.", 422)
        status = "scheduled"
    elif action == "pending_approval":
        status = "pending_approval"
    elif action == "publish_now":
        if not account_ids:
            raise AppError("NO_ACCOUNTS", "Select at least one connected social account.", 422)
        row.body = str(body.get("body") if "body" in body else row.body or "")
        row.variants = variants
        row.media_urls = body.get("media_urls") if isinstance(body.get("media_urls"), list) else (row.media_urls or [])
        row.scheduled_at = scheduled_at
        row.status = "approved"
        db.flush()
        return publish_social_post_now(db, institute, row.id, account_ids)
    else:
        status = "draft"
        if scheduled_at:
            status = "scheduled"

    row.body = str(body.get("body") if "body" in body else row.body or "")
    row.variants = variants
    row.media_urls = body.get("media_urls") if isinstance(body.get("media_urls"), list) else (row.media_urls or [])
    row.scheduled_at = scheduled_at
    row.status = status
    db.flush()
    return social_post_out(row)


def approve_social_post(
    db: Session, institute: Institute, post_id: uuid.UUID, body: dict | None = None,
) -> dict:
    """Institute admin approves an AI-assisted / pending post, optionally schedule or publish."""
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    body = body or {}
    post = db.scalar(select(InstituteSocialPost).where(
        InstituteSocialPost.id == post_id, InstituteSocialPost.institute_id == institute.id))
    if post is None:
        raise AppError("NOT_FOUND", "Post not found.", 404)
    if post.status not in ("pending_approval", "draft", "approved"):
        raise AppError("INVALID_STATUS", f"Cannot approve a post with status '{post.status}'.", 422)

    variants = dict(post.variants or {})
    meta = variants.get("__meta") if isinstance(variants.get("__meta"), dict) else {}
    meta = dict(meta)
    account_ids = body.get("account_ids") if isinstance(body.get("account_ids"), list) else meta.get("account_ids") or []
    account_ids = [str(x) for x in account_ids if x]
    if account_ids:
        meta["account_ids"] = account_ids
    meta["approved_at"] = _now().isoformat()
    variants["__meta"] = meta
    post.variants = variants

    action = str(body.get("action") or "approve").strip().lower()
    scheduled_at = _parse_scheduled_at(body.get("scheduled_at")) or post.scheduled_at

    if action == "publish_now":
        if not account_ids:
            raise AppError("NO_ACCOUNTS", "Select at least one connected social account.", 422)
        post.status = "approved"
        db.flush()
        return publish_social_post_now(db, institute, post.id, account_ids)

    if action == "schedule":
        if not scheduled_at:
            raise AppError("SCHEDULE_REQUIRED", "Pick a date and time to schedule this post.", 422)
        post.scheduled_at = scheduled_at
        post.status = "scheduled"
        db.flush()
        return social_post_out(post)

    post.status = "approved"
    if scheduled_at:
        post.scheduled_at = scheduled_at
    db.flush()
    return social_post_out(post)


def publish_social_post_now(db: Session, institute: Institute, post_id: uuid.UUID, account_ids: list[str]) -> dict:
    """Fan-out deliveries. Simulated adapters never count as live ``published``."""
    entitlements.assert_module(db, institute, MODULE_SOCIAL)
    post = db.scalar(select(InstituteSocialPost).where(
        InstituteSocialPost.id == post_id, InstituteSocialPost.institute_id == institute.id))
    if post is None:
        raise AppError("NOT_FOUND", "Post not found.", 404)
    if post.status == "pending_approval":
        raise AppError("APPROVAL_REQUIRED", "Approve this post before publishing.", 422)
    month_start = _now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    sent = db.scalar(select(func.count()).select_from(InstituteSocialDelivery).where(
        InstituteSocialDelivery.institute_id == institute.id,
        InstituteSocialDelivery.published_at >= month_start,
        InstituteSocialDelivery.status == "published",
    )) or 0
    ids = [str(x) for x in (account_ids or []) if x] or _social_account_ids(post.variants)
    accounts = []
    for aid in ids:
        acc = db.scalar(select(InstituteSocialAccount).where(
            InstituteSocialAccount.id == uuid.UUID(str(aid)),
            InstituteSocialAccount.institute_id == institute.id,
            InstituteSocialAccount.status.in_(("connected", "local")),
        ))
        if acc:
            accounts.append(acc)
    if not accounts:
        raise AppError("NO_ACCOUNTS", "Select at least one connected social account.", 422)
    entitlements.assert_cap(db, institute, "social_posts_per_month_max", int(sent))
    deliveries = []
    for acc in accounts:
        variant = _social_variants_clean(post.variants).get(acc.network) or {}
        text = str(variant.get("text") or variant.get("caption") or post.body or "")
        from backend.app.services import campus_complete_service
        try:
            external_id, simulated = campus_complete_service.publish_to_network(
                acc, text, institute=institute,
            )
            status = "simulated" if simulated else "published"
            err = "Simulated delivery — connect a live API for this network." if simulated else ""
        except AppError as exc:
            external_id = ""
            status = "failed"
            err = str(exc.message if hasattr(exc, "message") else exc)[:500]
        delivery = InstituteSocialDelivery(
            institute_id=institute.id, post_id=post.id, account_id=acc.id,
            network=acc.network, variant_text=text, status=status,
            external_post_id=str(external_id)[:128],
            error=err[:500],
            published_at=_now() if status in ("published", "simulated") else None,
        )
        db.add(delivery)
        deliveries.append(delivery)
    statuses = {d.status for d in deliveries}
    if statuses == {"published"}:
        post.status = "published"
    elif statuses == {"simulated"} or statuses == {"published", "simulated"}:
        post.status = "simulated" if "published" not in statuses else "partial"
    elif "published" in statuses or "simulated" in statuses:
        post.status = "partial"
    else:
        post.status = "failed"
    db.flush()
    return {
        "post": social_post_out(post),
        "deliveries": [
            {
                "id": str(d.id), "network": d.network, "status": d.status,
                "external_post_id": d.external_post_id, "error": d.error,
                "simulated": d.status == "simulated",
            }
            for d in deliveries
        ],
    }


def publish_due_social_posts(db: Session) -> int:
    """Celery tick: publish scheduled posts that are due."""
    now = _now()
    rows = db.scalars(select(InstituteSocialPost).where(
        InstituteSocialPost.status == "scheduled",
        InstituteSocialPost.scheduled_at.is_not(None),
        InstituteSocialPost.scheduled_at <= now,
    ).limit(50)).all()
    done = 0
    for post in rows:
        institute = db.get(Institute, post.institute_id)
        if institute is None:
            post.status = "failed"
            continue
        ids = _social_account_ids(post.variants)
        if not ids:
            accounts = db.scalars(select(InstituteSocialAccount).where(
                InstituteSocialAccount.institute_id == post.institute_id,
                InstituteSocialAccount.status.in_(("connected", "local")),
            )).all()
            ids = [str(a.id) for a in accounts]
        if not ids:
            post.status = "failed"
            continue
        try:
            publish_social_post_now(db, institute, post.id, ids)
            done += 1
        except AppError:
            post.status = "failed"
    db.flush()
    return done


# ---- growth extras ----
def list_events(db: Session, institute: Institute, *, published_only: bool = False) -> list[dict]:
    stmt = select(InstituteEvent).where(InstituteEvent.institute_id == institute.id)
    if published_only:
        stmt = stmt.where(InstituteEvent.is_published.is_(True))
    return [event_out(r) for r in db.scalars(stmt.order_by(InstituteEvent.starts_at.desc().nullslast())).all()]


def get_event(db: Session, institute: Institute, event_id: uuid.UUID) -> dict:
    entitlements.assert_module(db, institute, MODULE_EVENTS)
    row = db.scalar(select(InstituteEvent).where(
        InstituteEvent.id == event_id, InstituteEvent.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Event not found.", 404)
    return event_out(row)


def upsert_event(db: Session, institute: Institute, body: dict, event_id: uuid.UUID | None = None) -> dict:
    entitlements.assert_module(db, institute, MODULE_EVENTS)
    creating = event_id is None
    if event_id:
        row = db.scalar(select(InstituteEvent).where(
            InstituteEvent.id == event_id, InstituteEvent.institute_id == institute.id))
        if row is None:
            raise AppError("NOT_FOUND", "Event not found.", 404)
    else:
        row = InstituteEvent(institute_id=institute.id)
        db.add(row)

    title = str(body.get("title") or row.title or "").strip()[:200]
    if creating and not title:
        raise AppError("VALIDATION", "Event title is required.", 422)
    row.title = title or row.title or "Event"
    row.slug = _slugify(str(body.get("slug") or row.slug or row.title))[:160]
    if "summary" in body or creating:
        row.summary = str(body.get("summary") or "")[:5000]
    if "body_html" in body or creating:
        row.body_html = str(body.get("body_html") or "")

    code = str(body.get("event_code") or getattr(row, "event_code", "") or "").strip()[:64]
    row.event_code = code or _gen_event_code(row.title)
    if "event_type" in body or creating:
        row.event_type = str(body.get("event_type") or "")[:64]
    if "category" in body or creating:
        row.category = str(body.get("category") or "")[:120]
    if "cover_url" in body or creating:
        row.cover_url = str(body.get("cover_url") or "")[:500]
    if "meeting_url" in body or creating:
        row.meeting_url = str(body.get("meeting_url") or "")[:500]
    if "venue" in body or creating:
        row.venue = str(body.get("venue") or "")[:255]
    if "capacity" in body:
        row.capacity = max(0, int(body.get("capacity") or 0))

    status = str(body.get("status") or getattr(row, "status", None) or "draft").strip().lower()[:16]
    if status not in ("draft", "scheduled", "published", "cancelled", "completed", "archived"):
        status = "draft"
    if "is_published" in body:
        row.is_published = bool(body["is_published"])
        if row.is_published and status == "draft":
            status = "published"
        if not row.is_published and status == "published":
            status = "draft"
    elif status == "published":
        row.is_published = True
    row.status = status

    if "starts_at" in body:
        row.starts_at = _parse_iso_dt(body.get("starts_at"))
    elif body.get("starts_at"):
        row.starts_at = _parse_iso_dt(body.get("starts_at"))
    if "ends_at" in body:
        row.ends_at = _parse_iso_dt(body.get("ends_at"))
    if row.starts_at and row.ends_at and row.ends_at < row.starts_at:
        raise AppError("VALIDATION", "End time must be after start time.", 422)

    if body.get("location_id"):
        location_id = uuid.UUID(str(body["location_id"]))
        loc = db.scalar(select(InstituteLocation).where(
            InstituteLocation.id == location_id, InstituteLocation.institute_id == institute.id))
        if loc is None:
            raise AppError("NOT_FOUND", "Branch not found.", 404)
        row.location_id = location_id
    elif "location_id" in body and not body.get("location_id"):
        row.location_id = None

    if "details" in body and isinstance(body.get("details"), dict):
        row.details = body["details"]

    db.flush()
    return event_out(row)


def list_referrals(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteReferralCode).where(
        InstituteReferralCode.institute_id == institute.id)).all()
    return [
        {"id": str(r.id), "code": r.code, "label": r.label, "partner_name": r.partner_name,
         "uses": r.uses, "is_active": r.is_active}
        for r in rows
    ]


def create_referral(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_REFERRALS)
    code = str(body.get("code") or secrets.token_hex(3)).upper()[:40]
    row = InstituteReferralCode(
        institute_id=institute.id, code=code,
        label=str(body.get("label") or "")[:120],
        partner_name=str(body.get("partner_name") or "")[:120],
        is_active=True,
    )
    db.add(row)
    db.flush()
    return {"id": str(row.id), "code": row.code, "label": row.label, "partner_name": row.partner_name,
            "uses": row.uses, "is_active": row.is_active}


def save_whatsapp_settings(db: Session, institute: Institute, body: dict) -> dict:
    from backend.app.core.campus_modules import MODULE_WHATSAPP
    entitlements.assert_module(db, institute, MODULE_WHATSAPP)
    settings = dict(institute.settings or {})
    wa = dict(settings.get("whatsapp_cloud") or {})
    if body.get("phone_number_id") is not None:
        wa["phone_number_id"] = str(body.get("phone_number_id") or "")[:64]
    if body.get("waba_id") is not None:
        wa["waba_id"] = str(body.get("waba_id") or "")[:64]
    if body.get("access_token"):
        wa["access_token_encrypted"] = encrypt_secret(str(body["access_token"]))
    if body.get("fee_reminder_template") is not None:
        wa["fee_reminder_template"] = str(body.get("fee_reminder_template") or "fee_reminder")[:120]
    if body.get("language_code") is not None:
        wa["language_code"] = str(body.get("language_code") or "en")[:16]
    wa["enabled"] = bool(body.get("enabled", wa.get("enabled", False)))
    settings["whatsapp_cloud"] = wa
    institute.settings = settings
    db.flush()
    return whatsapp_settings_out(institute)


def whatsapp_settings_out(institute: Institute) -> dict:
    wa = dict((institute.settings or {}).get("whatsapp_cloud") or {})
    return {
        "enabled": bool(wa.get("enabled")),
        "phone_number_id": wa.get("phone_number_id") or "",
        "waba_id": wa.get("waba_id") or "",
        "access_token_configured": bool(wa.get("access_token_encrypted")),
        "fee_reminder_template": str(wa.get("fee_reminder_template") or "fee_reminder"),
        "language_code": str(wa.get("language_code") or "en"),
    }


def save_payments_byok(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_PAYMENTS_BYOK)
    settings = dict(institute.settings or {})
    pay = dict(settings.get("payments") or {})
    if body.get("provider") is not None:
        pay["provider"] = str(body.get("provider") or "razorpay")[:32]
    if body.get("key_id") is not None:
        pay["key_id"] = str(body.get("key_id") or "")[:120]
    if body.get("key_secret"):
        pay["key_secret_encrypted"] = encrypt_secret(str(body["key_secret"]))
    if body.get("webhook_secret"):
        pay["webhook_secret_encrypted"] = encrypt_secret(str(body["webhook_secret"]))
    if not pay.get("webhook_path_token"):
        pay["webhook_path_token"] = secrets.token_urlsafe(16)
    pay["enabled"] = bool(body.get("enabled", pay.get("enabled", False)))
    pay["mode"] = str(body.get("mode") or pay.get("mode") or "test")[:16]
    settings["payments"] = pay
    institute.settings = settings
    db.flush()
    return payments_byok_out(institute)


def payments_byok_out(institute: Institute) -> dict:
    pay = dict((institute.settings or {}).get("payments") or {})
    token = pay.get("webhook_path_token") or ""
    return {
        "enabled": bool(pay.get("enabled")),
        "provider": pay.get("provider") or "razorpay",
        "key_id": pay.get("key_id") or "",
        "mode": pay.get("mode") or "test",
        "key_secret_configured": bool(pay.get("key_secret_encrypted")),
        "webhook_secret_configured": bool(pay.get("webhook_secret_encrypted")),
        "webhook_path_token": token,
        "webhook_url": f"/api/site/campus-os/payments/{institute.id}/{token}/webhook" if token else "",
    }


def institute_ai_out(institute: Institute) -> dict:
    ai = dict((institute.settings or {}).get("ai") or {})
    return {
        "enabled": bool(ai.get("enabled", True)),
        "base_url": str(ai.get("base_url") or "https://api.openai.com/v1")[:300],
        "model": str(ai.get("model") or "gpt-4o-mini")[:120],
        "api_key_configured": bool(ai.get("api_key_encrypted")),
    }


def save_institute_ai(db: Session, institute: Institute, body: dict) -> dict:
    settings = dict(institute.settings or {})
    ai = dict(settings.get("ai") or {})
    if body.get("enabled") is not None:
        ai["enabled"] = bool(body.get("enabled"))
    if body.get("base_url") is not None:
        ai["base_url"] = str(body.get("base_url") or "https://api.openai.com/v1")[:300]
    if body.get("model") is not None:
        ai["model"] = str(body.get("model") or "gpt-4o-mini")[:120]
    if body.get("clear_key"):
        ai.pop("api_key_encrypted", None)
    elif body.get("api_key"):
        ai["api_key_encrypted"] = encrypt_secret(str(body["api_key"]))
    settings["ai"] = ai
    institute.settings = settings
    db.flush()
    return institute_ai_out(institute)


def require_institute_ai_cfg(institute: Institute):
    """Build EffectiveAi from institute BYOK only — never platform shared AI."""
    from backend.app.services.platform_settings_service import EffectiveAi

    ai = dict((institute.settings or {}).get("ai") or {})
    if not ai.get("enabled", True):
        raise AppError(
            "AI_DISABLED",
            "Institute OpenAI is disabled. Enable it in Settings → OpenAI.",
            503,
        )
    encrypted = ai.get("api_key_encrypted")
    if not encrypted:
        raise AppError(
            "AI_DISABLED",
            "Add your OpenAI key in Settings → OpenAI. Campus AI does not use the platform key.",
            503,
        )
    api_key = decrypt_secret(str(encrypted))
    if not api_key:
        raise AppError(
            "AI_DISABLED",
            "Add your OpenAI key in Settings → OpenAI. Campus AI does not use the platform key.",
            503,
        )
    model = str(ai.get("model") or "gpt-4o-mini")[:120]
    return EffectiveAi(
        enabled=True,
        provider="openai",
        base_url=str(ai.get("base_url") or "https://api.openai.com/v1")[:300],
        api_key=api_key,
        models={"fast": model, "default": model},
        features={},
    )


def list_fee_plans(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteFeePlan).where(InstituteFeePlan.institute_id == institute.id)).all()
    return [fee_plan_out(r) for r in rows]


def create_fee_plan(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    row = InstituteFeePlan(
        institute_id=institute.id,
        name=str(body.get("name") or "Fee plan")[:120],
        total_cents=max(0, int(body.get("total_cents") or 0)),
        installment_count=max(1, int(body.get("installment_count") or 1)),
        status="active",
    )
    if body.get("course_id"):
        row.course_id = uuid.UUID(str(body["course_id"]))
    db.add(row)
    db.flush()
    return fee_plan_out(row)


def list_student_fees(db: Session, institute: Institute) -> list[dict]:
    rows = db.scalars(select(InstituteStudentFee).where(InstituteStudentFee.institute_id == institute.id)
                      .order_by(InstituteStudentFee.due_at.desc().nullslast())).all()
    return [student_fee_out(r) for r in rows]


def create_student_fee(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    row = InstituteStudentFee(
        institute_id=institute.id,
        user_id=uuid.UUID(str(body["user_id"])),
        label=str(body.get("label") or "Fee")[:160],
        amount_cents=max(0, int(body.get("amount_cents") or 0)),
        status="due",
    )
    if body.get("due_at"):
        row.due_at = datetime.fromisoformat(str(body["due_at"]).replace("Z", "+00:00"))
    if body.get("course_id"):
        row.course_id = uuid.UUID(str(body["course_id"]))
    if body.get("fee_plan_id"):
        row.fee_plan_id = uuid.UUID(str(body["fee_plan_id"]))
    db.add(row)
    db.flush()
    return student_fee_out(row)


def mark_fee_refund(db: Session, institute: Institute, fee_id: uuid.UUID, body: dict) -> dict:
    """Institute-responsible refund record (no platform merchant refund)."""
    entitlements.assert_module(db, institute, MODULE_FEE_PLANS)
    row = db.scalar(select(InstituteStudentFee).where(
        InstituteStudentFee.id == fee_id, InstituteStudentFee.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Fee not found.", 404)
    amount = max(0, int(body.get("refunded_cents") or row.amount_cents))
    row.refunded_cents = min(amount, row.amount_cents)
    row.refund_note = str(body.get("refund_note") or "")[:255]
    row.status = "refunded" if row.refunded_cents >= row.amount_cents else "partial_refund"
    db.flush()
    return student_fee_out(row)


def send_due_fee_reminders(db: Session) -> int:
    """Email via institute SMTP; WhatsApp via institute Cloud API when configured."""
    from backend.app.models import User
    from backend.app.services import campus_complete_service

    now = _now()
    horizon = now + timedelta(days=3)
    fees = db.scalars(select(InstituteStudentFee).where(
        InstituteStudentFee.status == "due",
        InstituteStudentFee.due_at.is_not(None),
        InstituteStudentFee.due_at <= horizon,
    ).limit(100)).all()
    sent = 0
    for fee in fees:
        institute = db.get(Institute, fee.institute_id)
        if institute is None:
            continue
        if not (
            entitlements.has_module(db, institute, MODULE_FEE_REMINDERS)
            or entitlements.has_module(db, institute, MODULE_FEE_PLANS)
        ):
            continue
        channels: list[str] = []
        if campus_complete_service.send_fee_reminder_email(db, institute, fee):
            channels.append("email")
        wa = dict((institute.settings or {}).get("whatsapp_cloud") or {})
        user = db.get(User, fee.user_id)
        phone = ""
        if user is not None and getattr(user, "profile", None) is not None:
            phone = str(user.profile.phone or "")
        if not phone and user is not None:
            from backend.app.models import UserProfile
            profile = db.scalar(select(UserProfile).where(UserProfile.user_id == user.id))
            phone = str(profile.phone or "") if profile else ""
        if wa.get("enabled") and wa.get("access_token_encrypted") and phone:
            try:
                due = fee.due_at.strftime("%d %b %Y") if fee.due_at else ""
                campus_complete_service.send_whatsapp_template(
                    institute,
                    to_phone=phone,
                    template_name=str(wa.get("fee_reminder_template") or "fee_reminder"),
                    body_params=[institute.name, f"{fee.amount_cents / 100:.2f}", due],
                )
                channels.append("whatsapp")
            except AppError:
                pass
        settings_dict = dict(institute.settings or {})
        log = list(settings_dict.get("fee_reminder_log") or [])[-50:]
        log.append({"fee_id": str(fee.id), "at": _now().isoformat(), "channels": channels})
        settings_dict["fee_reminder_log"] = log
        institute.settings = settings_dict
        if channels:
            from backend.app.services import notification_service
            notification_service.notify_event(
                db, fee.user_id, "fee_reminder",
                link="/app/campus-fees",
                variables={
                    "plan_name": fee.label or "Fee",
                    "message": f"Payment due for {fee.label or 'your course'}.",
                },
            )
            sent += 1
    db.flush()
    return sent


def document_out(row: InstituteDocument) -> dict:
    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    return {
        "id": str(row.id),
        "user_id": str(row.user_id),
        "title": row.title,
        "description": getattr(row, "description", "") or "",
        "doc_type": row.doc_type,
        "file_url": row.file_url,
        "status": getattr(row, "status", "active") or "active",
        "issued_on": getattr(row, "issued_on", "") or "",
        "expires_on": getattr(row, "expires_on", "") or "",
        "visibility": getattr(row, "visibility", "staff") or "staff",
        "uploaded_by_user_id": str(row.uploaded_by_user_id) if row.uploaded_by_user_id else None,
        "details": details,
        "tags": details.get("tags") if isinstance(details.get("tags"), list) else [],
        "notes": str(details.get("notes") or ""),
        "file_name": str(details.get("file_name") or ""),
        "file_kind": str(details.get("file_kind") or ""),
        "shared_with_parent": bool(details.get("shared_with_parent")),
        "created_at": _iso(getattr(row, "created_at", None)),
    }


def add_document(db: Session, institute: Institute, uploader_id: uuid.UUID, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_DOCUMENT_VAULT)
    user_id = uuid.UUID(str(body.get("user_id") or ""))
    from backend.app.models.institute import InstituteAssignment

    assignment = db.scalar(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.student_user_id == user_id,
        )
    )
    if assignment is None:
        raise AppError("STUDENT_NOT_FOUND", "Pick a student on your campus roster.", 422)

    status = str(body.get("status") or "active").strip().lower()[:16]
    if status not in ("active", "archived", "expired"):
        status = "active"
    visibility = str(body.get("visibility") or "staff").strip().lower()[:32]
    if visibility not in ("staff", "student", "parent", "all"):
        visibility = "staff"
    doc_type = str(body.get("doc_type") or "").strip().lower()[:40]
    details_in = body.get("details") if isinstance(body.get("details"), dict) else {}
    details = dict(details_in)
    if "notes" in body:
        details["notes"] = str(body.get("notes") or "")[:1000]
    if "file_name" in body:
        details["file_name"] = str(body.get("file_name") or "")[:200]
    if "file_kind" in body:
        details["file_kind"] = str(body.get("file_kind") or "")[:40]
    if "shared_with_parent" in body:
        details["shared_with_parent"] = bool(body.get("shared_with_parent"))
    tags = body.get("tags")
    if isinstance(tags, list):
        details["tags"] = [str(t).strip()[:40] for t in tags if str(t).strip()][:20]
    elif isinstance(tags, str) and tags.strip():
        details["tags"] = [t.strip()[:40] for t in tags.split(",") if t.strip()][:20]

    row = InstituteDocument(
        institute_id=institute.id,
        user_id=user_id,
        title=str(body.get("title") or "Document")[:160],
        description=str(body.get("description") or "")[:4000],
        doc_type=doc_type,
        file_url=str(body.get("file_url") or "")[:500],
        status=status,
        issued_on=str(body.get("issued_on") or "")[:10],
        expires_on=str(body.get("expires_on") or "")[:10],
        visibility=visibility,
        uploaded_by_user_id=uploader_id,
        details=details,
    )
    db.add(row)
    db.flush()
    return document_out(row)


def _parent_details(body: dict, existing: dict | None = None) -> dict:
    base = dict(existing or {})
    details_in = body.get("details") if isinstance(body.get("details"), dict) else {}
    merged = {**base, **details_in}
    for key, maxlen in (
        ("address_line", 255),
        ("city", 100),
        ("state", 100),
        ("postal_code", 16),
        ("alt_phone", 40),
        ("occupation", 120),
        ("notes", 1000),
    ):
        if key in body:
            merged[key] = str(body.get(key) or "")[:maxlen]
        elif key in details_in:
            merged[key] = str(details_in.get(key) or "")[:maxlen]
    for key in ("is_primary_contact", "notify_email", "notify_sms"):
        if key in body:
            merged[key] = bool(body.get(key))
        elif key in details_in:
            merged[key] = bool(details_in.get(key))
    return merged


def parent_link_out(row: InstituteParentLink) -> dict:
    details = dict(row.details) if isinstance(getattr(row, "details", None), dict) else {}
    return {
        "id": str(row.id),
        "student_user_id": str(row.student_user_id),
        "guardian_name": row.guardian_name,
        "guardian_email": row.guardian_email,
        "guardian_phone": row.guardian_phone,
        "relationship": getattr(row, "relationship", "") or "guardian",
        "status": row.status,
        "access_token": row.access_token,
        "details": details,
        "address_line": str(details.get("address_line") or ""),
        "city": str(details.get("city") or ""),
        "state": str(details.get("state") or ""),
        "postal_code": str(details.get("postal_code") or ""),
        "alt_phone": str(details.get("alt_phone") or ""),
        "occupation": str(details.get("occupation") or ""),
        "notes": str(details.get("notes") or ""),
        "is_primary_contact": bool(details.get("is_primary_contact")),
        "notify_email": bool(details.get("notify_email", True)),
        "notify_sms": bool(details.get("notify_sms")),
        "created_at": _iso(getattr(row, "created_at", None)),
    }


def create_parent_link(db: Session, institute: Institute, body: dict) -> dict:
    entitlements.assert_module(db, institute, MODULE_PARENT_PORTAL)
    student_user_id = uuid.UUID(str(body.get("student_user_id") or ""))
    # Ensure the student belongs to this institute roster.
    from backend.app.models.institute import InstituteAssignment

    assignment = db.scalar(
        select(InstituteAssignment).where(
            InstituteAssignment.institute_id == institute.id,
            InstituteAssignment.student_user_id == student_user_id,
        )
    )
    if assignment is None:
        raise AppError("STUDENT_NOT_FOUND", "Pick a student on your campus roster.", 422)

    status = str(body.get("status") or "active").strip().lower()[:16]
    if status not in ("active", "inactive", "revoked"):
        status = "active"
    relationship = str(body.get("relationship") or "guardian").strip().lower()[:40]
    if relationship not in ("father", "mother", "guardian", "other"):
        relationship = "guardian"

    token = secrets.token_urlsafe(24)
    row = InstituteParentLink(
        institute_id=institute.id,
        student_user_id=student_user_id,
        guardian_name=str(body.get("guardian_name") or "")[:120],
        guardian_email=str(body.get("guardian_email") or "")[:320],
        guardian_phone=str(body.get("guardian_phone") or "")[:40],
        relationship=relationship,
        access_token=token[:64],
        status=status,
        details=_parent_details(body),
    )
    db.add(row)
    db.flush()
    return parent_link_out(row)


def analytics_summary(db: Session, institute: Institute) -> dict:
    iid = institute.id

    def _count(model, *extra) -> int:
        stmt = select(func.count()).select_from(model).where(model.institute_id == iid, *extra)
        return int(db.scalar(stmt) or 0)

    courses = _count(InstituteCourse)
    courses_published = _count(InstituteCourse, InstituteCourse.is_published.is_(True))
    trainers = _count(InstituteTrainer)
    trainers_public = _count(InstituteTrainer, InstituteTrainer.is_public.is_(True), InstituteTrainer.status == "active")
    blog_posts = _count(InstituteBlogPost)
    blog_published = _count(InstituteBlogPost, InstituteBlogPost.is_published.is_(True))
    certificates = _count(InstituteCertificate)
    social_posts = _count(InstituteSocialPost)
    social_drafts = _count(InstituteSocialPost, InstituteSocialPost.status == "draft")
    events = _count(InstituteEvent)
    events_published = _count(InstituteEvent, InstituteEvent.is_published.is_(True))
    fees_due = _count(InstituteStudentFee, InstituteStudentFee.status == "due")
    fees_paid = _count(InstituteStudentFee, InstituteStudentFee.status == "paid")
    fees_overdue = _count(InstituteStudentFee, InstituteStudentFee.status == "overdue")
    fees_due_cents = int(
        db.scalar(
            select(func.coalesce(func.sum(InstituteStudentFee.amount_cents), 0)).where(
                InstituteStudentFee.institute_id == iid,
                InstituteStudentFee.status.in_(("due", "overdue")),
            )
        )
        or 0
    )
    contact_requests = _count(InstituteContactRequest)
    contact_new = _count(InstituteContactRequest, InstituteContactRequest.status == "new")
    students_active = _count(InstituteAssignment, InstituteAssignment.status == AssignmentStatus.ACTIVE)
    students_invited = _count(
        InstituteAssignment,
        InstituteAssignment.status.in_(
            (AssignmentStatus.INVITED, AssignmentStatus.PENDING_CANDIDATE_ACCEPTANCE)
        ),
    )
    live_classes = _count(InstituteLiveClass)
    assessments = _count(InstituteAssessment)
    batches = _count(InstituteBatch)
    enrollments = _count(InstituteBatchEnrollment)
    referrals = _count(InstituteReferralCode)
    referrals_active = _count(InstituteReferralCode, InstituteReferralCode.is_active.is_(True))
    locations = _count(InstituteLocation)
    media_assets = _count(InstituteMediaAsset)
    gallery_public = _count(InstituteMediaAsset, InstituteMediaAsset.is_public.is_(True))

    return {
        "courses": courses,
        "courses_published": courses_published,
        "trainers": trainers,
        "trainers_public": trainers_public,
        "blog_posts": blog_posts,
        "blog_published": blog_published,
        "certificates": certificates,
        "social_posts": social_posts,
        "social_drafts": social_drafts,
        "events": events,
        "events_published": events_published,
        "fees_due": fees_due,
        "fees_paid": fees_paid,
        "fees_overdue": fees_overdue,
        "fees_due_cents": fees_due_cents,
        "contact_requests": contact_requests,
        "contact_new": contact_new,
        "students_active": students_active,
        "students_invited": students_invited,
        "live_classes": live_classes,
        "assessments": assessments,
        "batches": batches,
        "enrollments": enrollments,
        "referrals": referrals,
        "referrals_active": referrals_active,
        "locations": locations,
        "media_assets": media_assets,
        "gallery_public": gallery_public,
    }


def register_for_course(db: Session, institute: Institute, body: dict) -> dict:
    """Public course registration: enquiry CRM row + optional fee checkout link."""
    entitlements.assert_module(db, institute, MODULE_REGISTRATION)
    course_id = uuid.UUID(str(body["course_id"]))
    course = db.scalar(select(InstituteCourse).where(
        InstituteCourse.id == course_id, InstituteCourse.institute_id == institute.id,
        InstituteCourse.is_published.is_(True)))
    if course is None:
        raise AppError("NOT_FOUND", "Course not found.", 404)
    name = str(body.get("name") or "")[:120]
    email = str(body.get("email") or "")[:320]
    phone = str(body.get("phone") or "")[:40]
    enquiry = InstituteContactRequest(
        institute_id=institute.id,
        name=name or "Applicant",
        email=email,
        phone=phone,
        subject=f"Course registration: {course.title}"[:200],
        message=str(body.get("note") or body.get("message") or "")[:4000],
        status="new",
    )
    db.add(enquiry)
    db.flush()
    payment = None
    if int(getattr(course, "fee_cents", 0) or 0) > 0 and entitlements.has_module(db, institute, MODULE_FEE_PLANS):
        # Dev/public register without user: store pending fee metadata on enquiry message tag
        from backend.app.services import campus_complete_service
        # Create a placeholder fee only when we can resolve a user by email
        from backend.app.models import User
        user = db.scalar(select(User).where(User.email == email)) if email else None
        if user is not None:
            fee = InstituteStudentFee(
                institute_id=institute.id,
                user_id=user.id,
                course_id=course.id,
                label=f"{course.title} fee"[:160],
                amount_cents=int(course.fee_cents),
                status="due",
            )
            db.add(fee)
            db.flush()
            payment = campus_complete_service.create_fee_payment_link(db, institute, fee)
    return {
        "ok": True,
        "course": course_out(course),
        "enquiry_id": str(enquiry.id),
        "message": "Registration received. Campus staff will confirm your seat."
                   + (" Pay using the link to secure your seat." if payment else ""),
        "payment": payment,
        "applicant": {"name": name, "email": email, "phone": phone},
    }


def list_documents(db: Session, institute: Institute, user_id: uuid.UUID | None = None) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_DOCUMENT_VAULT)
    q = select(InstituteDocument).where(InstituteDocument.institute_id == institute.id)
    if user_id:
        q = q.where(InstituteDocument.user_id == user_id)
    rows = db.scalars(q.order_by(InstituteDocument.created_at.desc()).limit(200)).all()
    return [document_out(r) for r in rows]


def list_parent_links(db: Session, institute: Institute) -> list[dict]:
    entitlements.assert_module(db, institute, MODULE_PARENT_PORTAL)
    rows = db.scalars(select(InstituteParentLink).where(
        InstituteParentLink.institute_id == institute.id,
    ).order_by(InstituteParentLink.created_at.desc()).limit(200)).all()
    return [parent_link_out(r) for r in rows]


def student_my_certificates(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(InstituteCertificate).where(
        InstituteCertificate.user_id == user_id,
        InstituteCertificate.status == "issued",
    ).order_by(InstituteCertificate.issued_at.desc().nullslast())).all()
    return [cert_out(r) for r in rows]


def student_my_fees(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(InstituteStudentFee).where(
        InstituteStudentFee.user_id == user_id,
    ).order_by(InstituteStudentFee.due_at.desc().nullslast())).all()
    return [student_fee_out(r) for r in rows]


def student_my_live_classes(db: Session, user_id: uuid.UUID) -> list[dict]:
    institute = institute_service.managed_institute_for_user(db, user_id)
    if institute is None:
        return []
    if not entitlements.has_module(db, institute, MODULE_LIVE_CLASSES):
        return []
    uid = str(user_id)
    items = []
    for row in db.scalars(
        select(InstituteLiveClass).where(InstituteLiveClass.institute_id == institute.id)
        .order_by(InstituteLiveClass.starts_at.desc().nullslast())
    ).all():
        invitees = getattr(row, "invitee_user_ids", None) or []
        if isinstance(invitees, list) and invitees:
            if uid not in {str(x) for x in invitees}:
                continue
        elif row.batch_id:
            enrolled = db.scalar(select(InstituteBatchEnrollment.id).where(
                InstituteBatchEnrollment.batch_id == row.batch_id,
                InstituteBatchEnrollment.user_id == user_id,
                InstituteBatchEnrollment.status == "active",
            ))
            if not enrolled:
                continue
        elif row.course_id:
            linked = db.scalar(select(InstituteStudentFee.id).where(
                InstituteStudentFee.institute_id == institute.id,
                InstituteStudentFee.course_id == row.course_id,
                InstituteStudentFee.user_id == user_id,
            ))
            if not linked:
                continue
        items.append(live_out(row))
    return items


def student_my_assessments(db: Session, user_id: uuid.UUID) -> list[dict]:
    institute = institute_service.managed_institute_for_user(db, user_id)
    if institute is None:
        return []
    if not entitlements.has_module(db, institute, MODULE_ASSESSMENTS):
        return []
    return list_assessments(db, institute)


def student_modules_payload(db: Session, institute: Institute | None) -> dict:
    return entitlements.entitlements_payload(db, institute)
