#!/usr/bin/env python3
"""Owner-authorized live OpenAI pilot activation (local).

- Reuses platform encrypted OpenAI key (no second key).
- Sets pilot candidate WORKFORCE + USD 5 candidate budget.
- Keeps live portals/email/schedules/monetization OFF.
- Optionally runs one tiny billable connectivity check (--ping).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ping", action="store_true", help="Run one tiny billable LIVE connectivity call")
    args = parser.parse_args()

    from backend.app.core.config import get_settings
    from backend.app.core.database import SessionLocal
    from backend.app.core.security import hash_password
    from backend.app.models import User
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_provider as provider
    from backend.app.services.ai_workforce_registry import WORKER_SPECS, ensure_registry
    from backend.app.services.platform_settings_service import get_effective_ai
    from sqlalchemy import select

    get_settings.cache_clear()
    settings = get_settings()

    report: dict = {
        "authorized_by": "owner_chat_2026-12-08",
        "proposed_budget_usd": 5.0,
        "flags": {
            "ENABLE_AI_WORKFORCE": bool(settings.ENABLE_AI_WORKFORCE),
            "AI_WORKFORCE_LIVE_PROVIDER_ENABLED": bool(settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED),
            "AI_WORKFORCE_BUDGET_USD_MONTHLY": float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY),
            "AI_WORKFORCE_SCHEDULES_ENABLED": bool(settings.AI_WORKFORCE_SCHEDULES_ENABLED),
            "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED": bool(settings.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED),
            "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED": bool(settings.AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED),
            "ALLOW_LIVE_EXTERNAL_ACTIONS": bool(settings.ALLOW_LIVE_EXTERNAL_ACTIONS),
            "ENABLE_MONETIZATION_CHECKOUT_V2": bool(settings.ENABLE_MONETIZATION_CHECKOUT_V2),
        },
    }

    if not settings.ENABLE_AI_WORKFORCE or not settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED:
        report["status"] = "FLAGS_NOT_ENABLED"
        _write(report)
        print(json.dumps(report, indent=2))
        return 2
    if float(settings.AI_WORKFORCE_BUDGET_USD_MONTHLY or 0) < 5.0 - 1e-9:
        report["status"] = "BUDGET_BELOW_PILOT"
        _write(report)
        print(json.dumps(report, indent=2))
        return 2

    db = SessionLocal()
    try:
        eff = get_effective_ai(db)
        report["platform_ai"] = {
            "enabled": eff.enabled,
            "configured": eff.configured,
            "provider": eff.provider,
            "base_url": eff.base_url,
            "models": eff.models,
            "api_key_len": len(eff.api_key or ""),
            # never print key
        }
        if not (eff.enabled and eff.configured and eff.provider in {"openai", "openai_compatible"}):
            report["status"] = "PLATFORM_AI_NOT_READY"
            _write(report)
            print(json.dumps(report, indent=2))
            return 3

        ensure_registry(db)
        email = "mp5.live.pilot@example.test"
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                password_hash=hash_password("correct horse battery staple"),
                is_active=True,
                is_verified=True,
                first_name="Pilot",
                last_name="Candidate",
            )
            db.add(user)
            db.flush()

        workers = [w["worker_key"] for w in WORKER_SPECS]
        cfg = mode_svc.assign_operating_mode(
            db,
            candidate_user_id=user.id,
            operating_mode="WORKFORCE",
            assigned_by_user_id=user.id,
            reason="Owner-authorized live OpenAI pilot USD5",
            enabled_workers=workers,
            workforce_eligible=True,
            candidate_budget_usd_monthly=5.0,
        )
        mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
        db.commit()

        snap = provider.provider_runtime_snapshot(db)
        report["pilot"] = {
            "email": email,
            "candidate_user_id": str(user.id),
            "operating_mode": cfg.operating_mode,
            "candidate_budget_usd_monthly": float(cfg.candidate_budget_usd_monthly or 0),
            "consent_state": cfg.consent_state,
            "workers": workers,
        }
        report["provider_snapshot"] = {
            "execution_mode": snap.get("execution_mode"),
            "live_flag": snap.get("live_flag"),
            "global_budget_usd_monthly": snap.get("global_budget_usd_monthly"),
            "remaining_budget_usd": snap.get("remaining_budget_usd"),
            "workforce_compatible": snap.get("workforce_compatible"),
            "platform_provider": snap.get("platform_provider"),
        }

        ping = None
        if args.ping:
            # One tiny LIVE call — billable against the USD 5 ceiling.
            resp = provider.complete_structured(
                db,
                provider.ProviderRequest(
                    task_key="career_analyst_chat",
                    messages=[
                        {"role": "system", "content": "Respond with a short JSON object only."},
                        {"role": "user", "content": "Pilot connectivity check. Confirm verified_only true."},
                    ],
                    response_schema={
                        "required": ["reply"],
                        "properties": {"reply": {"type": "string"}, "verified_only": {"type": "string"}},
                    },
                    candidate_user_id=user.id,
                    estimated_cost_usd=0.02,
                ),
            )
            db.commit()
            ping = {
                "mode": resp.mode.value,
                "provider": resp.provider,
                "model": resp.model,
                "billable": resp.billable,
                "cost_usd": resp.cost_usd,
                "prompt_tokens": resp.prompt_tokens,
                "completion_tokens": resp.completion_tokens,
                "reply_preview": str((resp.content or {}).get("reply") or "")[:160],
            }
            report["usage_after_ping"] = provider.month_usage_summary(db)

        report["ping"] = ping
        report["status"] = "LIVE_PILOT_ENABLED" if snap.get("execution_mode") == "LIVE" else "FLAGS_SET_BUT_MODE_NOT_LIVE"
        _write(report)
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "LIVE_PILOT_ENABLED" else 4
    finally:
        db.close()


def _write(report: dict) -> None:
    out = ROOT / "docs" / "mp-s5" / "evidence" / "live_openai_pilot_activation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
