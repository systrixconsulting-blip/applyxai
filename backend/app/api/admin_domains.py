"""Super Admin institute domain management. Institute users have no routes here."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db, require_admin, require_platform_host
from backend.app.core.config import get_settings
from backend.app.core.errors import AppError, ok
from backend.app.core.pagination import PageParams, page_params
from backend.app.models import User
from backend.app.schemas.domain import DomainCreateIn, DomainReasonIn, DomainReleaseIn
from backend.app.services import domain_service, edge_service
from backend.app.services.domain_dns import TxtResolver, get_txt_resolver
from backend.app.services.edge_dns import DnsLookup, get_dns_lookup, wildcard_plan
from backend.app.services.edge_proxy import assert_installable
from backend.app.services.edge_tls import get_acme_client

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_platform_host), Depends(require_admin)])


def _run(db: Session, operation):
    """Commit both success and recorded failures. A failed TXT check still keeps its audit row."""
    try:
        result = operation()
    except AppError:
        db.commit()
        raise
    db.commit()
    return ok(result)


@router.get("/institutes/{institute_id}/domains")
def list_domains(institute_id: uuid.UUID, params: PageParams = Depends(page_params),
                 db: Session = Depends(get_db)):
    return ok(domain_service.list_domains(db, institute_id, params))


@router.post("/institutes/{institute_id}/domains")
def register_domain(institute_id: uuid.UUID, body: DomainCreateIn, admin: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.register_domain(
        db, admin, institute_id, body.hostname, body.domain_type,
    ))


@router.post("/institutes/{institute_id}/domains/{domain_id}/challenge")
def create_challenge(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.create_challenge(db, admin, institute_id, domain_id))


@router.post("/institutes/{institute_id}/domains/{domain_id}/verify")
def verify_domain(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
                  resolver: TxtResolver = Depends(get_txt_resolver), db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.verify_domain(db, admin, institute_id, domain_id, resolver))


@router.post("/institutes/{institute_id}/domains/{domain_id}/activate")
def activate_domain(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
                    db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.activate_domain(db, admin, institute_id, domain_id))


@router.post("/institutes/{institute_id}/domains/{domain_id}/primary")
def set_primary(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
                db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.set_primary(db, admin, institute_id, domain_id))


@router.post("/institutes/{institute_id}/domains/{domain_id}/suspend")
def suspend_domain(institute_id: uuid.UUID, domain_id: uuid.UUID, body: DomainReasonIn,
                   admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.suspend_domain(db, admin, institute_id, domain_id, body.reason))


@router.post("/institutes/{institute_id}/domains/{domain_id}/reinstate")
def reinstate_domain(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.reinstate_domain(db, admin, institute_id, domain_id))


@router.post("/institutes/{institute_id}/domains/{domain_id}/remove")
def remove_domain(institute_id: uuid.UUID, domain_id: uuid.UUID, body: DomainReasonIn,
                  admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _run(db, lambda: domain_service.remove_domain(db, admin, institute_id, domain_id, body.reason))


@router.post("/institutes/{institute_id}/domains/{domain_id}/release")
def release_domain(institute_id: uuid.UUID, domain_id: uuid.UUID, body: DomainReleaseIn,
                   admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _run(
        db,
        lambda: domain_service.release_domain(
            db, admin, institute_id, domain_id, waive=body.waive, reason=body.reason,
        ),
    )


@router.get("/edge/wildcard-plan")
def edge_wildcard_plan():
    """The DNS change an operator would make. This route does not publish it."""
    return ok(wildcard_plan(get_settings()))


@router.post("/edge/install-check")
def edge_install_check():
    from pathlib import Path

    ready = Path("/etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem").is_file()
    assert_installable(wildcard_certificate_ready=ready)
    return ok({"installable": True, "wildcard_certificate_ready": ready})


@router.post("/edge/sync-allowlist")
def edge_sync_allowlist(db: Session = Depends(get_db)):
    """Rewrite nginx host allowlist (+ custom vhosts) from active domains and reload nginx."""
    from backend.app.services import edge_allowlist_service

    return ok(edge_allowlist_service.sync_edge(db, reload=True))


@router.post("/institutes/subdomains/backfill")
def backfill_platform_subdomains(db: Session = Depends(get_db)):
    """Provision missing platform subdomains and activate them when the wildcard edge is ready."""
    from backend.app.services import institute_subdomain_service as subdomains
    from backend.app.services import edge_allowlist_service

    created = subdomains.backfill(db)
    activated = subdomains.activate_platform_when_edge_ready(db)
    db.commit()
    sync = edge_allowlist_service.sync_edge(db, reload=True)
    return ok({
        "created": [d.hostname for d in created],
        "activated": [d.hostname for d in activated],
        "edge_sync": sync,
    })


@router.post("/institutes/{institute_id}/domains/{domain_id}/dns-check")
def dns_check(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
              lookup: DnsLookup = Depends(get_dns_lookup), db: Session = Depends(get_db)):
    return _run(db, lambda: edge_service.observe_dns(
        db, admin, institute_id, domain_id, lookup, get_settings(),
    ))


@router.post("/institutes/{institute_id}/domains/{domain_id}/certificate-issue")
def certificate_issue(institute_id: uuid.UUID, domain_id: uuid.UUID, db: Session = Depends(get_db)):
    """The default ACME client refuses to order a certificate."""
    domain = db.get(domain_service.InstituteDomain, domain_id)
    if domain is None or domain.institute_id != institute_id:
        raise AppError("DOMAIN_NOT_FOUND", "Domain not found.", 404)
    get_acme_client().issue((domain.hostname,))
    return ok({"issued": False})


@router.post("/institutes/{institute_id}/domains/{domain_id}/certificate-review")
def certificate_review(institute_id: uuid.UUID, domain_id: uuid.UUID, admin: User = Depends(require_admin),
                       db: Session = Depends(get_db)):
    return _run(db, lambda: edge_service.review_stored_certificate(db, admin, institute_id, domain_id))
