"""MP-S5.06 unified AI provider gateway — MOCK / TEST / LIVE with budget reservations."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.ai_workforce import AiBudgetReservation, AiProviderUsage
from backend.app.models.base import utcnow


class ProviderMode(str, Enum):
    MOCK = "MOCK"
    TEST = "TEST"
    LIVE = "LIVE"


@dataclass(frozen=True)
class ProviderRequest:
    task_key: str
    messages: list[dict[str, str]]
    response_schema: dict[str, Any] | None = None
    model: str | None = None
    candidate_user_id: uuid.UUID | None = None
    workflow_id: uuid.UUID | None = None
    task_id: uuid.UUID | None = None
    estimated_cost_usd: float = 0.01
    timeout_seconds: float = 30.0


@dataclass(frozen=True)
class ProviderResponse:
    mode: ProviderMode
    provider: str
    model: str
    content: dict[str, Any]
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    billable: bool
    reservation_id: uuid.UUID | None = None


def resolve_mode() -> ProviderMode:
    if not settings.ENABLE_AI_WORKFORCE:
        raise AppError("WORKFORCE_DISABLED", "The AI workforce is disabled for this environment.", 409)
    forced = (settings.AI_WORKFORCE_PROVIDER_MODE or "MOCK").strip().upper()
    if forced == "TEST":
        # Non-billable fixture / HTTP-stub path for automated certification.
        return ProviderMode.TEST
    if settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED:
        if settings.AI_WORKFORCE_BUDGET_USD_MONTHLY <= 0:
            raise AppError(
                "BUDGET_EXHAUSTED",
                "Live AI provider budget is zero. Billable requests are blocked.",
                409,
            )
        return ProviderMode.LIVE
    # Deterministic mock path — never silently pretend to be live.
    return ProviderMode.MOCK


def _assert_live_gates(db: Session, req: ProviderRequest) -> None:
    """Hard gates for LIVE — fail closed; never degrade to mock."""
    from backend.app.services import ai_workforce_mode as mode_svc

    control = mode_svc.get_control_plane(db)
    if control.emergency_suspended:
        raise AppError(
            "WORKFORCE_SUSPENDED",
            "Workforce is under emergency suspension; LIVE AI is blocked.",
            409,
        )
    if req.candidate_user_id is not None:
        cfg = mode_svc.ensure_config(db, req.candidate_user_id)
        if cfg.operating_mode == "STANDARD":
            raise AppError(
                "MODE_BLOCKS_LIVE_AI",
                "Candidate is on STANDARD; workforce LIVE AI is not authorized for this candidate.",
                409,
            )
        if cfg.consent_state != "granted":
            raise AppError("CONSENT_REQUIRED", "Candidate consent is required before LIVE AI.", 409)
        cand_ceiling = float(cfg.candidate_budget_usd_monthly or 0)
        if cand_ceiling <= 0:
            raise AppError(
                "CANDIDATE_BUDGET_EXHAUSTED",
                "Candidate monthly LIVE AI budget is zero.",
                409,
            )
        spent = _month_spend(db, candidate_user_id=req.candidate_user_id)
        if spent + float(req.estimated_cost_usd) > cand_ceiling + 1e-9:
            raise AppError(
                "CANDIDATE_BUDGET_EXHAUSTED",
                "Candidate monthly LIVE AI budget would be exceeded.",
                409,
            )
    from backend.app.services.platform_settings_service import get_ai_registry, resolve_providers_for_call

    registry = get_ai_registry(db)
    if not registry.enabled or not resolve_providers_for_call(db):
        raise AppError(
            "AI_DISABLED",
            "Platform AI is not enabled or no provider API key is configured.",
            503,
        )


def _month_spend(db: Session, candidate_user_id: uuid.UUID | None = None) -> float:
    q = select(func.coalesce(func.sum(AiProviderUsage.cost_usd), 0.0)).where(
        AiProviderUsage.billable.is_(True),
        AiProviderUsage.created_at >= datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0),
    )
    if candidate_user_id is not None:
        q = q.where(AiProviderUsage.candidate_user_id == candidate_user_id)
    return float(db.scalar(q) or 0.0)


def _open_reservations(db: Session) -> float:
    return float(
        db.scalar(
            select(func.coalesce(func.sum(AiBudgetReservation.reserved_usd), 0.0)).where(
                AiBudgetReservation.status == "open",
            )
        )
        or 0.0
    )


def reserve_budget(
    db: Session,
    *,
    amount_usd: float,
    candidate_user_id: uuid.UUID | None,
    purpose: str,
) -> AiBudgetReservation:
    """Transactional reservation so concurrent LIVE calls cannot exceed the monthly budget."""
    mode = resolve_mode()
    if mode != ProviderMode.LIVE:
        # Non-billable path: zero-dollar reservation for accounting only.
        row = AiBudgetReservation(
            candidate_user_id=candidate_user_id,
            status="open",
            reserved_usd=0.0,
            purpose=purpose,
            expires_at=utcnow() + timedelta(minutes=10),
        )
        db.add(row)
        db.flush()
        return row

    if amount_usd <= 0:
        raise AppError("INVALID_BUDGET", "Live reservation amount must be positive.", 400)

    ceiling = float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY)
    spent = _month_spend(db) + _open_reservations(db)
    if spent + amount_usd > ceiling + 1e-9:
        raise AppError(
            "BUDGET_EXHAUSTED",
            "Monthly AI workforce budget would be exceeded.",
            409,
        )
    row = AiBudgetReservation(
        candidate_user_id=candidate_user_id,
        status="open",
        reserved_usd=amount_usd,
        purpose=purpose,
        expires_at=utcnow() + timedelta(minutes=10),
    )
    db.add(row)
    db.flush()
    return row


def release_reservation(db: Session, reservation_id: uuid.UUID, *, consumed_usd: float = 0.0) -> None:
    row = db.get(AiBudgetReservation, reservation_id)
    if row is None or row.status != "open":
        return
    if consumed_usd > 0:
        row.status = "consumed"
        row.consumed_usd = float(consumed_usd)
    else:
        row.status = "released"
        row.consumed_usd = 0.0
    db.flush()


def _validate_schema(content: dict[str, Any], schema: dict[str, Any] | None) -> dict[str, Any]:
    if not schema:
        return content
    required = schema.get("required") or []
    for key in required:
        if key not in content:
            raise AppError("INVALID_MODEL_OUTPUT", f"Provider output missing required field '{key}'.", 502)
    props = schema.get("properties") or {}
    for key, rules in props.items():
        if key not in content:
            continue
        expected = rules.get("type")
        val = content[key]
        if expected == "string" and not isinstance(val, str):
            raise AppError("INVALID_MODEL_OUTPUT", f"Field '{key}' must be a string.", 502)
        if expected == "array" and not isinstance(val, list):
            raise AppError("INVALID_MODEL_OUTPUT", f"Field '{key}' must be an array.", 502)
        if expected == "object" and not isinstance(val, dict):
            raise AppError("INVALID_MODEL_OUTPUT", f"Field '{key}' must be an object.", 502)
        if expected == "number" and not isinstance(val, (int, float)):
            raise AppError("INVALID_MODEL_OUTPUT", f"Field '{key}' must be a number.", 502)
    return content


def _mock_plan(messages: list[dict[str, str]]) -> dict[str, Any]:
    joined = " ".join(m.get("content", "") for m in messages).lower()
    titles = []
    if "devops" in joined or "sre" in joined:
        titles = ["DevOps Engineer", "Site Reliability Engineer"]
    elif "data" in joined:
        titles = ["Data Engineer", "Data Analyst"]
    else:
        titles = ["Software Engineer"]
    return {
        "plan_type": "mock_career_plan",
        "target_titles": titles,
        "tasks": [
            {"worker_key": "profile_analyst", "task_type": "build_profile_context"},
            {"worker_key": "job_discovery", "task_type": "discover_jobs"},
            {"worker_key": "job_matching", "task_type": "rank_jobs"},
            {"worker_key": "quality_control", "task_type": "qc_eligibility"},
            {"worker_key": "account_creation", "task_type": "resolve_account"},
            {"worker_key": "resume_specialist", "task_type": "tailor_resume"},
            {"worker_key": "cover_letter_specialist", "task_type": "draft_cover_letter"},
            {"worker_key": "quality_control", "task_type": "qc_documents"},
            {"worker_key": "application_manager", "task_type": "prepare_application"},
            {"worker_key": "mail_manager", "task_type": "classify_recruiter_mail"},
        ],
        "notes": "Deterministic mock plan — not a live provider response.",
    }


def _mock_chat(messages: list[dict[str, str]]) -> dict[str, Any]:
    last = (messages[-1].get("content") if messages else "") or ""
    return {
        "reply": (
            "I recorded your career objective and will only report verified workflow results. "
            f"You said: {last[:240]}"
        ),
        "clarifications": [],
        "verified_only": True,
    }


def _mock_profile_analysis(messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "summary": "Deterministic mock profile analysis from verified ApplyX fields only.",
        "strengths": ["documented_skills"],
        "gaps": [],
        "fabricated": False,
        "source": "mock_fixture",
    }


def _mock_job_match_explain(messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "explanation": "Match explanation uses catalogue scores and verified profile facts only.",
        "relevance_score": 0.72,
        "qualification_consistency": True,
        "fabricated": False,
    }


def _mock_resume_tailor(messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "tailoring_notes": "Prioritize verified skills already present on the candidate resume.",
        "fabricated": False,
    }


def _mock_cover_letter(messages: list[dict[str, str]]) -> dict[str, Any]:
    joined = " ".join(m.get("content", "") for m in messages)
    return {
        "body": (
            "Dear hiring team,\n\n"
            "I am writing to express interest based solely on verified ApplyX profile facts. "
            f"Context: {joined[:180]}\n\nSincerely,\nCandidate\n"
        ),
        "fabricated": False,
        "tone": "professional",
    }


def _mock_mail_classify(messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "classification": "recruiter_inquiry",
        "draft_reply": "",
        "outbound_allowed": False,
        "fabricated": False,
    }


def _mock_semantic_qc(messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "decision": "PASS",
        "findings": [
            {
                "code": "fact_consistency",
                "severity": "info",
                "message": "No fabricated facts detected in mock fixture.",
                "source_ref": "resume+cover+profile",
            },
            {
                "code": "document_completeness",
                "severity": "info",
                "message": "Required document references present.",
                "source_ref": "qc_documents",
            },
        ],
        "candidate_fact_consistency": True,
        "resume_factual_integrity": True,
        "cover_letter_factual_integrity": True,
        "job_relevance_ok": True,
        "qualification_consistency": True,
        "communication_accuracy": True,
        "application_content_completeness": True,
        "tested_with": "mock_provider_fixture",
    }


_TASK_MOCKS = {
    "career_plan": _mock_plan,
    "career_manager_plan": _mock_plan,
    "career_analyst_chat": _mock_chat,
    "profile_analysis": _mock_profile_analysis,
    "job_match_explain": _mock_job_match_explain,
    "resume_tailor": _mock_resume_tailor,
    "cover_letter_gen": _mock_cover_letter,
    "mail_classify": _mock_mail_classify,
    "mail_draft": _mock_mail_classify,
    "semantic_qc": _mock_semantic_qc,
}


def provider_capability_matrix() -> dict[str, Any]:
    """Honest capability inventory (mock/test ≠ billable live certification).

    Capability classes are derived from WORKER_SPECS so registry and matrix stay aligned.
    """
    from backend.app.services.ai_workforce_registry import capability_matrix_from_registry

    return {
        "mode_resolver": "MOCK default; TEST via AI_WORKFORCE_PROVIDER_MODE; LIVE requires flag + budgets + platform OpenAI",
        "live_status": "IMPLEMENTED — blocked unless AI_WORKFORCE_LIVE_PROVIDER_ENABLED and budgets > 0",
        "credential_source": "platform_settings encrypted multi-provider credentials via get_ai_registry (shared with standard AI)",
        "capabilities": capability_matrix_from_registry(),
        "deterministic_non_ai": [
            "eligibility_qc_gates",
            "authorization_qc_gates",
            "shared_execution_ledger",
            "operating_mode_router",
            "budget_reservations",
            "job_discovery_sources",
            "mock_portal_registration",
            "mock_application_execution",
        ],
    }


def provider_runtime_snapshot(db: Session) -> dict[str, Any]:
    """Admin/candidate-safe status — never includes decrypted secrets."""
    from backend.app.services.platform_settings_service import get_ai_registry, get_effective_ai, resolve_providers_for_call

    registry = get_ai_registry(db)
    eff = get_effective_ai(db)
    ready = resolve_providers_for_call(db)
    try:
        mode = resolve_mode().value
        mode_error = None
    except AppError as exc:
        mode = "BLOCKED"
        mode_error = {"code": exc.code, "message": str(exc.message)}
    spent = _month_spend(db)
    reserved = _open_reservations(db)
    return {
        "execution_mode": mode,
        "mode_error": mode_error,
        "live_flag": bool(settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED),
        "provider_mode_env": (settings.AI_WORKFORCE_PROVIDER_MODE or "MOCK").upper(),
        "platform_ai_enabled": bool(registry.enabled),
        "platform_ai_configured": bool(registry.configured),
        "platform_provider": eff.provider,
        "platform_providers_ready": [p.provider for p in ready],
        "platform_model": _resolve_model(eff, None, task_key=None),
        "workforce_compatible": bool(registry.enabled and ready),
        "global_budget_usd_monthly": float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0),
        "month_spend_usd": spent,
        "open_reservations_usd": reserved,
        "remaining_budget_usd": max(0.0, float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0) - spent - reserved),
        "allow_live_external_actions": bool(settings.ALLOW_LIVE_EXTERNAL_ACTIONS),
        "live_ai_does_not_unlock_external_actions": True,
        "capability_matrix": provider_capability_matrix(),
    }


_TASK_CAPABILITY: dict[str, str] = {
    "career_plan": "planning",
    "career_manager_plan": "planning",
    "career_analyst_chat": "conversation",
    "profile_analysis": "documents",
    "job_match_explain": "classification",
    "resume_tailor": "documents",
    "cover_letter_gen": "documents",
    "mail_classify": "classification",
    "mail_draft": "classification",
    "semantic_qc": "semantic_qc",
}

# Cost-efficient defaults when workforce_models overrides are empty.
_CAPABILITY_TIER: dict[str, str] = {
    "planning": "strong",
    "conversation": "fast",
    "documents": "strong",
    "classification": "fast",
    "semantic_qc": "strong",
    "default": "fast",
}


def _model_allowlist_map(eff: Any) -> dict[str, str]:
    """Lowercased model name → canonical spelling for allowlist checks."""
    from backend.app.services import ai_service

    allowed: set[str] = set(ai_service.known_chat_model_names())
    models = eff.models or {}
    for key in ("fast", "strong"):
        val = str(models.get(key) or "").strip()
        if val:
            allowed.add(val)
    for val in (eff.workforce_models or {}).values():
        s = str(val or "").strip()
        if s:
            allowed.add(s)
    return {m.lower(): m for m in allowed}


def _assert_model_allowed(eff: Any, model: str) -> str:
    raw = (model or "").strip()
    if not raw:
        raise AppError("INVALID_MODEL", "A chat model is required for LIVE workforce execution.", 400)
    hit = _model_allowlist_map(eff).get(raw.lower())
    if hit is None:
        raise AppError(
            "INVALID_MODEL",
            f"Model '{raw}' is not in the administrator allowlist (platform fast/strong or priced models).",
            400,
        )
    return hit


def _resolve_model(eff: Any, requested: str | None, *, task_key: str | None = None) -> str:
    """Resolve model for a workforce task; validate against allowlist."""
    if requested:
        return _assert_model_allowed(eff, requested)
    capability = _TASK_CAPABILITY.get(task_key or "", "default")
    wf = eff.workforce_models or {}
    for key in (capability, "default"):
        if wf.get(key):
            return _assert_model_allowed(eff, str(wf[key]))
    models = eff.models or {}
    tier = _CAPABILITY_TIER.get(capability, "fast")
    fallback = str(models.get(tier) or models.get("fast") or models.get("strong") or "gpt-4o-mini")
    return _assert_model_allowed(eff, fallback)


def _map_live_provider_error(exc: Exception) -> AppError:
    if isinstance(exc, AppError):
        mapping = {
            "AI_AUTH_FAILED": "PROVIDER_AUTH_FAILED",
            "AI_RATE_LIMIT": "PROVIDER_RATE_LIMITED",
            "AI_QUOTA_EXHAUSTED": "PROVIDER_QUOTA_EXHAUSTED",
            "AI_TIMEOUT": "PROVIDER_TIMEOUT",
            "AI_UNAVAILABLE": "PROVIDER_UNAVAILABLE",
            "AI_DISABLED": "AI_DISABLED",
            "PROVIDER_INVALID_RESPONSE": "PROVIDER_INVALID_RESPONSE",
            "PROVIDER_UNSUPPORTED": "PROVIDER_UNSUPPORTED",
            "INVALID_MODEL_OUTPUT": "PROVIDER_INVALID_RESPONSE",
        }
        code = mapping.get(exc.code, exc.code)
        return AppError(code, exc.message, getattr(exc, "status_code", 502))
    return AppError("PROVIDER_UNAVAILABLE", "LIVE provider call failed.", 502)


def _complete_live(db: Session, req: ProviderRequest, reservation: AiBudgetReservation) -> ProviderResponse:
    from backend.app.services import ai_service
    from backend.app.services.platform_settings_service import get_effective_ai

    _assert_live_gates(db, req)
    if req.candidate_user_id is not None:
        from backend.app.services import ai_workforce_router as router

        # Enforce consent / mode / candidate budget with billable=True.
        router.authorize(
            db,
            candidate_user_id=req.candidate_user_id,
            intent="workforce.worker_execute",
            billable=True,
            require_consent=True,
        )
    eff = get_effective_ai(db)
    model = _resolve_model(eff, req.model, task_key=req.task_key)
    try:
        # Prefer multi-provider failover; model may be overridden per primary when empty.
        parsed = ai_service.complete_json_messages_failover(
            db,
            model=model,
            messages=list(req.messages),
            temperature=0.2,
            max_tokens=1500,
            timeout_seconds=min(float(req.timeout_seconds or 30.0), 60.0),
        )
    except Exception as exc:
        # Fail closed — never substitute mock content for a LIVE failure.
        raise _map_live_provider_error(exc) from exc
    if not isinstance(parsed, dict):
        raise AppError("PROVIDER_INVALID_RESPONSE", "LIVE provider returned a non-object JSON payload.", 502)
    if parsed.get("fabricated") is True:
        raise AppError("FABRICATED_CONTENT", "Provider marked content as fabricated; rejecting LIVE output.", 422)
    content = _validate_schema(parsed, req.response_schema)
    last = ai_service.last_call()
    used_model = (last.model if last and last.model else None) or model
    prompt_tokens = int((last.prompt_tokens if last else None) or max(1, len(json.dumps(req.messages)) // 4))
    completion_tokens = int((last.completion_tokens if last else None) or max(1, len(json.dumps(content)) // 4))
    estimated = ai_service.estimate_cost_usd(used_model, prompt_tokens, completion_tokens)
    if estimated is None:
        raise AppError(
            "BUDGET_UNSAFE",
            "LIVE request completed but cost could not be estimated safely from usage; refusing reconciliation.",
            502,
        )
    cost = float(estimated)
    used_provider = (last.provider if last and last.provider else None) or eff.provider
    usage = AiProviderUsage(
        candidate_user_id=req.candidate_user_id,
        workflow_id=req.workflow_id,
        task_id=req.task_id,
        mode=ProviderMode.LIVE.value,
        provider=used_provider,
        model=used_model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost,
        billable=True,
    )
    db.add(usage)
    release_reservation(db, reservation.id, consumed_usd=cost)
    db.flush()
    return ProviderResponse(
        mode=ProviderMode.LIVE,
        provider=used_provider,
        model=used_model,
        content=content,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost,
        billable=True,
        reservation_id=reservation.id,
    )


def complete_structured(db: Session, req: ProviderRequest) -> ProviderResponse:
    """Gateway entry. LIVE uses shared platform OpenAI credentials; never silent-mock on LIVE failure."""
    mode = resolve_mode()
    reservation = reserve_budget(
        db,
        amount_usd=0.0 if mode != ProviderMode.LIVE else max(0.01, float(req.estimated_cost_usd or 0.01)),
        candidate_user_id=req.candidate_user_id,
        purpose=req.task_key,
    )
    try:
        if mode == ProviderMode.LIVE:
            return _complete_live(db, req, reservation)

        mock_fn = _TASK_MOCKS.get(req.task_key, _mock_chat)
        raw = mock_fn(req.messages)
        content = _validate_schema(raw, req.response_schema)
        prompt_tokens = max(1, len(json.dumps(req.messages)) // 4)
        completion_tokens = max(1, len(json.dumps(content)) // 4)
        provider_name = "test-fixture" if mode == ProviderMode.TEST else "mock"
        usage = AiProviderUsage(
            candidate_user_id=req.candidate_user_id,
            workflow_id=req.workflow_id,
            task_id=req.task_id,
            mode=mode.value,
            provider=provider_name,
            model=req.model or f"{provider_name}-deterministic-1",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=0.0,
            billable=False,
        )
        db.add(usage)
        release_reservation(db, reservation.id, consumed_usd=0.0)
        db.flush()
        return ProviderResponse(
            mode=mode,
            provider=provider_name,
            model=usage.model,
            content=content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=0.0,
            billable=False,
            reservation_id=reservation.id,
        )
    except Exception:
        release_reservation(db, reservation.id, consumed_usd=0.0)
        raise


def month_usage_summary(db: Session, *, candidate_user_id: uuid.UUID | None = None) -> dict[str, Any]:
    """Aggregate billable + non-billable usage for admin/IA views (no secrets)."""
    spent = _month_spend(db, candidate_user_id=candidate_user_id)
    reserved = _open_reservations(db)
    q = select(AiProviderUsage).where(
        AiProviderUsage.created_at >= datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0),
    )
    if candidate_user_id is not None:
        q = q.where(AiProviderUsage.candidate_user_id == candidate_user_id)
    rows = db.scalars(q.order_by(AiProviderUsage.created_at.desc()).limit(50)).all()
    by_worker: dict[str, float] = {}
    for row in rows:
        # purpose-like grouping via model/mode; worker not stored — group by mode+model
        key = f"{row.mode}:{row.model}"
        by_worker[key] = by_worker.get(key, 0.0) + float(row.cost_usd or 0)
    return {
        "month_spend_usd": spent,
        "open_reservations_usd": reserved,
        "global_budget_usd_monthly": float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0),
        "remaining_budget_usd": max(0.0, float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0) - spent - reserved),
        "recent": [
            {
                "id": str(r.id),
                "mode": r.mode,
                "provider": r.provider,
                "model": r.model,
                "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens,
                "cost_usd": float(r.cost_usd or 0),
                "billable": bool(r.billable),
                "candidate_user_id": str(r.candidate_user_id) if r.candidate_user_id else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "by_mode_model": by_worker,
    }


def artifact_hash(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
