"""
ApplyXAI API. Run from the project root:

    uvicorn backend.app.main:app --reload --port 8010

OpenAPI docs: http://127.0.0.1:8010/api/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger("applyxai")

from backend.app.api import (
    admin, admin_catalogue, admin_crm, admin_finance, admin_ops, admin_domains, admin_job_sources, admin_outreach, admin_portals, admin_social_media_sources, admin_staff, agent, ai_workforce, applications, application_executions, application_preparations, auth, automation, billing,
    browser_executions,
    candidate_gmail,
    catalogue,
    connect,
    dashboard, health,
    campus_os, institute, institute_chat, internal_outreach, internal_telegram, job_brief, job_logins, jobs, live_interviews, me, mock_interviews, notifications, orders, partner,
    pipeline,
    plans, profile, staff,
    profile_linkedin, questions, referrals, resumes, settings_automation, site, staff_portals, support,
)
from backend.app.core.config import settings
from backend.app.core.csrf import CSRFMiddleware
from backend.app.core.errors import register_error_handlers
from backend.app.core.hostname_middleware import HostnameObservationMiddleware


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    from backend.app.core.database import SessionLocal
    from backend.app.core.migrate import upgrade_head
    from backend.app.services import platform_settings_service as ps

    if settings.APP_ENV in ("development", "test"):
        try:
            upgrade_head()
        except Exception:
            logger.exception(
                "Database migration failed. Run: alembic -c backend/alembic.ini upgrade head"
            )

    try:
        with SessionLocal() as db:
            if ps.sync_platform_defaults(db):
                db.commit()
                logger.info("Synced platform notification and email template defaults")
    except Exception:
        logger.exception("Platform template default sync failed")

    try:
        with SessionLocal() as db:
            from backend.app.services import job_brief_service

            recovered = job_brief_service.fail_interrupted_runs(db)
            if recovered:
                logger.info("Failed %d interrupted job search run(s) on startup", recovered)
    except Exception:
        logger.exception("Interrupted search-run recovery failed")
    if settings.APP_ENV == "production":
        from backend.app.core.startup_validation import assert_production_runtime
        assert_production_runtime()
        logger.info(
            "Production runtime: db_postgres=%s rate_limit_redis=%s payment_provider=%s clamav=%s",
            not settings.is_sqlite,
            not settings.RATE_LIMIT_STORAGE_URL.startswith("memory"),
            settings.PAYMENT_PROVIDER,
            bool((settings.CLAMAV_HOST or "").strip()),
        )
        # Self-heal nginx allowlist drift (written but not reloaded) after process restart.
        if getattr(settings, "WILDCARD_EDGE_READY", False):
            try:
                with SessionLocal() as db:
                    from backend.app.services import edge_allowlist_service
                    result = edge_allowlist_service.sync_edge_best_effort(db, reason="startup")
                    logger.info(
                        "Startup edge allowlist sync ok=%s hosts=%s",
                        result.get("ok"),
                        len(result.get("hosts") or []),
                    )
            except Exception:
                logger.exception("Startup edge allowlist sync failed")
    yield


def create_app() -> FastAPI:
    public_docs = settings.APP_ENV != "production"
    app = FastAPI(
        title=f"{settings.APP_NAME} API",
        version=settings.APP_VERSION,
        docs_url="/api/docs" if public_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if public_docs else None,
        lifespan=_lifespan,
    )
    app.add_middleware(CSRFMiddleware)
    # Added last so it runs first: CORS preflights are answered before CSRF checks.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Authorization", "X-Client"],
    )
    # Outermost: observe the host, then continue the existing CORS and CSRF path unchanged.
    app.add_middleware(HostnameObservationMiddleware)
    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(profile.router, prefix="/api")
    app.include_router(profile_linkedin.router, prefix="/api")
    app.include_router(questions.router, prefix="/api")
    app.include_router(job_brief.router, prefix="/api")
    app.include_router(job_logins.router, prefix="/api")
    app.include_router(candidate_gmail.router, prefix="/api")
    app.include_router(staff_portals.router, prefix="/api")
    app.include_router(settings_automation.router, prefix="/api")
    app.include_router(resumes.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(applications.router, prefix="/api")
    app.include_router(pipeline.router, prefix="/api")
    app.include_router(application_executions.router, prefix="/api")
    app.include_router(application_executions.staff_router, prefix="/api")
    app.include_router(application_executions.admin_router, prefix="/api")
    app.include_router(application_preparations.router, prefix="/api")
    app.include_router(application_preparations.staff_router, prefix="/api")
    app.include_router(application_preparations.admin_router, prefix="/api")
    app.include_router(mock_interviews.router, prefix="/api")
    app.include_router(live_interviews.router, prefix="/api")
    app.include_router(support.router, prefix="/api")
    app.include_router(institute_chat.router, prefix="/api")
    app.include_router(institute_chat.institute_router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    app.include_router(notifications.router, prefix="/api")
    app.include_router(plans.router, prefix="/api")
    app.include_router(automation.router, prefix="/api")
    app.include_router(browser_executions.router, prefix="/api")
    app.include_router(browser_executions.admin_router, prefix="/api")
    app.include_router(agent.router, prefix="/api")
    app.include_router(billing.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(admin_domains.router, prefix="/api")
    app.include_router(admin_job_sources.router, prefix="/api")
    app.include_router(admin_catalogue.router, prefix="/api")
    app.include_router(admin_portals.router, prefix="/api")
    app.include_router(admin_social_media_sources.router, prefix="/api")
    app.include_router(admin_ops.router, prefix="/api")
    app.include_router(admin_staff.router, prefix="/api")
    app.include_router(catalogue.router, prefix="/api")
    app.include_router(orders.router, prefix="/api")
    app.include_router(admin_finance.router, prefix="/api")
    app.include_router(connect.router, prefix="/api")
    app.include_router(staff.router, prefix="/api")
    app.include_router(admin_outreach.router, prefix="/api")
    app.include_router(admin_crm.router, prefix="/api")
    app.include_router(internal_outreach.router, prefix="/api")
    app.include_router(internal_telegram.router, prefix="/api")
    app.include_router(institute.router, prefix="/api")
    app.include_router(institute.invites, prefix="/api")
    app.include_router(campus_os.router, prefix="/api")
    app.include_router(campus_os.public_router, prefix="/api")
    app.include_router(campus_os.student_router, prefix="/api")
    app.include_router(partner.router, prefix="/api")
    app.include_router(referrals.router, prefix="/api")
    app.include_router(site.router, prefix="/api")
    app.include_router(site.public_files)
    app.include_router(ai_workforce.router, prefix="/api")
    return app


app = create_app()
