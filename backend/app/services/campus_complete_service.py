"""Production completions for Campus OS: PDF certs, BYOK pay, WA/SMTP send, RBAC, social adapters, AI site."""

from __future__ import annotations

import hashlib
import io
import logging
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.campus_os import InstituteCertificate, InstituteStudentFee
from backend.app.models.enums import InstituteMemberRole
from backend.app.models.institute import Institute, InstituteMember
from backend.app.models.institute_contact import InstituteContactRequest
from backend.app.services.platform_settings_service import decrypt_secret, encrypt_secret

logger = logging.getLogger("applyxai.campus")

ENQUIRY_STAGES = ("new", "contacted", "qualified", "enrolled", "lost", "read", "archived")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def require_roles(member: InstituteMember, *roles: InstituteMemberRole) -> None:
    """Commerce RBAC + Learning trainer access. Admin always allowed."""
    if member.role == InstituteMemberRole.ADMIN:
        return
    allowed = set(roles) | {InstituteMemberRole.ADMIN}
    if member.role not in allowed:
        raise AppError("FORBIDDEN", "Your campus role cannot perform this action.", 403)


def role_can_manage_learning(member: InstituteMember) -> bool:
    return member.role in (
        InstituteMemberRole.ADMIN,
        InstituteMemberRole.STAFF,
        InstituteMemberRole.TRAINER,
        InstituteMemberRole.EDITOR,
    )


def role_can_manage_billing(member: InstituteMember) -> bool:
    return member.role in (InstituteMemberRole.ADMIN, InstituteMemberRole.ACCOUNTANT)


def role_can_manage_growth(member: InstituteMember) -> bool:
    return member.role in (
        InstituteMemberRole.ADMIN,
        InstituteMemberRole.STAFF,
        InstituteMemberRole.COUNSELOR,
        InstituteMemberRole.EDITOR,
    )


# ---- Certificate PDF + QR ----
def _hex_to_rgb(value: str, fallback: tuple[int, int, int] = (40, 72, 120)) -> tuple[int, int, int]:
    raw = (value or "").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6:
        return fallback
    try:
        return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    except ValueError:
        return fallback


def certificate_image(db: Session, cert: InstituteCertificate):
    """Branded certificate canvas with embedded QR pointing at public verify URL."""
    import qrcode
    from PIL import Image, ImageDraw, ImageFont

    from backend.app.models.campus_os import InstituteCertificateTemplate

    institute = db.get(Institute, cert.institute_id)
    name = institute.name if institute else "Institute"
    template = None
    if cert.template_id:
        template = db.get(InstituteCertificateTemplate, cert.template_id)
    title_line = (getattr(template, "title_line", None) if template else None) or "Certificate of Completion"
    subtitle = (getattr(template, "subtitle", None) if template else None) or name
    body_html = (getattr(template, "body_html", None) if template else None) or ""
    accent = _hex_to_rgb(getattr(template, "accent_color", None) if template else "#284878")
    show_qr = bool(getattr(template, "show_qr", True)) if template else True
    show_verify = bool(getattr(template, "show_verify_url", True)) if template else True
    signatory = (getattr(template, "signatory_name", None) if template else None) or ""
    signatory_title = (getattr(template, "signatory_title", None) if template else None) or ""
    signatory2 = (getattr(template, "secondary_signatory_name", None) if template else None) or ""
    signatory2_title = (getattr(template, "secondary_signatory_title", None) if template else None) or ""
    footer = (getattr(template, "footer_text", None) if template else None) or ""

    verify_base = (getattr(settings, "FRONTEND_URL", None) or "http://127.0.0.1:5173").rstrip("/")
    verify_url = f"{verify_base}/verify/{cert.public_code}"

    replacements = {
        "{student_name}": cert.student_name or "Student",
        "{course_title}": cert.course_title or "Course",
        "{institute_name}": name,
        "{certificate_number}": getattr(cert, "certificate_number", "") or cert.public_code,
        "{grade}": getattr(cert, "grade", "") or "",
        "{score_percent}": str(getattr(cert, "score_percent", "") or ""),
        "{batch_name}": getattr(cert, "batch_name", "") or "",
        "{trainer_name}": getattr(cert, "trainer_name", "") or "",
        "{duration}": getattr(cert, "duration_text", "") or "",
        "{skills}": getattr(cert, "skills_text", "") or "",
    }
    body_text = body_html
    for key, val in replacements.items():
        body_text = body_text.replace(key, val)
    # Strip simple tags for canvas text
    import re
    body_text = re.sub(r"<[^>]+>", " ", body_text)
    body_text = re.sub(r"\s+", " ", body_text).strip()

    W, H = 1200, 850
    img = Image.new("RGB", (W, H), (252, 250, 245))
    draw = ImageDraw.Draw(img)
    try:
        font_title = ImageFont.truetype("arial.ttf", 48)
        font_body = ImageFont.truetype("arial.ttf", 28)
        font_small = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = font_title
        font_small = font_title

    draw.rectangle([30, 30, W - 30, H - 30], outline=accent, width=4)
    draw.rectangle([46, 46, W - 46, H - 46], outline=accent, width=1)
    draw.text((W // 2, 90), title_line[:80], fill=accent, font=font_title, anchor="mt")
    draw.text((W // 2, 160), subtitle[:90] or name, fill=(60, 60, 60), font=font_body, anchor="mt")
    draw.text((W // 2, 250), "This certifies that", fill=(80, 80, 80), font=font_small, anchor="mt")
    draw.text((W // 2, 310), cert.student_name or "Student", fill=(10, 10, 10), font=font_title, anchor="mt")
    draw.text((W // 2, 390), "has completed", fill=(80, 80, 80), font=font_small, anchor="mt")
    draw.text((W // 2, 440), cert.course_title or "Course", fill=accent, font=font_body, anchor="mt")

    meta_bits = []
    if getattr(cert, "grade", None):
        meta_bits.append(f"Grade: {cert.grade}")
    if getattr(cert, "score_percent", None):
        meta_bits.append(f"Score: {cert.score_percent}%")
    if getattr(cert, "batch_name", None):
        meta_bits.append(f"Batch: {cert.batch_name}")
    if getattr(cert, "duration_text", None):
        meta_bits.append(cert.duration_text)
    if meta_bits:
        draw.text((W // 2, 500), " · ".join(meta_bits)[:110], fill=(70, 70, 70), font=font_small, anchor="mt")

    if body_text and body_text.lower() not in ("this certifies that",):
        draw.text((W // 2, 540), body_text[:140], fill=(70, 70, 70), font=font_small, anchor="mt")

    issued = cert.issued_at.strftime("%d %b %Y") if cert.issued_at else ""
    cert_no = getattr(cert, "certificate_number", "") or cert.public_code
    draw.text((W // 2, 590), f"Issued {issued}  ·  {cert_no}", fill=(100, 100, 100), font=font_small, anchor="mt")
    if show_verify:
        draw.text((W // 2, 625), f"Verify: {verify_url}", fill=(90, 90, 90), font=font_small, anchor="mt")

    if signatory:
        draw.text((220, 720), signatory[:40], fill=(20, 20, 20), font=font_small, anchor="mt")
        if signatory_title:
            draw.text((220, 745), signatory_title[:40], fill=(90, 90, 90), font=font_small, anchor="mt")
    if signatory2:
        draw.text((W - 220, 720), signatory2[:40], fill=(20, 20, 20), font=font_small, anchor="mt")
        if signatory2_title:
            draw.text((W - 220, 745), signatory2_title[:40], fill=(90, 90, 90), font=font_small, anchor="mt")
    if footer:
        draw.text((W // 2, H - 55), footer[:100], fill=(110, 110, 110), font=font_small, anchor="mt")

    if show_qr:
        qr = qrcode.QRCode(version=1, box_size=4, border=1)
        qr.add_data(verify_url)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        img.paste(qr_img.resize((120, 120)), (W - 190, H - 190))

    return img


def certificate_png_bytes(db: Session, cert: InstituteCertificate) -> bytes:
    """PNG export of the branded certificate image."""
    img = certificate_image(db, cert)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def certificate_pdf_bytes(db: Session, cert: InstituteCertificate) -> bytes:
    """Branded certificate PDF with embedded QR pointing at public verify URL."""
    return _images_to_pdf([certificate_image(db, cert)])


def _images_to_pdf(images: list) -> bytes:
    """Single-page PDF with one embedded JPEG (no reportlab)."""
    im = images[0]
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="JPEG", quality=92)
    jpeg = buf.getvalue()
    w, h = 612, 433

    # Object graph: 1=catalog, 2=pages, 3=page, 4=content, 5=image
    content = f"q {w} 0 0 {h} 0 0 cm /Im1 Do Q\n".encode()
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] "
            f"/Resources << /XObject << /Im1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n"
        ).encode(),
        b"4 0 obj\n<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"endstream\nendobj\n",
        (
            b"5 0 obj\n<< /Type /XObject /Subtype /Image /Width 1200 /Height 850 "
            b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length "
            + str(len(jpeg)).encode()
            + b" >>\nstream\n"
            + jpeg
            + b"\nendstream\nendobj\n"
        ),
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(out.tell())
        out.write(obj)
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n".encode())
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objs) + 1))
    out.write(b"startxref\n%d\n%%%%EOF\n" % xref)
    return out.getvalue()


def store_certificate_pdf(db: Session, cert: InstituteCertificate) -> str:
    """Write PDF under storage and return relative API path."""
    data = certificate_pdf_bytes(db, cert)
    root = Path(settings.STORAGE_DIR if hasattr(settings, "STORAGE_DIR") else "storage")
    folder = root / "certificates" / str(cert.institute_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{cert.public_code}.pdf"
    path.write_bytes(data)
    cert.content_hash = hashlib.sha256(data).hexdigest()
    db.flush()
    return str(path)


# ---- BYOK payments ----
def resolve_institute_payment_provider(db: Session, institute: Institute):
    """Campus BYOK Razorpay when enabled; else platform provider."""
    from backend.app.services.payments import get_payment_provider
    from backend.app.services.payments.razorpay import RazorpayProvider

    pay = dict((institute.settings or {}).get("payments") or {})
    if pay.get("enabled") and pay.get("key_id") and pay.get("key_secret_encrypted"):
        secret = decrypt_secret(str(pay["key_secret_encrypted"]))
        webhook = decrypt_secret(str(pay.get("webhook_secret_encrypted") or "")) if pay.get("webhook_secret_encrypted") else ""
        return RazorpayProvider(str(pay["key_id"]), secret, webhook)
    return get_payment_provider(db)


def create_fee_payment_link(db: Session, institute: Institute, fee: InstituteStudentFee) -> dict:
    from backend.app.models import User

    provider = resolve_institute_payment_provider(db, institute)
    user = db.get(User, fee.user_id)
    if user is not None:
        customer_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email
        customer_email = user.email or "student@example.com"
    else:
        customer_name, customer_email = "Student", "student@example.com"
    if getattr(provider, "name", "") == "null" or not hasattr(provider, "create_payment_link"):
        token = secrets.token_urlsafe(12)
        fee.provider_payment_id = f"dev-{token}"
        db.flush()
        return {
            "payment_url": f"/app/campus-fees?pay={fee.id}",
            "provider": getattr(provider, "name", "null"),
            "dev": True,
            "provider_payment_id": fee.provider_payment_id,
        }
    link = provider.create_payment_link(
        amount_cents=fee.amount_cents,
        currency=fee.currency or "INR",
        description=fee.label or "Course fee",
        customer_name=str(customer_name)[:80],
        customer_email=str(customer_email)[:320],
        order_id=str(fee.id),
        purpose="campus_course_fee",
    )
    fee.provider_payment_id = str(getattr(link, "id", "") or "")[:128]
    db.flush()
    return {
        "payment_url": getattr(link, "url", None) or "",
        "provider": getattr(provider, "name", "razorpay"),
        "provider_payment_id": fee.provider_payment_id,
    }


def handle_institute_payment_webhook(
    db: Session, institute: Institute, token: str, headers: dict, body: bytes,
) -> dict:
    pay = dict((institute.settings or {}).get("payments") or {})
    if not pay.get("enabled") or token != pay.get("webhook_path_token"):
        raise AppError("NOT_FOUND", "Not found", 404)
    provider = resolve_institute_payment_provider(db, institute)
    event = provider.parse_webhook(headers, body)
    fee = None
    if event.order_id:
        try:
            fee = db.get(InstituteStudentFee, uuid.UUID(str(event.order_id)))
        except (ValueError, TypeError):
            fee = None
    if fee is None and event.payment_link_id:
        fee = db.scalar(select(InstituteStudentFee).where(
            InstituteStudentFee.institute_id == institute.id,
            InstituteStudentFee.provider_payment_id == str(event.payment_link_id),
        ))
    if fee is not None and fee.institute_id == institute.id:
        etype = (event.type or "").lower()
        if "paid" in etype or "captured" in etype or event.payment is not None:
            fee.status = "paid"
            fee.paid_at = _now()
            db.flush()
            return {"ok": True, "fee_id": str(fee.id)}
    return {"ok": True, "ignored": True}


# ---- WhatsApp Cloud send ----
def send_whatsapp_template(
    institute: Institute, *, to_phone: str, template_name: str, body_params: list[str] | None = None,
) -> dict:
    wa = dict((institute.settings or {}).get("whatsapp_cloud") or {})
    if not wa.get("enabled") or not wa.get("access_token_encrypted") or not wa.get("phone_number_id"):
        raise AppError("WA_NOT_CONFIGURED", "Connect Official WhatsApp Cloud API in campus settings.", 422)
    token = decrypt_secret(str(wa["access_token_encrypted"]))
    phone_id = str(wa["phone_number_id"])
    components = []
    if body_params:
        components.append({
            "type": "body",
            "parameters": [{"type": "text", "text": str(p)[:1024]} for p in body_params],
        })
    payload = {
        "messaging_product": "whatsapp",
        "to": "".join(ch for ch in to_phone if ch.isdigit() or ch == "+").lstrip("+"),
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": str(wa.get("language_code") or "en")},
            "components": components,
        },
    }
    url = f"https://graph.facebook.com/v19.0/{phone_id}/messages"
    try:
        resp = httpx.post(url, json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    except httpx.HTTPError as exc:
        raise AppError("WA_UNAVAILABLE", "WhatsApp Cloud API unreachable.", 502) from exc
    if resp.status_code >= 400:
        logger.warning("WA send failed %s: %s", resp.status_code, resp.text[:300])
        raise AppError("WA_REJECTED", "WhatsApp rejected the message. Check template name and phone.", 502)
    return resp.json()


def send_fee_reminder_email(db: Session, institute: Institute, fee: InstituteStudentFee) -> bool:
    from backend.app.models import User
    from backend.app.services.email_service import Email, get_email_sender, institute_smtp

    user = db.get(User, fee.user_id)
    if user is None or not user.email:
        return False
    smtp = institute_smtp(institute)
    mailer = get_email_sender(db)
    subject = f"Fee reminder: {fee.label or 'Payment due'}"
    due = fee.due_at.strftime("%d %b %Y") if fee.due_at else "soon"
    body = (
        f"Hello,\n\nThis is a reminder from {institute.name}.\n"
        f"Amount due: {fee.amount_cents / 100:.2f} {fee.currency}\n"
        f"Due date: {due}\n\nPlease pay at your earliest convenience.\n"
    )
    try:
        mailer.send(Email(to=user.email, subject=subject, text=body), smtp=smtp if smtp else None)
        return True
    except Exception:
        logger.exception("Fee reminder email failed for fee %s", fee.id)
        return False


# ---- Social network adapters ----
def _social_apps(institute: Institute) -> dict:
    raw = (institute.settings or {}).get("social_apps")
    return dict(raw) if isinstance(raw, dict) else {}


def _sandbox_social(institute: Institute) -> bool:
    return bool((institute.settings or {}).get("social_sandbox"))


def social_oauth_start(db: Session, institute: Institute, network: str, actor_id) -> dict:
    """Begin OAuth for a network using institute BYOK app credentials."""
    network = str(network or "").strip().lower()
    apps = _social_apps(institute)
    cfg = dict(apps.get(network) or {})
    client_id = str(cfg.get("client_id") or "").strip()
    redirect_uri = str(cfg.get("redirect_uri") or "").strip()
    if not client_id or not redirect_uri:
        raise AppError(
            "SOCIAL_APP_REQUIRED",
            f"Add {network} client id and redirect URI under Settings → Social (social_apps).",
            422,
        )
    state = secrets.token_urlsafe(24)
    settings = dict(institute.settings or {})
    oauth_pending = dict(settings.get("social_oauth_pending") or {})
    oauth_pending[network] = {"state": state, "actor_id": str(actor_id)}
    settings["social_oauth_pending"] = oauth_pending
    institute.settings = settings
    db.flush()
    scopes = {
        "linkedin": "w_member_social openid profile",
        "facebook": "pages_manage_posts,pages_read_engagement,pages_show_list",
        "instagram": "instagram_basic,instagram_content_publish,pages_show_list",
        "x": "tweet.read tweet.write users.read offline.access",
        "youtube": "https://www.googleapis.com/auth/youtube.upload",
        "google_business": "https://www.googleapis.com/auth/business.manage",
        "pinterest": "boards:read,pins:write",
        "threads": "threads_basic,threads_content_publish",
    }.get(network, "")
    auth_urls = {
        "linkedin": f"https://www.linkedin.com/oauth/v2/authorization?response_type=code&client_id={client_id}&redirect_uri={redirect_uri}&state={state}&scope={scopes.replace(' ', '%20')}",
        "facebook": f"https://www.facebook.com/v19.0/dialog/oauth?client_id={client_id}&redirect_uri={redirect_uri}&state={state}&scope={scopes}",
        "instagram": f"https://www.facebook.com/v19.0/dialog/oauth?client_id={client_id}&redirect_uri={redirect_uri}&state={state}&scope={scopes}",
        "x": f"https://twitter.com/i/oauth2/authorize?response_type=code&client_id={client_id}&redirect_uri={redirect_uri}&scope={scopes.replace(' ', '%20')}&state={state}&code_challenge=challenge&code_challenge_method=plain",
        "youtube": f"https://accounts.google.com/o/oauth2/v2/auth?client_id={client_id}&redirect_uri={redirect_uri}&response_type=code&scope={scopes}&access_type=offline&state={state}&prompt=consent",
        "google_business": f"https://accounts.google.com/o/oauth2/v2/auth?client_id={client_id}&redirect_uri={redirect_uri}&response_type=code&scope={scopes}&access_type=offline&state={state}&prompt=consent",
        "pinterest": f"https://www.pinterest.com/oauth/?client_id={client_id}&redirect_uri={redirect_uri}&response_type=code&scope={scopes}&state={state}",
        "threads": f"https://threads.net/oauth/authorize?client_id={client_id}&redirect_uri={redirect_uri}&scope={scopes}&response_type=code&state={state}",
        "telegram": "",
        "whatsapp": "",
        "snapchat": f"https://accounts.snapchat.com/login/oauth2/authorize?client_id={client_id}&redirect_uri={redirect_uri}&response_type=code&scope=snapchat-marketing-api&state={state}",
        "sharechat": "",
    }
    url = auth_urls.get(network) or ""
    if not url:
        # Token-paste networks (WhatsApp Cloud, Telegram bot, ShareChat partner keys)
        return {
            "network": network,
            "mode": "token",
            "authorize_url": "",
            "message": "Paste API token under Connect (OAuth browser flow is not used for this network).",
            "state": state,
        }
    return {"network": network, "mode": "oauth", "authorize_url": url, "state": state}


def social_oauth_callback(
    db: Session, institute: Institute, network: str, *, code: str, state: str, actor_id,
) -> dict:
    from backend.app.services import campus_os_service as campus

    network = str(network or "").strip().lower()
    settings = dict(institute.settings or {})
    pending = dict(settings.get("social_oauth_pending") or {})
    expected = dict(pending.get(network) or {})
    if not state or state != expected.get("state"):
        raise AppError("OAUTH_STATE", "OAuth state mismatch. Start connect again.", 400)
    apps = _social_apps(institute)
    cfg = dict(apps.get(network) or {})
    client_id = str(cfg.get("client_id") or "").strip()
    client_secret = str(cfg.get("client_secret") or "").strip()
    if cfg.get("client_secret_encrypted"):
        client_secret = decrypt_secret(str(cfg["client_secret_encrypted"])) or client_secret
    redirect_uri = str(cfg.get("redirect_uri") or "").strip()
    if not code:
        raise AppError("OAUTH_CODE", "Missing authorization code.", 400)
    token = ""
    refresh = ""
    external_id = ""
    try:
        if network in ("facebook", "instagram"):
            resp = httpx.get(
                "https://graph.facebook.com/v19.0/oauth/access_token",
                params={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "code": code,
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
        elif network == "linkedin":
            resp = httpx.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
            refresh = str(data.get("refresh_token") or "")
        elif network in ("youtube", "google_business"):
            resp = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
            refresh = str(data.get("refresh_token") or "")
        elif network == "x":
            resp = httpx.post(
                "https://api.twitter.com/2/oauth2/token",
                data={
                    "code": code,
                    "grant_type": "authorization_code",
                    "client_id": client_id,
                    "redirect_uri": redirect_uri,
                    "code_verifier": "challenge",
                },
                auth=(client_id, client_secret) if client_secret else None,
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
            refresh = str(data.get("refresh_token") or "")
        elif network == "pinterest":
            resp = httpx.post(
                "https://api.pinterest.com/v5/oauth/token",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
                auth=(client_id, client_secret),
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
            refresh = str(data.get("refresh_token") or "")
        elif network == "threads":
            resp = httpx.post(
                "https://graph.threads.net/oauth/access_token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                    "code": code,
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
            external_id = str(data.get("user_id") or "")
        elif network == "snapchat":
            resp = httpx.post(
                "https://accounts.snapchat.com/login/oauth2/access_token",
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": redirect_uri,
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json() or {}
            token = str(data.get("access_token") or "")
            refresh = str(data.get("refresh_token") or "")
        else:
            raise AppError("OAUTH_UNSUPPORTED", f"OAuth callback is not configured for {network}.", 422)
    except AppError:
        raise
    except httpx.HTTPError as exc:
        raise AppError("OAUTH_FAILED", f"{network} token exchange failed.", 502) from exc
    if not token:
        raise AppError("OAUTH_FAILED", "No access token returned.", 502)
    pending.pop(network, None)
    settings["social_oauth_pending"] = pending
    institute.settings = settings
    result = campus.connect_social_account(db, institute, actor_id, {
        "network": network,
        "access_token": token,
        "refresh_token": refresh,
        "external_id": external_id,
        "account_name": f"{institute.name} · {network}",
    })
    return result


def publish_to_network(account, text: str, *, institute: Institute | None = None) -> tuple[str, bool]:
    """Publish using stored token.

    Returns ``(external_post_id, simulated)``. ``simulated=True`` only when
    institute ``social_sandbox`` is on. Missing tokens or API failures raise.
    """
    token = decrypt_secret(account.token_ciphertext) if account.token_ciphertext else ""
    network = (account.network or "").lower()
    sandbox = _sandbox_social(institute) if institute is not None else False
    if not token:
        if sandbox:
            return f"sandbox-{network}-{secrets.token_hex(6)}", True
        raise AppError("SOCIAL_TOKEN", f"Connect {network} with a live access token before publishing.", 422)
    try:
        if network in ("facebook", "instagram"):
            page_id = account.external_id or "me"
            url = f"https://graph.facebook.com/v19.0/{page_id}/feed"
            resp = httpx.post(url, data={"message": text, "access_token": token}, timeout=30)
            if resp.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", f"{network} rejected the post.", 502)
            return str((resp.json() or {}).get("id") or secrets.token_hex(6)), False
        if network == "linkedin":
            author = account.external_id or ""
            if not author:
                raise AppError("SOCIAL_CONFIG", "LinkedIn needs a person/org URN in external_id.", 422)
            payload = {
                "author": author,
                "lifecycleState": "PUBLISHED",
                "specificContent": {
                    "com.linkedin.ugc.ShareContent": {
                        "shareCommentary": {"text": text},
                        "shareMediaCategory": "NONE",
                    }
                },
                "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
            }
            resp = httpx.post(
                "https://api.linkedin.com/v2/ugcPosts",
                json=payload,
                headers={"Authorization": f"Bearer {token}", "X-Restli-Protocol-Version": "2.0.0"},
                timeout=30,
            )
            if resp.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "LinkedIn rejected the post.", 502)
            return resp.headers.get("x-restli-id") or secrets.token_hex(6), False
        if network == "x":
            resp = httpx.post(
                "https://api.twitter.com/2/tweets",
                json={"text": text[:280]},
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
            if resp.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "X rejected the post.", 502)
            return str(((resp.json() or {}).get("data") or {}).get("id") or secrets.token_hex(6)), False
        if network == "threads":
            user_id = account.external_id or "me"
            create = httpx.post(
                f"https://graph.threads.net/v1.0/{user_id}/threads",
                data={"media_type": "TEXT", "text": text, "access_token": token},
                timeout=30,
            )
            if create.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "Threads rejected the draft.", 502)
            creation_id = str((create.json() or {}).get("id") or "")
            pub = httpx.post(
                f"https://graph.threads.net/v1.0/{user_id}/threads_publish",
                data={"creation_id": creation_id, "access_token": token},
                timeout=30,
            )
            if pub.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "Threads publish failed.", 502)
            return str((pub.json() or {}).get("id") or creation_id or secrets.token_hex(6)), False
        if network == "telegram":
            chat_id = account.external_id or ""
            if not chat_id:
                raise AppError("SOCIAL_CONFIG", "Telegram needs chat_id in external_id.", 422)
            resp = httpx.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": text},
                timeout=30,
            )
            if resp.status_code >= 400 or not (resp.json() or {}).get("ok"):
                raise AppError("SOCIAL_REJECTED", "Telegram rejected the message.", 502)
            return str(((resp.json() or {}).get("result") or {}).get("message_id") or secrets.token_hex(6)), False
        if network == "whatsapp":
            phone_id = account.external_id or ""
            if not phone_id:
                raise AppError("SOCIAL_CONFIG", "WhatsApp needs phone number id in external_id.", 422)
            resp = httpx.post(
                f"https://graph.facebook.com/v19.0/{phone_id}/messages",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "messaging_product": "whatsapp",
                    "to": str(getattr(account, "account_name", "") or ""),
                    "type": "text",
                    "text": {"body": text[:4096]},
                },
                timeout=30,
            )
            if resp.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "WhatsApp Cloud API rejected the message.", 502)
            return str((((resp.json() or {}).get("messages") or [{}])[0]).get("id") or secrets.token_hex(6)), False
        if network == "pinterest":
            board_id = account.external_id or ""
            if not board_id:
                raise AppError("SOCIAL_CONFIG", "Pinterest needs board_id in external_id.", 422)
            resp = httpx.post(
                "https://api.pinterest.com/v5/pins",
                headers={"Authorization": f"Bearer {token}"},
                json={"board_id": board_id, "title": text[:100], "description": text[:500]},
                timeout=30,
            )
            if resp.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "Pinterest rejected the pin.", 502)
            return str((resp.json() or {}).get("id") or secrets.token_hex(6)), False
        if network == "youtube":
            # Description-only community-style note via Data API is limited; require sandbox or raise.
            if sandbox:
                return f"sandbox-youtube-{secrets.token_hex(6)}", True
            raise AppError(
                "SOCIAL_CONFIG",
                "YouTube text posts require a video upload workflow. Enable social_sandbox for dry-run or attach media.",
                422,
            )
        if network == "google_business":
            location = account.external_id or ""
            if not location:
                raise AppError("SOCIAL_CONFIG", "Google Business needs location name in external_id.", 422)
            resp = httpx.post(
                f"https://mybusiness.googleapis.com/v4/{location}/localPosts",
                headers={"Authorization": f"Bearer {token}"},
                json={"languageCode": "en", "summary": text[:1500], "topicType": "STANDARD"},
                timeout=30,
            )
            if resp.status_code >= 400:
                raise AppError("SOCIAL_REJECTED", "Google Business rejected the post.", 502)
            return str((resp.json() or {}).get("name") or secrets.token_hex(6)), False
        if network == "snapchat":
            if sandbox:
                return f"sandbox-snapchat-{secrets.token_hex(6)}", True
            raise AppError(
                "SOCIAL_CONFIG",
                "Snapchat Marketing API creatives need ad-account setup. Use social_sandbox for dry-run.",
                422,
            )
        if network == "sharechat":
            raise AppError(
                "PROVIDER_UNSUPPORTED",
                "ShareChat has no public organic publish API for campus apps. Use another network.",
                422,
            )
    except AppError:
        raise
    except httpx.HTTPError as exc:
        raise AppError("SOCIAL_UNAVAILABLE", f"{network} API unreachable.", 502) from exc
    if sandbox:
        return f"sandbox-{network}-{secrets.token_hex(6)}", True
    raise AppError("SOCIAL_UNSUPPORTED", f"No live publisher for {network}.", 422)


# ---- Zoom meeting create ----
def create_zoom_meeting(institute: Institute, *, topic: str, start_iso: str | None = None) -> dict:
    zoom = dict((institute.settings or {}).get("zoom") or {})
    if not zoom.get("enabled") or not zoom.get("client_secret_encrypted"):
        raise AppError("ZOOM_NOT_CONFIGURED", "Save Zoom credentials under Live classes settings.", 422)
    # Server-to-server OAuth
    account_id = str(zoom.get("account_id") or "")
    client_id = str(zoom.get("client_id") or "")
    client_secret = decrypt_secret(str(zoom["client_secret_encrypted"]))
    try:
        token_resp = httpx.post(
            f"https://zoom.us/oauth/token?grant_type=account_credentials&account_id={account_id}",
            auth=(client_id, client_secret),
            timeout=30,
        )
        token_resp.raise_for_status()
        access = token_resp.json().get("access_token")
        body = {"topic": topic[:200] or "Live class", "type": 2 if start_iso else 1}
        if start_iso:
            body["start_time"] = start_iso
            body["timezone"] = "UTC"
        meet = httpx.post(
            "https://api.zoom.us/v2/users/me/meetings",
            json=body,
            headers={"Authorization": f"Bearer {access}"},
            timeout=30,
        )
        meet.raise_for_status()
        data = meet.json()
        return {
            "join_url": data.get("join_url") or "",
            "zoom_meeting_id": str(data.get("id") or ""),
            "start_url": data.get("start_url") or "",
        }
    except httpx.HTTPError as exc:
        logger.warning("Zoom create failed: %s", exc)
        raise AppError("ZOOM_FAILED", "Could not create Zoom meeting. Check credentials.", 502) from exc


# ---- AI site transform ----
_AI_SITE_FIELDS = ("site_seo_title", "site_headline", "site_tagline", "frontend_theme")
_AI_SITE_THEMES = frozenset({"ocean", "forest", "sunset", "slate", "ink"})
_AI_SITE_HISTORY_MAX = 20


def _ai_site_current(settings_dict: dict, institute: Institute) -> dict:
    return {
        "site_seo_title": str(settings_dict.get("site_seo_title") or f"{institute.name} — Training & Careers")[:200],
        "site_headline": str(settings_dict.get("site_headline") or institute.name)[:200],
        "site_tagline": str(settings_dict.get("site_tagline") or "")[:300],
        "frontend_theme": str(settings_dict.get("frontend_theme") or "ocean")[:32],
    }


def _ai_site_history(settings_dict: dict) -> list[dict]:
    raw = settings_dict.get("ai_site_history")
    if not isinstance(raw, list):
        return []
    out: list[dict] = []
    for item in raw:
        if isinstance(item, dict) and item.get("id"):
            out.append(item)
    return out


def ai_site_status(institute: Institute) -> dict:
    settings_dict = dict(institute.settings or {})
    return {
        "current": _ai_site_current(settings_dict, institute),
        "history": _ai_site_history(settings_dict),
    }


def _normalize_ai_site_fields(raw: dict | None, fallback: dict) -> dict:
    data = dict(fallback)
    if isinstance(raw, dict):
        for key in _AI_SITE_FIELDS:
            if key in raw and raw[key] is not None:
                data[key] = str(raw[key])[:500]
    theme = str(data.get("frontend_theme") or "ocean").strip().lower()
    data["frontend_theme"] = theme if theme in _AI_SITE_THEMES else "ocean"
    data["site_seo_title"] = str(data.get("site_seo_title") or "")[:200]
    data["site_headline"] = str(data.get("site_headline") or "")[:200]
    data["site_tagline"] = str(data.get("site_tagline") or "")[:300]
    return data


def _append_ai_site_history(settings_dict: dict, *, brief: str, applied: dict, source: str) -> list[dict]:
    history = _ai_site_history(settings_dict)
    entry = {
        "id": str(uuid.uuid4()),
        "brief": (brief or "")[:500],
        "applied": dict(applied),
        "source": source,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    history = [entry, *history][:_AI_SITE_HISTORY_MAX]
    settings_dict["ai_site_history"] = history
    return history


def ai_generate_site_copy(db: Session, institute: Institute, brief: str, *, tone: str = "") -> dict:
    from backend.app.services import ai_service
    from backend.app.services import campus_os_service as campus

    settings_dict = dict(institute.settings or {})
    fallback = _ai_site_current(settings_dict, institute)
    if not (brief or "").strip():
        raise AppError("VALIDATION", "Brief is required.", 422)
    campus.consume_ai_generation(db, institute)
    cfg = campus.require_institute_ai_cfg(institute)
    tone_line = f"Tone: {tone}." if (tone or "").strip() else ""
    system = (
        "Return JSON keys site_seo_title, site_headline, site_tagline, frontend_theme "
        "(one of ocean, forest, sunset, slate, ink) for a training institute website. "
        "Headline should be short and punchy; tagline one sentence; SEO title under 60 chars."
    )
    model = (cfg.models or {}).get("fast") or "gpt-4o-mini"
    raw = ai_service.complete_json_messages(
        cfg, model=model,
        messages=[
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": f"Institute: {institute.name}\n{tone_line}\nBrief: {brief}",
            },
        ],
    )
    draft = _normalize_ai_site_fields(raw if isinstance(raw, dict) else {}, fallback)
    return {"draft": draft, "ai": True, "current": fallback}


def ai_apply_site_copy(db: Session, institute: Institute, body: dict) -> dict:
    settings_dict = dict(institute.settings or {})
    fallback = _ai_site_current(settings_dict, institute)
    applied = _normalize_ai_site_fields(body.get("fields") if isinstance(body.get("fields"), dict) else body, fallback)
    brief = str(body.get("brief") or "")[:500]
    source = str(body.get("source") or "manual")[:32]
    for key, value in applied.items():
        settings_dict[key] = value
    history = _append_ai_site_history(settings_dict, brief=brief, applied=applied, source=source)
    institute.settings = settings_dict
    db.flush()
    return {"applied": applied, "current": applied, "history": history, "ai": source == "ai"}


def ai_restore_site_history(db: Session, institute: Institute, history_id: str) -> dict:
    settings_dict = dict(institute.settings or {})
    history = _ai_site_history(settings_dict)
    entry = next((h for h in history if str(h.get("id")) == str(history_id)), None)
    if entry is None:
        raise AppError("NOT_FOUND", "History entry not found.", 404)
    applied = _normalize_ai_site_fields(entry.get("applied") if isinstance(entry.get("applied"), dict) else {}, _ai_site_current(settings_dict, institute))
    for key, value in applied.items():
        settings_dict[key] = value
    history = _append_ai_site_history(
        settings_dict,
        brief=str(entry.get("brief") or "Restored version"),
        applied=applied,
        source="restore",
    )
    institute.settings = settings_dict
    db.flush()
    return {"applied": applied, "current": applied, "history": history, "ai": False}


def ai_restyle_site(db: Session, institute: Institute, brief: str, *, tone: str = "", apply: bool = True) -> dict:
    """Generate campus homepage copy; optionally apply and store history."""
    generated = ai_generate_site_copy(db, institute, brief, tone=tone)
    if not apply:
        return {**generated, "applied": None, "history": _ai_site_history(dict(institute.settings or {}))}
    return ai_apply_site_copy(
        db,
        institute,
        {"fields": generated["draft"], "brief": brief, "source": "ai"},
    )


# ---- Enquiry CRM ----
def set_enquiry_stage(db: Session, institute: Institute, request_id: uuid.UUID, stage: str) -> dict:
    stage = (stage or "").strip().lower()
    if stage not in ENQUIRY_STAGES:
        raise AppError("INVALID_STAGE", f"Use one of: {', '.join(ENQUIRY_STAGES)}", 422)
    row = db.scalar(select(InstituteContactRequest).where(
        InstituteContactRequest.id == request_id,
        InstituteContactRequest.institute_id == institute.id,
    ))
    if row is None:
        raise AppError("NOT_FOUND", "Enquiry not found.", 404)
    row.status = stage
    # Persist CRM fields on a JSON-friendly note via subject prefix when needed
    db.flush()
    return {
        "id": str(row.id), "status": row.status, "name": row.name, "email": row.email,
        "subject": row.subject, "message": row.message,
    }


def list_enquiries_by_stage(db: Session, institute: Institute) -> dict:
    rows = db.scalars(select(InstituteContactRequest).where(
        InstituteContactRequest.institute_id == institute.id,
    ).order_by(InstituteContactRequest.created_at.desc()).limit(200)).all()
    by_stage: dict[str, list] = {s: [] for s in ENQUIRY_STAGES}
    for r in rows:
        stage = r.status if r.status in by_stage else "new"
        by_stage[stage].append({
            "id": str(r.id), "name": r.name, "email": r.email, "subject": r.subject,
            "status": r.status, "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return {"stages": ENQUIRY_STAGES, "items": by_stage}
