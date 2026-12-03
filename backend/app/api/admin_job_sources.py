"""Super Admin discovery sources. Credentials are never returned."""

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services import job_discovery

router = APIRouter(
    prefix="/admin/job-sources",
    tags=["admin"],
    dependencies=[Depends(require_platform_host), Depends(require_admin)],
)


class FeedIn(BaseModel):
    key: str = Field(min_length=2, max_length=64)
    name: str = Field(default="", max_length=120)
    feed_url: str = Field(min_length=8, max_length=1024)


class SecretIn(BaseModel):
    secret: str = Field(min_length=8, max_length=500)


class ApproveIn(BaseModel):
    permission_basis: str = Field(min_length=8, max_length=500)
    terms_reference: str = Field(min_length=4, max_length=500)
    review_due_at: datetime


class SuspendIn(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


@router.get("")
def list_sources(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": job_discovery.list_sources(db)})


@router.get("/health")
def source_health(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok(job_discovery.health(db))


@router.post("")
def register_feed(body: FeedIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    row = job_discovery.register_feed(db, key=body.key, name=body.name, feed_url=body.feed_url)
    db.commit()
    return ok(job_discovery.public_source(row))


class DiscoverIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=80)


@router.post("/{key}/approve")
def approve_source(key: str, body: ApproveIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.approve_source(
        db, key, admin.id, permission_basis=body.permission_basis,
        terms_reference=body.terms_reference, review_due_at=body.review_due_at,
    )
    db.commit()
    payload = job_discovery.public_source(row)
    payload["provider_verified"] = False
    return ok(payload)


@router.post("/{key}/suspend")
def suspend_source(key: str, body: SuspendIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    row = job_discovery.suspend_source(db, key, body.reason)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.post("/{key}/enable")
def enable_source(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    row = job_discovery.set_enabled(db, key, True)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.post("/{key}/disable")
def disable_source(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    row = job_discovery.set_enabled(db, key, False)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.post("/{key}/credential")
def store_credential(key: str, body: SecretIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    row = job_discovery.store_secret(db, key, body.secret)
    db.commit()
    return ok({"key": row.key, "credential_configured": True})


@router.post("/{key}/credential/revoke")
def revoke_credential(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    row = job_discovery.revoke_secret(db, key)
    db.commit()
    return ok({"key": row.key, "credential_configured": bool(row.secret_ciphertext)})


@router.post("/{key}/discover")
def discover(key: str, body: DiscoverIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    run = job_discovery.discover(db, key, idempotency_key=body.idempotency_key)
    db.commit()
    return ok(job_discovery._public_run(run))


@router.get("/{key}/runs")
def runs(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": job_discovery.list_runs(db, key)})
