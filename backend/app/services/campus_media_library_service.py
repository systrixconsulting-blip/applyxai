"""Institute media library (gallery assets)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.campus_os import InstituteMediaAsset
from backend.app.models.institute import Institute
from backend.app.services import campus_entitlements_service as entitlements
from backend.app.services import campus_media_service


def media_out(row: InstituteMediaAsset) -> dict:
    return {
        "id": str(row.id),
        "kind": row.kind,
        "url": row.url,
        "title": row.title,
        "alt": row.alt,
        "sort_order": int(row.sort_order or 0),
        "is_public": bool(row.is_public),
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def list_media(db: Session, institute: Institute, *, public_only: bool = False) -> list[dict]:
    stmt = select(InstituteMediaAsset).where(InstituteMediaAsset.institute_id == institute.id)
    if public_only:
        stmt = stmt.where(InstituteMediaAsset.is_public.is_(True))
    rows = db.scalars(stmt.order_by(InstituteMediaAsset.sort_order.asc(), InstituteMediaAsset.created_at.desc())).all()
    return [media_out(r) for r in rows]


async def create_from_upload(db: Session, institute: Institute, user_id: uuid.UUID, upload, kind: str) -> dict:
    used_mb = campus_media_service.storage_used_mb(institute.id)
    entitlements.assert_cap(db, institute, "storage_mb_max", used_mb)
    saved = await campus_media_service.save_upload(institute.id, upload, kind if kind in ("image", "video") else "image")
    row = InstituteMediaAsset(
        institute_id=institute.id,
        kind=str(saved.get("kind") or "image")[:16],
        url=str(saved.get("url") or "")[:500],
        title="",
        alt="",
        sort_order=0,
        is_public=True,
        uploaded_by_user_id=user_id,
    )
    db.add(row)
    db.flush()
    return media_out(row)


def update_media(db: Session, institute: Institute, asset_id: uuid.UUID, body: dict) -> dict:
    row = db.scalar(select(InstituteMediaAsset).where(
        InstituteMediaAsset.id == asset_id, InstituteMediaAsset.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Media asset not found.", 404)
    if "title" in body:
        row.title = str(body.get("title") or "")[:160]
    if "alt" in body:
        row.alt = str(body.get("alt") or "")[:200]
    if "sort_order" in body:
        try:
            row.sort_order = int(body.get("sort_order") or 0)
        except (TypeError, ValueError):
            pass
    if "is_public" in body:
        row.is_public = bool(body.get("is_public"))
    db.flush()
    return media_out(row)


def delete_media(db: Session, institute: Institute, asset_id: uuid.UUID) -> dict:
    row = db.scalar(select(InstituteMediaAsset).where(
        InstituteMediaAsset.id == asset_id, InstituteMediaAsset.institute_id == institute.id))
    if row is None:
        raise AppError("NOT_FOUND", "Media asset not found.", 404)
    db.delete(row)
    db.flush()
    return {"deleted": str(asset_id)}


def public_gallery(db: Session, institute: Institute, item_ids: list[str] | None = None) -> list[dict]:
    items = list_media(db, institute, public_only=True)
    if not item_ids:
        return items[:24]
    by_id = {row["id"]: row for row in items}
    ordered = [by_id[i] for i in item_ids if i in by_id]
    return ordered or items[:24]
