"""Public site content (CMS). No authentication."""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.errors import ok
from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
from backend.app.services import platform_settings_service as ps
from backend.app.core.config import settings
from backend.app.services import site_seo_service

router = APIRouter(prefix="/site", tags=["site"])
public_files = APIRouter(tags=["site"])


@router.get("/public", summary="Public branding, banner, landing copy, legal text, and SEO")
def public_site(db: Session = Depends(get_db)):
    return ok(ps.get_public_site(db))


@router.get("/campus", summary="Public institute site for the request hostname")
def campus_site(request: Request, db: Session = Depends(get_db)):
    from backend.app.services.institute_service import public_campus

    return ok(public_campus(db, request.url.hostname or ""))


@router.get("/campus/enquiry-market", summary="Public walk-in enquiry against this campus job history")
def campus_enquiry_market(
    request: Request,
    q: str = Query("", max_length=160),
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
):
    """Candidates on the campus site can match a profile against past campus searches."""
    from backend.app.services import institute_service

    client = (request.client.host if request.client else "") or "anon"
    limiter.hit("40/hour", "campus-enquiry", client)
    institute, _resolution = institute_service.institute_for_public_host(db, request.url.hostname or "")
    return ok(institute_service.enquiry_market_search(db, institute, q))


@router.get("/campus-login-brand", summary="Training-center login brand for a campus candidate email")
def campus_login_brand_endpoint(
    email: str = Query("", description="Candidate email with an open campus seat"),
    db: Session = Depends(get_db),
):
    """Returns campus theme/logo when the email has an open seat. brand is null when unknown."""
    from backend.app.services.institute_service import campus_login_brand_for_email

    return ok({"brand": campus_login_brand_for_email(db, email)})


@router.get("/robots.txt", summary="Robots.txt from CMS SEO settings", response_class=PlainTextResponse)
def robots_txt(db: Session = Depends(get_db)):
    return PlainTextResponse(site_seo_service.robots_txt(db), media_type="text/plain; charset=utf-8")


@router.get("/sitemap.xml", summary="Sitemap for public marketing pages")
def sitemap_xml(db: Session = Depends(get_db)):
    return Response(content=site_seo_service.sitemap_xml(db), media_type="application/xml; charset=utf-8")


@public_files.get("/robots.txt", include_in_schema=False)
def robots_public(db: Session = Depends(get_db)):
    return robots_txt(db)


@public_files.get("/sitemap.xml", include_in_schema=False)
def sitemap_public(db: Session = Depends(get_db)):
    return sitemap_xml(db)


@router.get("/top-companies", summary="Public list of top employer logos for the trust bar")
def top_companies(db: Session = Depends(get_db)):
    from backend.app.models import CompanyDirectoryProfile
    from sqlalchemy import select as sel

    rows = db.execute(
        sel(
            CompanyDirectoryProfile.company_name,
            CompanyDirectoryProfile.logo_url,
            CompanyDirectoryProfile.website,
        )
        .where(CompanyDirectoryProfile.logo_url != "", CompanyDirectoryProfile.logo_url.isnot(None))
        .order_by(CompanyDirectoryProfile.company_name)
        .limit(30)
    ).all()
    return ok([
        {"name": r.company_name or "", "logo_url": r.logo_url, "website": r.website or ""}
        for r in rows if r.logo_url
    ])


@router.get("/agent-release", summary="Latest desktop agent version and download URL for auto-update checks")
def agent_release():
    url = (settings.AGENT_DOWNLOAD_URL or "").strip()
    if not url:
        from backend.app.api.automation import _resolve_desktop_app_installer

        path, _filename = _resolve_desktop_app_installer()
        if path is not None:
            url = "/api/automation/desktop-agent/download"
    return ok({"version": settings.AGENT_LATEST_VERSION, "download_url": url})


@router.get("/edge-info", summary="Public edge IP and platform zone for campus DNS instructions")
def edge_info():
    from backend.app.services.domain_golive_service import edge_public_info

    return ok(edge_public_info())


@router.get("/subdomain-available", summary="Whether a platform subdomain label is free to claim")
def subdomain_available(label: str = Query("", max_length=63), db: Session = Depends(get_db)):
    from backend.app.services.institute_subdomain_service import preferred_label_available

    return ok(preferred_label_available(db, label))
