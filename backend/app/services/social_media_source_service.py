"""Admin social media source catalogue — Facebook / Instagram / Telegram / LinkedIn."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.core.pagination import PageParams, page_response, paginate
from backend.app.models.social_media_source import SocialMediaSource

PLATFORMS = frozenset({"facebook", "instagram", "telegram", "linkedin"})
SOURCE_KINDS = frozenset({"group", "channel", "page"})
STATUSES = frozenset({"pending", "approved", "rejected"})

_TRAILING_SLASH = re.compile(r"/+$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def normalize_url(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc:
        return ""
    # Drop tracking query/fragment for dedupe; keep path.
    clean = urlunparse(
        (parsed.scheme.lower(), parsed.netloc.lower(), _TRAILING_SLASH.sub("", parsed.path or "") or "/", "", "", "")
    )
    return clean[:1024]


def url_key(url: str) -> str:
    return normalize_url(url).lower()[:512]


def detect_platform(url: str) -> str:
    host = (urlparse(normalize_url(url)).hostname or "").lower()
    if host.endswith("facebook.com") or host.endswith("fb.com") or host.endswith("fb.me"):
        return "facebook"
    if host.endswith("instagram.com"):
        return "instagram"
    if host.endswith("t.me") or host.endswith("telegram.me") or host.endswith("telegram.org"):
        return "telegram"
    if host.endswith("linkedin.com"):
        return "linkedin"
    return ""


def detect_source_kind(platform: str, url: str) -> str:
    path = (urlparse(normalize_url(url)).path or "").lower()
    if platform == "telegram":
        return "channel" if "/c/" in path or path.strip("/") else "channel"
    if platform == "facebook":
        if "/groups/" in path:
            return "group"
        if "/channel/" in path or "/@" in path:
            return "channel"
        return "page"
    if platform == "linkedin":
        if "/groups/" in path:
            return "group"
        if "/company/" in path or "/school/" in path:
            return "page"
        return "group"
    if platform == "instagram":
        return "page"
    return "group"


def validate_platform_url(platform: str, url: str) -> None:
    detected = detect_platform(url)
    if not detected:
        raise AppError(
            "VALIDATION_ERROR",
            "URL must be a Facebook, Instagram, Telegram, or LinkedIn link.",
            422,
        )
    if platform and platform != detected:
        raise AppError(
            "VALIDATION_ERROR",
            f"URL looks like {detected}, but platform was set to {platform}.",
            422,
        )


def source_out(row: SocialMediaSource) -> dict:
    return {
        "id": str(row.id),
        "platform": row.platform,
        "source_kind": row.source_kind,
        "name": row.name,
        "url": row.url,
        "status": row.status,
        "notes": row.notes or "",
        "attestation": bool(row.attestation),
        "rejection_reason": row.rejection_reason or "",
        "created_by_user_id": str(row.created_by_user_id) if row.created_by_user_id else None,
        "approved_by_user_id": str(row.approved_by_user_id) if row.approved_by_user_id else None,
        "approved_at": _iso(row.approved_at),
        "created_at": _iso(row.created_at),
        "updated_at": _iso(row.updated_at),
    }


def counts(db: Session) -> dict:
    rows = db.execute(
        select(SocialMediaSource.status, func.count()).group_by(SocialMediaSource.status)
    ).all()
    by_status = {str(status): int(n) for status, n in rows}
    platform_rows = db.execute(
        select(SocialMediaSource.platform, func.count()).group_by(SocialMediaSource.platform)
    ).all()
    by_platform = {str(platform): int(n) for platform, n in platform_rows}
    total = sum(by_status.values())
    return {
        "all": total,
        "pending": by_status.get("pending", 0),
        "approved": by_status.get("approved", 0),
        "rejected": by_status.get("rejected", 0),
        "by_platform": by_platform,
    }


def list_sources(
    db: Session,
    params: PageParams,
    *,
    q: str = "",
    platform: str = "",
    status: str = "",
) -> dict:
    stmt = select(SocialMediaSource).order_by(SocialMediaSource.created_at.desc())
    if status in STATUSES:
        stmt = stmt.where(SocialMediaSource.status == status)
    if platform in PLATFORMS:
        stmt = stmt.where(SocialMediaSource.platform == platform)
    needle = " ".join((q or "").split()).strip()
    if needle:
        like = f"%{needle}%"
        stmt = stmt.where(
            or_(
                SocialMediaSource.name.ilike(like),
                SocialMediaSource.url.ilike(like),
                SocialMediaSource.notes.ilike(like),
            )
        )
    items, total = paginate(db, stmt, params)
    return {**page_response([source_out(r) for r in items], total, params), "counts": counts(db)}


def get_source(db: Session, source_id: uuid.UUID) -> SocialMediaSource:
    row = db.get(SocialMediaSource, source_id)
    if row is None:
        raise AppError("NOT_FOUND", "Social media source not found.", 404)
    return row


def create_source(
    db: Session,
    *,
    admin_user_id: uuid.UUID | None,
    url: str,
    name: str = "",
    platform: str = "",
    source_kind: str = "",
    notes: str = "",
    attestation: bool = False,
) -> SocialMediaSource:
    if not attestation:
        raise AppError(
            "ATTESTATION_REQUIRED",
            "Confirm this is a public group/channel link you are allowed to use.",
            422,
        )
    clean = normalize_url(url)
    if len(clean) < 12:
        raise AppError("VALIDATION_ERROR", "A valid source URL is required.", 422)
    validate_platform_url(platform, clean)
    resolved_platform = (platform or detect_platform(clean)).lower()
    if resolved_platform not in PLATFORMS:
        raise AppError("VALIDATION_ERROR", "Platform must be facebook, instagram, telegram, or linkedin.", 422)
    kind = (source_kind or detect_source_kind(resolved_platform, clean)).lower()
    if kind not in SOURCE_KINDS:
        raise AppError("VALIDATION_ERROR", "Type must be group, channel, or page.", 422)
    key = url_key(clean)
    existing = db.scalar(select(SocialMediaSource).where(SocialMediaSource.url_key == key))
    if existing is not None:
        raise AppError("CONFLICT", "This source link is already in the catalogue.", 409)
    display = " ".join((name or "").split()).strip()
    if not display:
        path = urlparse(clean).path.strip("/")
        display = path.split("/")[-1].replace("-", " ").replace("_", " ") if path else resolved_platform.title()
        display = display[:255] or resolved_platform.title()
    row = SocialMediaSource(
        platform=resolved_platform,
        source_kind=kind,
        name=display[:255],
        url=clean,
        url_key=key,
        status="pending",
        notes=" ".join((notes or "").split()).strip()[:2000],
        attestation=True,
        created_by_user_id=admin_user_id,
    )
    db.add(row)
    db.flush()
    return row


def update_source(
    db: Session,
    source_id: uuid.UUID,
    *,
    name: str | None = None,
    notes: str | None = None,
    source_kind: str | None = None,
) -> SocialMediaSource:
    row = get_source(db, source_id)
    if name is not None:
        cleaned = " ".join(name.split()).strip()
        if len(cleaned) < 2:
            raise AppError("VALIDATION_ERROR", "Name is required.", 422)
        row.name = cleaned[:255]
    if notes is not None:
        row.notes = " ".join(notes.split()).strip()[:2000]
    if source_kind is not None:
        kind = source_kind.lower().strip()
        if kind not in SOURCE_KINDS:
            raise AppError("VALIDATION_ERROR", "Type must be group, channel, or page.", 422)
        row.source_kind = kind
    db.flush()
    return row


def approve_source(db: Session, source_id: uuid.UUID, *, admin_user_id: uuid.UUID | None) -> SocialMediaSource:
    row = get_source(db, source_id)
    if row.status == "approved":
        return row
    row.status = "approved"
    row.rejection_reason = ""
    row.approved_by_user_id = admin_user_id
    row.approved_at = _now()
    db.flush()
    return row


def reject_source(
    db: Session,
    source_id: uuid.UUID,
    *,
    admin_user_id: uuid.UUID | None,
    reason: str = "",
) -> SocialMediaSource:
    row = get_source(db, source_id)
    row.status = "rejected"
    row.rejection_reason = " ".join((reason or "").split()).strip()[:500]
    row.approved_by_user_id = admin_user_id
    row.approved_at = _now()
    db.flush()
    return row


def delete_source(db: Session, source_id: uuid.UUID) -> None:
    row = get_source(db, source_id)
    db.delete(row)
    db.flush()


def _status_from_job_source(authorization_status: str, enabled: bool) -> str:
    auth = (authorization_status or "").lower()
    if auth in {"approved", "authorized"}:
        return "approved"
    if auth in {"rejected", "suspended", "denied"}:
        return "rejected"
    return "pending"


def sync_from_job_sources(db: Session, *, admin_user_id: uuid.UUID | None = None) -> dict:
    """Import Telegram channels and LinkedIn/Facebook social JobSources into this catalogue."""
    from backend.app.models.discovery import JobSource
    from backend.app.services import job_discovery

    created = 0
    updated = 0
    skipped = 0
    seen_keys: set[str] = set()
    rows = list(db.scalars(select(JobSource)).all())
    for src in rows:
        kind = job_discovery.source_kind(src)
        platform = ""
        source_kind = "group"
        url = (src.authorized_url or "").strip()
        settings = src.settings if isinstance(src.settings, dict) else {}

        if kind == "telegram_channel":
            platform = "telegram"
            source_kind = "channel"
            channel = str(settings.get("channel") or "").strip().lstrip("@")
            if not url and channel:
                url = f"https://t.me/{channel}"
        elif job_discovery.is_social_media_source(src):
            key = (src.key or "").lower()
            name_l = (src.name or "").lower()
            url_l = url.lower()
            if "linkedin" in key or "linkedin" in name_l or "linkedin.com" in url_l:
                platform = "linkedin"
                source_kind = "page" if "/company/" in url_l else "group"
            elif "facebook" in key or "facebook" in name_l or "facebook.com" in url_l or "fb.com" in url_l:
                platform = "facebook"
                source_kind = "group" if "/groups/" in url_l else "page"
            elif "instagram" in key or "instagram" in name_l or "instagram.com" in url_l:
                platform = "instagram"
                source_kind = "page"
            else:
                skipped += 1
                continue
        else:
            skipped += 1
            continue

        clean = normalize_url(url)
        if not clean or detect_platform(clean) != platform:
            # Still accept telegram t.me links we built
            if platform == "telegram" and clean and "t.me" in clean:
                pass
            elif not clean:
                skipped += 1
                continue

        key = url_key(clean)
        if not key:
            skipped += 1
            continue
        if key in seen_keys:
            skipped += 1
            continue
        seen_keys.add(key)
        existing = db.scalar(select(SocialMediaSource).where(SocialMediaSource.url_key == key))
        status = _status_from_job_source(src.authorization_status or "", bool(src.enabled))
        display = (src.name or "").strip() or key
        if existing is None:
            db.add(
                SocialMediaSource(
                    platform=platform,
                    source_kind=source_kind,
                    name=display[:255],
                    url=clean,
                    url_key=key,
                    status=status,
                    notes=f"Imported from job source {src.key}"[:2000],
                    attestation=True,
                    created_by_user_id=admin_user_id,
                    approved_by_user_id=admin_user_id if status == "approved" else None,
                    approved_at=_now() if status == "approved" else None,
                )
            )
            created += 1
        else:
            changed = False
            if display and existing.name != display[:255]:
                existing.name = display[:255]
                changed = True
            # Don't downgrade approved → pending on re-sync
            if status == "approved" and existing.status != "approved":
                existing.status = "approved"
                existing.approved_at = existing.approved_at or _now()
                existing.approved_by_user_id = existing.approved_by_user_id or admin_user_id
                changed = True
            if changed:
                updated += 1
            else:
                skipped += 1
    db.flush()
    return {"created": created, "updated": updated, "skipped": skipped, "counts": counts(db)}
