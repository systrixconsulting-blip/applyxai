"""Eleven-worker registry seed and reads for MP-S5 (idempotent; no fabricated activity)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiWorker

# Stable logical IDs — exactly eleven. Interview coaching is intentionally absent.
WORKER_SPECS: tuple[dict, ...] = (
    {
        "worker_key": "career_manager",
        "display_name": "Career Manager",
        "sort_order": 1,
        "role_summary": "Validated plans, dependency graph, budgets, scheduling, replanning and failure escalation.",
        "allowed_tools": ["pipeline", "task_engine", "job_brief"],
        "timeout_seconds": 60,
        "max_retries": 2,
    },
    {
        "worker_key": "career_analyst",
        "display_name": "Career Analyst",
        "sort_order": 2,
        "role_summary": "Primary candidate-facing conversational worker; clarify goals and present verified results.",
        "allowed_tools": ["career_ai_service", "job_brief_suggest", "conversation"],
        "timeout_seconds": 45,
        "max_retries": 1,
    },
    {
        "worker_key": "profile_analyst",
        "display_name": "Profile Analyst",
        "sort_order": 3,
        "role_summary": "Verified profile facts, provenance, gaps and candidate corrections.",
        "allowed_tools": ["master_profile_service", "profile_ai_enhance"],
        "timeout_seconds": 90,
        "max_retries": 1,
    },
    {
        "worker_key": "job_discovery",
        "display_name": "Job Discovery Agent",
        "sort_order": 4,
        "role_summary": "Approved sources, freshness, deduplication and search expansion.",
        "allowed_tools": ["job_discovery", "brief_search"],
        "timeout_seconds": 120,
        "max_retries": 1,
    },
    {
        "worker_key": "job_matching",
        "display_name": "Job Matching Agent",
        "sort_order": 5,
        "role_summary": "Eligibility, preferences, evidence and explainable ranking.",
        "allowed_tools": ["job_match", "job_ranker_service"],
        "timeout_seconds": 30,
        "max_retries": 1,
    },
    {
        "worker_key": "account_creation",
        "display_name": "Candidate Account Creation Agent",
        "sort_order": 6,
        "role_summary": "Portal resolve, guest/existing/new paths, mock registration and verified readiness.",
        "allowed_tools": ["portal_service", "job_signup_service", "mock_portal_adapter"],
        "timeout_seconds": 300,
        "max_retries": 0,
    },
    {
        "worker_key": "resume_specialist",
        "display_name": "Resume Specialist",
        "sort_order": 7,
        "role_summary": "Versioned job-specific resume with factual provenance.",
        "allowed_tools": ["resume_ai_service", "resume_service"],
        "timeout_seconds": 120,
        "max_retries": 1,
    },
    {
        "worker_key": "cover_letter_specialist",
        "display_name": "Cover Letter Specialist",
        "sort_order": 8,
        "role_summary": "Relevant, factual, versioned letter; skip if unnecessary.",
        "allowed_tools": ["resume_ai_cover", "screening_ai_service"],
        "timeout_seconds": 60,
        "max_retries": 1,
    },
    {
        "worker_key": "application_manager",
        "display_name": "Application Manager",
        "sort_order": 9,
        "role_summary": "Prepare package, separate approval, mock submit and track outcomes.",
        "allowed_tools": ["application_preparation_service", "execution_orchestrator", "mock_destination"],
        "timeout_seconds": 180,
        "max_retries": 1,
    },
    {
        "worker_key": "mail_manager",
        "display_name": "Mail Manager",
        "sort_order": 10,
        "role_summary": "Authorized recruiter classification and reply drafts; no unapproved send.",
        "allowed_tools": ["mailbox_service", "mail_apply_service"],
        "timeout_seconds": 60,
        "max_retries": 1,
    },
    {
        "worker_key": "quality_control",
        "display_name": "Quality Control",
        "sort_order": 11,
        "role_summary": "Independent PASS / PASS_WITH_WARNINGS / FAIL; never silently edit source.",
        "allowed_tools": ["job_verification_service", "company_trust", "prep_validation"],
        "timeout_seconds": 60,
        "max_retries": 0,
    },
)

EXPECTED_WORKER_COUNT = 11


def assert_workforce_enabled() -> None:
    if not settings.ENABLE_AI_WORKFORCE:
        raise AppError(
            "WORKFORCE_DISABLED",
            "The AI workforce is disabled for this environment.",
            409,
        )


def ensure_registry(db: Session) -> list[AiWorker]:
    """Insert missing workers; never duplicate keys. Returns ordered registry."""
    existing = {
        row.worker_key: row
        for row in db.scalars(select(AiWorker)).all()
    }
    created = False
    for spec in WORKER_SPECS:
        key = spec["worker_key"]
        if key in existing:
            row = existing[key]
            row.display_name = spec["display_name"]
            row.sort_order = spec["sort_order"]
            row.role_summary = spec["role_summary"]
            row.allowed_tools = list(spec["allowed_tools"])
            row.timeout_seconds = int(spec["timeout_seconds"])
            row.max_retries = int(spec["max_retries"])
            continue
        row = AiWorker(
            worker_key=key,
            display_name=spec["display_name"],
            sort_order=spec["sort_order"],
            role_summary=spec["role_summary"],
            allowed_tools=list(spec["allowed_tools"]),
            timeout_seconds=int(spec["timeout_seconds"]),
            max_retries=int(spec["max_retries"]),
            config_version="1",
            enabled=True,
        )
        db.add(row)
        created = True
    if created:
        db.flush()
    rows = list(db.scalars(select(AiWorker).order_by(AiWorker.sort_order, AiWorker.worker_key)).all())
    if len(rows) != EXPECTED_WORKER_COUNT:
        raise AppError(
            "WORKFORCE_REGISTRY_INVALID",
            f"Expected exactly {EXPECTED_WORKER_COUNT} workers, found {len(rows)}.",
            500,
        )
    return rows


def worker_out(row: AiWorker) -> dict:
    return {
        "id": str(row.id),
        "worker_key": row.worker_key,
        "display_name": row.display_name,
        "sort_order": row.sort_order,
        "role_summary": row.role_summary,
        "config_version": row.config_version,
        "enabled": bool(row.enabled),
        "allowed_tools": list(row.allowed_tools or []),
        "timeout_seconds": row.timeout_seconds,
        "max_retries": row.max_retries,
        # Activity is empty until durable tasks exist for the candidate — never fabricate.
        "activity": [],
    }


def list_workers(db: Session) -> list[dict]:
    return [worker_out(row) for row in ensure_registry(db)]


def registry_count(db: Session) -> int:
    return int(db.scalar(select(func.count()).select_from(AiWorker)) or 0)


def workforce_flag_snapshot() -> dict:
    """Safe flag view: workforce never implies live external actions."""
    return {
        "enable_ai_workforce": bool(settings.ENABLE_AI_WORKFORCE),
        "schedules_enabled": bool(settings.AI_WORKFORCE_SCHEDULES_ENABLED),
        "live_provider_enabled": bool(settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED),
        "portal_account_creation_enabled": bool(settings.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED),
        "email_access_enabled": bool(settings.AI_WORKFORCE_EMAIL_ACCESS_ENABLED),
        "outbound_email_enabled": bool(settings.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED),
        "budget_usd_monthly": float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY),
        "allow_live_external_actions": bool(settings.ALLOW_LIVE_EXTERNAL_ACTIONS),
        "job_signup_automation_enabled": bool(settings.JOB_SIGNUP_AUTOMATION_ENABLED),
        "destination_integrations_enabled": bool(settings.DESTINATION_INTEGRATIONS_ENABLED),
        "playwright_runtime_enabled": bool(settings.PLAYWRIGHT_RUNTIME_ENABLED),
        "monetization_checkout_v2": bool(settings.ENABLE_MONETIZATION_CHECKOUT_V2),
    }
