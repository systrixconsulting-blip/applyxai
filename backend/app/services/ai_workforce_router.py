"""MP-S5-D04 candidate-aware shared execution router for STANDARD / HYBRID / WORKFORCE."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.services import ai_workforce_mode as mode_svc


@dataclass(frozen=True)
class ExecutionPermit:
    allowed: bool
    operating_mode: str
    config_revision: int
    path: str  # standard_service | hybrid_assisted | workforce_worker
    worker_key: str | None = None
    reason: str = ""


def _deny(mode: str, revision: int, reason: str, code: str = "EXECUTION_DENIED", status: int = 403) -> None:
    raise AppError(code, reason, status)


def authorize(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    intent: str,
    worker_key: str | None = None,
    expected_config_revision: int | None = None,
    require_consent: bool = True,
    billable: bool = False,
    external_action: bool = False,
) -> ExecutionPermit:
    """
    Authorize an execution intent at service / dispatch / task boundaries.

    intent examples:
      - standard.job_discovery
      - workforce.task_dispatch
      - workforce.worker_execute
      - hybrid.worker_assist
      - external.portal_registration
      - external.application_submit
    """
    cfg = mode_svc.ensure_config(db, candidate_user_id)
    revision = int(cfg.config_revision or 1)

    if expected_config_revision is not None and expected_config_revision != revision:
        _deny(
            cfg.operating_mode,
            revision,
            "Operating mode configuration revision is stale; refusing execution.",
            code="STALE_CONFIG_REVISION",
            status=409,
        )

    if mode_svc.is_emergency_suspended(db) and not intent.startswith("standard."):
        _deny(
            cfg.operating_mode,
            revision,
            "Global workforce emergency suspension is active.",
            code="WORKFORCE_EMERGENCY_SUSPENDED",
            status=409,
        )

    # STANDARD path always available for existing deterministic services.
    if intent.startswith("standard."):
        return ExecutionPermit(
            allowed=True,
            operating_mode=cfg.operating_mode,
            config_revision=revision,
            path="standard_service",
            reason="STANDARD services remain available under all operating modes.",
        )

    if not settings.ENABLE_AI_WORKFORCE:
        _deny(cfg.operating_mode, revision, "AI workforce feature flag is disabled.", code="WORKFORCE_DISABLED", status=409)

    if cfg.operating_mode == "STANDARD":
        _deny(cfg.operating_mode, revision, "Candidate is in STANDARD mode; AI workforce intents are not permitted.")

    if cfg.execution_paused:
        _deny(cfg.operating_mode, revision, "Workforce execution is paused for this candidate.", code="WORKFORCE_PAUSED", status=409)

    if cfg.assignment_status != "active":
        _deny(cfg.operating_mode, revision, "Candidate service assignment is not active.")

    if require_consent and cfg.consent_state != "granted":
        _deny(
            cfg.operating_mode,
            revision,
            "Candidate workforce consent is required.",
            code="CONSENT_REQUIRED",
            status=409,
        )

    if billable:
        if settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED and float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0) <= 0:
            _deny(cfg.operating_mode, revision, "Global live provider budget is exhausted.", code="BUDGET_EXHAUSTED", status=409)
        if float(cfg.candidate_budget_usd_monthly or 0) <= 0 and settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED:
            _deny(cfg.operating_mode, revision, "Candidate live AI budget is exhausted.", code="CANDIDATE_BUDGET_EXHAUSTED", status=409)

    if external_action:
        if intent.endswith("portal_registration") and not settings.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED:
            # Mock portal registration still allowed for WORKFORCE mock adapters; live is blocked elsewhere.
            pass
        if intent.endswith("outbound_email") and not settings.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED:
            _deny(cfg.operating_mode, revision, "Outbound workforce email is disabled.", code="EMAIL_DISABLED", status=409)

    if worker_key:
        if not mode_svc.worker_allowed(cfg, worker_key):
            _deny(
                cfg.operating_mode,
                revision,
                f"Worker '{worker_key}' is not enabled for this candidate's operating mode.",
                code="WORKER_NOT_ASSIGNED",
            )

    path = "workforce_worker" if cfg.operating_mode == "WORKFORCE" else "hybrid_assisted"
    return ExecutionPermit(
        allowed=True,
        operating_mode=cfg.operating_mode,
        config_revision=revision,
        path=path,
        worker_key=worker_key,
        reason="Authorized",
    )


def assert_workforce_dispatch(
    db: Session,
    *,
    candidate_user_id: uuid.UUID,
    worker_key: str,
    expected_config_revision: int | None = None,
) -> ExecutionPermit:
    return authorize(
        db,
        candidate_user_id=candidate_user_id,
        intent="workforce.worker_execute",
        worker_key=worker_key,
        expected_config_revision=expected_config_revision,
        require_consent=True,
    )
