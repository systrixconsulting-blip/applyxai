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


@router.get("/top-companies", summary="Public list of admin-approved employer logos for the trust bar")
def top_companies(db: Session = Depends(get_db)):
    """Prefer Companies that admins marked approved (verified career sources).

    Falls back to curated directory rows with a logo/website when few approved
    employers exist, so the public trust bar still has marks to show.
    """
    from sqlalchemy import func, or_, select as sel

    from backend.app.models import CompanyDirectoryProfile, JobSource
    from backend.app.services import company_logo_service
    from backend.app.services.job_discovery import company_key, company_source_verified, source_kind

    def _logo_for(name: str, website: str, logo_url: str) -> str:
        logo = (logo_url or "").strip()
        if logo.lower().startswith(("http://", "https://")):
            return logo[:512]
        site = (website or "").strip()
        if site:
            return company_logo_service.logo_url_for_website(site)[:512]
        return ""

    def _name_from_source(raw: str) -> str:
        text = " ".join(str(raw or "").split())
        if text.lower().endswith(" careers"):
            return text[: -len(" careers")].strip()
        return text

    by_key: dict[str, dict] = {}

    # 1) Admin-approved company career sources (Companies → Approved).
    for row in db.scalars(
        sel(JobSource).where(
            or_(JobSource.key.like("co-%"), func.lower(JobSource.name).like("% careers")),
        )
    ):
        if source_kind(row) != "company_career" or not company_source_verified(row):
            continue
        settings = row.settings if isinstance(row.settings, dict) else {}
        name = (
            str(settings.get("company_name") or "").strip()
            or _name_from_source(row.name or "")
        )
        if not name:
            continue
        key = (company_key(name) or name.lower()).strip()
        if not key or key in by_key:
            continue
        website = (
            str(settings.get("website_url") or settings.get("career_page_url") or settings.get("search_url") or "").strip()
            or str(row.authorized_url or "").strip()
        )
        by_key[key] = {
            "name": name,
            "website": website,
            "logo_url": "",
            "approved": True,
        }

    # Attach directory logo/website when we have a matching profile.
    if by_key:
        profiles = {
            p.company_key: p
            for p in db.scalars(sel(CompanyDirectoryProfile)).all()
            if p.company_key
        }
        for key, item in by_key.items():
            profile = profiles.get(key)
            if profile is None:
                alt = (company_key(item["name"]) or "").strip()
                profile = profiles.get(alt) if alt else None
            if profile is None:
                continue
            if not item["website"] and profile.website:
                item["website"] = profile.website
            if profile.logo_url:
                item["logo_url"] = profile.logo_url

    # 2) If approved set is thin, add other directory employers with a mark.
    if len(by_key) < 12:
        for profile in db.scalars(
            sel(CompanyDirectoryProfile).order_by(CompanyDirectoryProfile.company_name)
        ):
            if len(by_key) >= 30:
                break
            key = (profile.company_key or "").strip()
            if not key or key in by_key:
                continue
            name = (profile.company_name or "").strip()
            if not name:
                continue
            logo = _logo_for(name, profile.website or "", profile.logo_url or "")
            if not logo:
                continue
            by_key[key] = {
                "name": name,
                "website": profile.website or "",
                "logo_url": logo,
                "approved": False,
            }

    approved = [item for item in by_key.values() if item["approved"]]
    extras = [item for item in by_key.values() if not item["approved"]]
    approved.sort(key=lambda r: r["name"].lower())
    extras.sort(key=lambda r: r["name"].lower())
    ordered = (approved + extras)[:30]

    out = []
    for item in ordered:
        logo = _logo_for(item["name"], item["website"], item["logo_url"])
        # Always keep admin-approved employers; fill-ins need a logo mark.
        if not logo and not item["approved"]:
            continue
        out.append({
            "name": item["name"],
            "logo_url": logo,
            "website": item["website"] or "",
        })
    return ok(out)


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
