"""
Celery worker and beat schedule. Runs go to the user's desktop agent, so the workers only do
scheduled housekeeping. From the project root (Windows needs the solo pool):

    celery -A backend.app.worker worker --beat --pool=solo --loglevel=info

Without Redis/Celery in development, the Automation page still reaps a user's stale runs
whenever it loads; only the cross-user sweep needs beat.
"""

import logging
import os
import uuid
from urllib.parse import urlsplit

from celery import Celery
from celery.signals import worker_init

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.services import agent_service, automation_service, daily_report_service

logger = logging.getLogger("applyxai.worker")


def configured_broker_url() -> str:
    return (settings.CELERY_BROKER_URL or settings.REDIS_URL or "").strip()


def assert_isolated_broker_url(url: str | None = None) -> str:
    """Refuse missing broker URLs or silent connections to Applyxaipro host Redis port 6379."""
    broker = configured_broker_url() if url is None else (url or "").strip()
    if not broker:
        raise RuntimeError(
            "Celery broker is not configured; set CELERY_BROKER_URL or REDIS_URL explicitly (e.g. redis://:<pw>@127.0.0.1:6380/0)."
        )
    parts = urlsplit(broker)
    host = (parts.hostname or "").lower()
    port = parts.port or (6379 if parts.scheme in {"redis", "rediss"} else None)
    allow_shared = os.environ.get("ALLOW_SHARED_LOCAL_REDIS", "").strip().lower() in {"1", "true", "yes"}
    if settings.APP_ENV != "production" and host in {"127.0.0.1", "localhost", "::1"} and port == 6379 and not allow_shared:
        raise RuntimeError(
            "Refusing local Redis port 6379 for ApplyX AI worker (reserved); use isolated port 6380."
        )
    return broker


celery_app = Celery(
    "applyxai",
    broker=configured_broker_url() or None,
    backend=(settings.CELERY_RESULT_BACKEND or "").strip() or None,
)
celery_app.conf.update(
    task_ignore_result=not bool((settings.CELERY_RESULT_BACKEND or "").strip()),
    task_default_queue=settings.CELERY_QUEUE_NAME,
    broker_connection_retry_on_startup=False,
    beat_schedule_filename=settings.CELERY_BEAT_SCHEDULE_FILENAME,
    timezone="UTC",
    beat_schedule={
        "reap-stale-runs": {"task": "applyxai.reap_stale_runs", "schedule": 60.0},
        "delete-expired-pairings": {"task": "applyxai.delete_expired_pairings", "schedule": 3600.0},
        "candidate-daily-reports": {
            "task": "applyxai.send_candidate_daily_reports",
            "schedule": 86400.0,
        },
        "abandon-stale-mock-interviews": {
            "task": "applyxai.abandon_stale_mock_interviews",
            "schedule": 3600.0,
        },
        "close-stale-live-interviews": {
            "task": "applyxai.close_stale_live_interviews",
            "schedule": 900.0,
        },
        "outreach-automation-tick": {
            "task": "applyxai.outreach_automation_tick",
            "schedule": 60.0,
        },
        "recover-browser-executions": {
            "task": "applyxai.recover_browser_executions",
            "schedule": 60.0,
        },
        "expire-job-signup-otps": {
            "task": "applyxai.expire_job_signup_otps",
            "schedule": 120.0,
        },
        "discover-jobs": {
            "task": "applyxai.discover_jobs",
            "schedule": 900.0,
        },
        "telegram-channel-updates": {
            "task": "applyxai.telegram_channel_updates",
            "schedule": 120.0,
        },
        "telegram-dialog-sync": {
            "task": "applyxai.telegram_dialog_sync",
            "schedule": float(getattr(settings, "TELEGRAM_DIALOG_SYNC_SECONDS", 900) or 900),
        },
        "scheduled-brief-searches": {
            "task": "applyxai.scheduled_brief_searches",
            "schedule": 900.0,
        },
        "career-automation-tick": {
            "task": "applyxai.career_automation_tick",
            "schedule": 60.0,
        },
        "campus-social-publish-tick": {
            "task": "applyxai.campus_social_publish_tick",
            "schedule": 60.0,
        },
        "campus-fee-reminder-tick": {
            "task": "applyxai.campus_fee_reminder_tick",
            "schedule": 3600.0,
        },
        "campus-saas-period-tick": {
            "task": "applyxai.campus_saas_period_tick",
            "schedule": 300.0,
        },
    },
)


@worker_init.connect
def _validate_broker_on_worker_start(**_kwargs) -> None:
    broker = assert_isolated_broker_url()
    celery_app.conf.broker_url = broker


@celery_app.task(name="applyxai.health_ping")
def health_ping() -> dict[str, str]:
    """Harmless isolated queue ping with zero database or external side effects."""
    return {"status": "ok", "queue": settings.CELERY_QUEUE_NAME}


@celery_app.task(name="applyxai.reap_stale_runs")
def reap_stale_runs() -> int:
    with SessionLocal() as db:
        count = automation_service.reap_stale_runs(db)
        db.commit()
    if count:
        logger.info("reaped %d stale automation runs", count)
    return count


@celery_app.task(name="applyxai.delete_expired_pairings")
def delete_expired_pairings() -> int:
    with SessionLocal() as db:
        count = agent_service.delete_expired_pairings(db)
        db.commit()
    return count


@celery_app.task(name="applyxai.send_candidate_daily_reports")
def send_candidate_daily_reports() -> int:
    with SessionLocal() as db:
        count = daily_report_service.send_daily_reports(db)
        db.commit()
    if count:
        logger.info("sent %d candidate daily report(s)", count)
    return count


@celery_app.task(name="applyxai.abandon_stale_mock_interviews")
def abandon_stale_mock_interviews() -> int:
    from backend.app.services import mock_interview_service

    with SessionLocal() as db:
        count = mock_interview_service.mark_stale_sessions_abandoned(db)
        db.commit()
    logger.info("abandon_stale_mock_interviews complete abandoned=%d", count)
    return count


@celery_app.task(name="applyxai.close_stale_live_interviews")
def close_stale_live_interviews() -> int:
    from backend.app.services import live_interview_service

    with SessionLocal() as db:
        count = live_interview_service.close_stale_active_sessions(db)
        db.commit()
    if count:
        logger.info("close_stale_live_interviews complete closed=%d", count)
    return count


@celery_app.task(name="applyxai.mock_interview_feedback", bind=True, max_retries=2)
def run_mock_interview_feedback_job(self, job_id: str) -> str:
    from backend.app.services.mock_interview_feedback_jobs import run_feedback_job

    with SessionLocal() as db:
        run_feedback_job(db, __import__("uuid").UUID(job_id))
        db.commit()
    return job_id


@celery_app.task(name="applyxai.run_institute_scrape_job")
def run_institute_scrape_job(job_id: str) -> str:
    from backend.app.services import institute_scrape_service

    with SessionLocal() as db:
        institute_scrape_service.run_scrape_job(db, uuid.UUID(job_id))
        db.commit()
    return job_id


@celery_app.task(name="applyxai.run_company_maps_scrape_job")
def run_company_maps_scrape_job(job_id: str) -> str:
    from backend.app.services import company_maps_scrape_service

    with SessionLocal() as db:
        company_maps_scrape_service.run_scrape_job(db, uuid.UUID(job_id))
        db.commit()
    return job_id


@celery_app.task(name="applyxai.outreach_automation_tick")
def outreach_automation_tick() -> str:
    from backend.app.services import institute_outreach_automation_service

    with SessionLocal() as db:
        result = institute_outreach_automation_service.run_automation_tick(db)
        db.commit()
    return result


@celery_app.task(name="applyxai.recover_browser_executions")
def recover_browser_executions() -> int:
    """Lease recovery. Does nothing while browser workers are disabled."""
    if not settings.BROWSER_WORKERS_ENABLED:
        return 0
    from backend.app.services import browser_execution_service

    with SessionLocal() as db:
        recovered = browser_execution_service.recover(db)
        browser_execution_service.expire_interventions(db)
        db.commit()
    return recovered


@celery_app.task(name="applyxai.expire_job_signup_otps")
def expire_job_signup_otps() -> int:
    """Time out waiting email/SMS OTP signup jobs and alert Internal Agents."""
    from backend.app.services import job_signup_service

    with SessionLocal() as db:
        return job_signup_service.expire_stale(db)


@celery_app.task(name="applyxai.career_automation_tick")
def career_automation_tick() -> dict:
    """Advance server-side career workflows (search → match → apply / OTP waits)."""
    from backend.app.services import career_automation_service

    with SessionLocal() as db:
        result = career_automation_service.tick(db)
        db.commit()
    return result


@celery_app.task(name="applyxai.run_linkedin_profile_sync", bind=True, max_retries=1)
def run_linkedin_profile_sync(self, run_id: str) -> dict:
    """Execute LinkedIn Master Profile → profile fill on central Playwright."""
    import uuid as _uuid

    from backend.app.models import AutomationJob, User
    from backend.app.services import linkedin_profile_playwright_service as li_pw

    with SessionLocal() as db:
        run = db.get(AutomationJob, _uuid.UUID(run_id))
        if run is None:
            return {"ok": False, "error": "run_missing"}
        user = db.get(User, run.user_id)
        if user is None:
            return {"ok": False, "error": "user_missing"}
        result = li_pw.execute_and_ingest(db, user, run)
        db.commit()
        return {
            "ok": True,
            "outcome": result.outcome,
            "updated": result.updated,
            "skipped": result.skipped,
            "failed": result.failed,
        }


@celery_app.task(name="applyxai.run_job_site_profile_fill", bind=True, max_retries=1)
def run_job_site_profile_fill(self, candidate_id: str, site_key: str) -> dict:
    """Fill a job-board account from Master Profile (adapter registry)."""
    import uuid as _uuid

    from backend.app.services import job_site_profile_fill_service as fill_svc

    with SessionLocal() as db:
        result = fill_svc.run_fill(db, _uuid.UUID(candidate_id), site_key)
        db.commit()
        return result


@celery_app.task(name="applyxai.discover_jobs")
def discover_jobs() -> int:
    """Due-batch catalogue refresh (15m). Returns immediately while discovery is disabled."""
    if not settings.JOB_DISCOVERY_ENABLED:
        return 0
    from backend.app.services import job_discovery

    with SessionLocal() as db:
        started = job_discovery.scheduled_discover(db)
        db.commit()
    return started


@celery_app.task(name="applyxai.telegram_channel_updates")
def telegram_channel_updates() -> dict:
    """Drain Bot API channel_post updates into telegram_channel_posts staging."""
    if not settings.JOB_DISCOVERY_ENABLED or not getattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", False):
        return {"ok": True, "skipped": True, "stored": 0}
    from backend.app.services import telegram_service

    with SessionLocal() as db:
        result = telegram_service.drain_bot_updates(db)
        db.commit()
    return result


@celery_app.task(name="applyxai.telegram_dialog_sync")
def telegram_dialog_sync() -> dict:
    """Re-scan admin Telegram account memberships; register newly joined channels/groups."""
    if not getattr(settings, "TELEGRAM_JOB_DISCOVERY_ENABLED", False):
        return {"ok": True, "skipped": True, "reason": "telegram_discovery_disabled"}
    from backend.app.services import telegram_user_client

    if not telegram_user_client.is_user_connected():
        # Attempt session restore without failing the beat tick
        try:
            status = telegram_user_client.refresh_status()
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "skipped": True, "reason": str(exc)[:200]}
        if status.get("status") != "connected":
            return {"ok": True, "skipped": True, "reason": "not_connected"}
    with SessionLocal() as db:
        summary = telegram_user_client.sync_dialogs_to_sources(db)
        db.commit()
    return {"ok": True, **summary}


@celery_app.task(name="applyxai.scheduled_brief_searches")
def scheduled_brief_searches() -> dict:
    """Recurring search for verified job briefs. Does nothing when BRIEF_SEARCH_INTERVAL_HOURS is 0."""
    from backend.app.services import job_brief_service

    with SessionLocal() as db:
        summary = job_brief_service.run_scheduled_searches(db)
        db.commit()
    if summary["started"] or summary["failed"]:
        logger.info("scheduled brief searches %s", summary)
    return summary


@celery_app.task(name="applyxai.run_company_directory_enrichment")
def run_company_directory_enrichment(company_key: str) -> str:
    from backend.app.services import company_directory_service

    with SessionLocal() as db:
        company_directory_service.enrich_profile(db, company_key)
        db.commit()
    return company_key


@celery_app.task(name="applyxai.run_company_ai_check")
def run_company_ai_check(company_name: str, force: bool = False) -> str:
    from backend.app.services import company_ai_service

    return company_ai_service.run_scheduled_ai_check(company_name, force=bool(force))


@celery_app.task(name="applyxai.run_bulk_lead_import_enrichment")
def run_bulk_lead_import_enrichment(lead_ids: list[str]) -> str:
    from backend.app.services import institute_outreach_service

    done = failed = 0
    for lid in lead_ids:
        try:
            institute_outreach_service.run_background_complete_lead_profile(uuid.UUID(lid))
            done += 1
        except Exception:
            failed += 1
    return f"done={done} failed={failed}"


@celery_app.task(name="applyxai.send_institute_outreach")
def send_institute_outreach(lead_id: str, channels: list[str]) -> str:
    from backend.app.services import institute_outreach_service
    from backend.app.services.email_service import get_email_sender

    with SessionLocal() as db:
        mailer = get_email_sender(db)
        lead = institute_outreach_service.get_lead(db, uuid.UUID(lead_id))
        institute_outreach_service.send_outreach(db, lead, channels, mailer=mailer)
        db.commit()
    return lead_id


@celery_app.task(name="applyxai.campus_social_publish_tick")
def campus_social_publish_tick() -> int:
    from backend.app.services import campus_os_service

    with SessionLocal() as db:
        count = campus_os_service.publish_due_social_posts(db)
        db.commit()
    return count


@celery_app.task(name="applyxai.campus_fee_reminder_tick")
def campus_fee_reminder_tick() -> int:
    from backend.app.services import campus_os_service

    with SessionLocal() as db:
        count = campus_os_service.send_due_fee_reminders(db)
        db.commit()
    return count


@celery_app.task(name="applyxai.campus_saas_period_tick")
def campus_saas_period_tick() -> int:
    from backend.app.services import billing_service

    with SessionLocal() as db:
        count = billing_service.process_expired_campus_saas(db)
        db.commit()
    return count
