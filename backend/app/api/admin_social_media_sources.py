"""Admin social media sources catalogue (Facebook / Instagram / Telegram / LinkedIn)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.pagination import page_params
from backend.app.models import User
from backend.app.services import social_media_source_service as sms
from backend.app.services.admin_service import _audit as audit_action

router = APIRouter(
    prefix="/admin/social-media-sources",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


class CreateIn(BaseModel):
    url: str = Field(min_length=8, max_length=1024)
    name: str = Field(default="", max_length=255)
    platform: str = Field(default="", max_length=32)
    source_kind: str = Field(default="", max_length=32)
    notes: str = Field(default="", max_length=2000)
    public_listing_attestation: bool = False


class UpdateIn(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)
    source_kind: str | None = Field(default=None, max_length=32)


class RejectIn(BaseModel):
    reason: str = Field(default="", max_length=500)


@router.get("")
def list_sources(
    q: str = Query("", max_length=200),
    platform: str = Query("", max_length=32),
    status: str = Query("", max_length=32),
    params=Depends(page_params),
    db: Session = Depends(get_db),
):
    return ok(sms.list_sources(db, params, q=q, platform=platform, status=status))


@router.post("/sync-from-job-sources")
def sync_from_job_sources(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Pull Telegram channels and LinkedIn/Facebook social sources into this catalogue."""
    result = sms.sync_from_job_sources(db, admin_user_id=admin.id)
    audit_action(db, admin, "social_media_source.sync", None, target_label="job-sources")
    db.commit()
    return ok(result)


@router.get("/{source_id}")
def get_source(source_id: uuid.UUID, db: Session = Depends(get_db)):
    return ok(sms.source_out(sms.get_source(db, source_id)))


@router.post("")
def create_source(body: CreateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = sms.create_source(
        db,
        admin_user_id=admin.id,
        url=body.url,
        name=body.name,
        platform=body.platform,
        source_kind=body.source_kind,
        notes=body.notes,
        attestation=body.public_listing_attestation,
    )
    audit_action(
        db,
        admin,
        "social_media_source.create",
        None,
        target_label=f"{row.platform}:{row.name}"[:120],
    )
    db.commit()
    return ok(sms.source_out(row))


@router.patch("/{source_id}")
def update_source(
    source_id: uuid.UUID,
    body: UpdateIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = sms.update_source(
        db,
        source_id,
        name=body.name,
        notes=body.notes,
        source_kind=body.source_kind,
    )
    audit_action(db, admin, "social_media_source.update", None, target_label=str(source_id))
    db.commit()
    return ok(sms.source_out(row))


@router.post("/{source_id}/approve")
def approve_source(source_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = sms.approve_source(db, source_id, admin_user_id=admin.id)
    audit_action(db, admin, "social_media_source.approve", None, target_label=str(source_id))
    db.commit()
    return ok(sms.source_out(row))


@router.post("/{source_id}/reject")
def reject_source(
    source_id: uuid.UUID,
    body: RejectIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    row = sms.reject_source(db, source_id, admin_user_id=admin.id, reason=body.reason)
    audit_action(db, admin, "social_media_source.reject", None, target_label=str(source_id))
    db.commit()
    return ok(sms.source_out(row))


@router.delete("/{source_id}")
def delete_source(source_id: uuid.UUID, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    sms.delete_source(db, source_id)
    audit_action(db, admin, "social_media_source.delete", None, target_label=str(source_id))
    db.commit()
    return ok({"deleted": True, "id": str(source_id)})
