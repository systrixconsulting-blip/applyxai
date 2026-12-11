#!/usr/bin/env python3
"""Prepare a non-billable synthetic WORKFORCE pilot candidate.

Does NOT enable live flags or non-zero budgets.
Does NOT call OpenAI.
Stops at the owner authorization gate for proposed USD 5 pilot budget.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("ENABLE_AI_WORKFORCE", "true")
os.environ.setdefault("AI_WORKFORCE_LIVE_PROVIDER_ENABLED", "false")
os.environ.setdefault("AI_WORKFORCE_BUDGET_USD_MONTHLY", "0")
os.environ.setdefault("AI_WORKFORCE_SCHEDULES_ENABLED", "false")
os.environ.setdefault("AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED", "false")
os.environ.setdefault("AI_WORKFORCE_EMAIL_ACCESS_ENABLED", "false")
os.environ.setdefault("AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED", "false")
os.environ.setdefault("ALLOW_LIVE_EXTERNAL_ACTIONS", "false")
os.environ.setdefault("AI_WORKFORCE_PROVIDER_MODE", "MOCK")


def main() -> int:
    from backend.app.core.database import SessionLocal
    from backend.app.core.security import hash_password
    from backend.app.models import User
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services.ai_workforce_registry import WORKER_SPECS, ensure_registry
    from backend.app.services import ai_workforce_provider as provider
    from sqlalchemy import select

    email = os.environ.get("PILOT_CANDIDATE_EMAIL", "mp5.live.pilot@example.test")
    db = SessionLocal()
    try:
        ensure_registry(db)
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
            reason="Non-billable live-OpenAI pilot prep (budget remains 0)",
            enabled_workers=workers,
            workforce_eligible=True,
            candidate_budget_usd_monthly=0.0,
        )
        mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
        db.commit()

        snap = provider.provider_runtime_snapshot(db)
        report = {
            "pilot_candidate_email": email,
            "candidate_user_id": str(user.id),
            "operating_mode": cfg.operating_mode,
            "enabled_workers": workers,
            "worker_count": len(workers),
            "candidate_budget_usd_monthly": float(cfg.candidate_budget_usd_monthly or 0),
            "consent_state": cfg.consent_state,
            "provider_snapshot": {
                "execution_mode": snap.get("execution_mode"),
                "live_flag": snap.get("live_flag"),
                "global_budget_usd_monthly": snap.get("global_budget_usd_monthly"),
                "workforce_compatible": snap.get("workforce_compatible"),
                "platform_provider": snap.get("platform_provider"),
                "platform_ai_configured": snap.get("platform_ai_configured"),
            },
            "external_actions": {
                "portal_creation": False,
                "outbound_email": False,
                "allow_live_external_actions": False,
                "schedules": False,
            },
            "proposed_owner_authorization": {
                "ENABLE_AI_WORKFORCE": True,
                "AI_WORKFORCE_LIVE_PROVIDER_ENABLED": True,
                "AI_WORKFORCE_BUDGET_USD_MONTHLY": 5.0,
                "candidate_budget_usd_monthly": 5.0,
                "note": "PROPOSED ONLY — not applied by this script. Explicit owner approval required before spend.",
            },
            "billable_requests_executed": False,
            "status": "PILOT_PREP_READY_AWAITING_OWNER_BUDGET_AUTH",
        }
        out = ROOT / "docs" / "mp-s5" / "evidence" / "live_openai_pilot_prep.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
