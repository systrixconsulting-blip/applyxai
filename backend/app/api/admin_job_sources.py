"""Super Admin discovery sources. Credentials are never returned."""

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import require_admin, require_platform_host
from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.models import User
from backend.app.services.admin_service import _audit as audit_action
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
    access_method: str = Field(default="public_feed", max_length=32)


class SecretIn(BaseModel):
    """Login and/or API secret for a job source. At least password or secret is required."""

    username: str = Field(default="", max_length=255)
    password: str = Field(default="", max_length=500)
    secret: str = Field(default="", max_length=500)


class ApproveIn(BaseModel):
    permission_basis: str = Field(min_length=8, max_length=500)
    terms_reference: str = Field(min_length=4, max_length=500)
    review_due_at: datetime


class SuspendIn(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class InstructionsIn(BaseModel):
    summary: str = Field(min_length=8, max_length=2000)
    steps: list[str] = Field(default_factory=list, max_length=20)
    login_required_to_search: bool = False
    login_required_to_apply: bool = True
    apply_modes: list[str] = Field(default_factory=lambda: ["manual"])
    notes: str = Field(default="", max_length=2000)


class SiteUrlsIn(BaseModel):
    website_url: str = Field(default="", max_length=1024)
    career_page_url: str = Field(default="", max_length=1024)


@router.get("")
def list_sources(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    items = job_discovery.list_sources(db)
    db.commit()  # persist the built-in sources seeded by list_sources
    return ok({"items": items})


@router.get("/health")
def source_health(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok(job_discovery.health(db))


@router.post("")
def register_feed(body: FeedIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.register_feed(
        db, key=body.key, name=body.name, feed_url=body.feed_url, access_method=body.access_method,
    )
    audit_action(db, admin, "job_source.register", target_label=body.key, feed_url=body.feed_url)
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
    audit_action(db, admin, "job_source.approve", target_label=key, terms_reference=body.terms_reference)
    db.commit()
    payload = job_discovery.public_source(row)
    payload["provider_verified"] = False
    return ok(payload)


@router.post("/{key}/suspend")
def suspend_source(key: str, body: SuspendIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.suspend_source(db, key, body.reason)
    audit_action(db, admin, "job_source.suspend", target_label=key, reason=body.reason)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.post("/{key}/enable")
def enable_source(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.set_enabled(db, key, True)
    audit_action(db, admin, "job_source.enable", target_label=key)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.post("/{key}/disable")
def disable_source(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.set_enabled(db, key, False)
    audit_action(db, admin, "job_source.disable", target_label=key)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.put("/{key}/instructions")
def save_instructions(key: str, body: InstructionsIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """How the Internal Agent should search and apply on this public board / career site."""
    row = job_discovery.set_apply_instructions(
        db, key,
        summary=body.summary,
        steps=body.steps,
        login_required_to_search=body.login_required_to_search,
        login_required_to_apply=body.login_required_to_apply,
        apply_modes=body.apply_modes,
        notes=body.notes,
    )
    audit_action(db, admin, "job_source.instructions", target_label=key)
    db.commit()
    return ok(job_discovery.public_source(row))


@router.put("/{key}/site-urls")
def save_site_urls(key: str, body: SiteUrlsIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Set main website and dedicated career page separately."""
    row = job_discovery.set_site_urls(
        db, key, website_url=body.website_url, career_page_url=body.career_page_url,
    )
    audit_action(
        db, admin, "job_source.site_urls", target_label=key,
        website_url=body.website_url[:200], career_page_url=body.career_page_url[:200],
    )
    db.commit()
    return ok(job_discovery.public_source(row))


@router.post("/{key}/credential")
def store_credential(key: str, body: SecretIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.store_secret(
        db, key, secret=body.secret, username=body.username, password=body.password,
    )
    audit_action(db, admin, "job_source.credential_set", target_label=key)
    db.commit()
    return ok(job_discovery.public_credential(row))


@router.post("/{key}/credential/revoke")
def revoke_credential(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    row = job_discovery.revoke_secret(db, key)
    audit_action(db, admin, "job_source.credential_revoke", target_label=key)
    db.commit()
    return ok(job_discovery.public_credential(row))


@router.post("/{key}/discover")
def discover(key: str, body: DiscoverIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    run = job_discovery.discover(db, key, idempotency_key=body.idempotency_key)
    audit_action(db, admin, "job_source.discover", target_label=key)
    db.commit()
    return ok(job_discovery._public_run(run))


@router.get("/{key}/runs")
def runs(key: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    del admin
    return ok({"items": job_discovery.list_runs(db, key)})
