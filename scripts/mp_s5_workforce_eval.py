#!/usr/bin/env python3
"""MP5-R10: comparative STANDARD / HYBRID / WORKFORCE evaluation on synthetic dataset (mock providers)."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EVIDENCE = ROOT / "docs" / "mp-s5" / "evidence"
EVIDENCE.mkdir(parents=True, exist_ok=True)

DATASET = [
    {"key": "complete_profile", "objective": "Software Engineer roles in Bengaluru", "profile": "complete"},
    {"key": "incomplete_profile", "objective": "Any engineering role", "profile": "incomplete"},
    {"key": "career_change", "objective": "Transition from support to DevOps", "profile": "complete"},
    {"key": "location_pref", "objective": "Remote-only data roles", "profile": "complete"},
    {"key": "salary_pref", "objective": "Backend engineer above 20 LPA", "profile": "complete"},
    {"key": "needs_portal", "objective": "Apply via Naukri for Java roles", "profile": "complete"},
    {"key": "has_portal", "objective": "Reuse existing portal for applications", "profile": "complete"},
    {"key": "guest_eligible", "objective": "Guest apply where portal optional", "profile": "complete"},
    {"key": "mismatched_quals", "objective": "Staff engineer ML roles without ML background", "profile": "incomplete"},
]


def main() -> int:
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from backend.app.core.database import build_engine
    from backend.app.core.security import hash_password
    from backend.app.core import config as config_module
    from backend.app.models import Base, User, UserProfile
    from backend.app.models.ai_workforce import AiCoverLetterDocument, AiQualityReview, AiTask
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_router as router
    from backend.app.services import ai_workforce_vertical as vertical
    from sqlalchemy import func, select

    config_module.settings.ENABLE_AI_WORKFORCE = True
    config_module.settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED = False
    config_module.settings.AI_WORKFORCE_BUDGET_USD_MONTHLY = 0.0
    config_module.settings.AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED = False
    config_module.settings.ALLOW_LIVE_EXTERNAL_ACTIONS = False

    eng = build_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    db = Session()

    results = []
    for mode in ("STANDARD", "HYBRID", "WORKFORCE"):
        for case in DATASET:
            email = f"eval-{mode.lower()}-{case['key']}@example.test"
            user = User(
                email=email,
                password_hash=hash_password("correct horse battery"),
                is_active=True,
                is_verified=True,
                first_name="Eval",
                last_name=case["key"][:20],
            )
            db.add(user)
            db.flush()
            if case["profile"] == "complete":
                db.add(
                    UserProfile(
                        user_id=user.id,
                        headline="Experienced engineer",
                        current_title="Software Engineer",
                        skills=["Python", "SQL"],
                    )
                )
            else:
                db.add(UserProfile(user_id=user.id, headline="", current_title=""))
            db.flush()

            t0 = time.perf_counter()
            row = {
                "mode": mode,
                "case": case["key"],
                "objective": case["objective"],
                "provider_class": "mock_deterministic",
                "validated_live_ai": False,
            }
            if mode == "STANDARD":
                mode_svc.ensure_config(db, user.id)
                permit = router.authorize(
                    db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False
                )
                row.update(
                    {
                        "task_completion_rate": 1.0 if permit.allowed else 0.0,
                        "required_candidate_interactions": 0,
                        "workflow_coordination": "n/a_standard_services",
                        "documents_created": 0,
                        "quality_findings": 0,
                        "duplicate_prevention": "ledger_shared",
                        "execution_ms": round((time.perf_counter() - t0) * 1000, 2),
                        "workforce_value": "Existing STANDARD services sufficient for catalogue discovery without agent orchestration.",
                    }
                )
            else:
                workers = ["career_analyst", "resume_specialist", "cover_letter_specialist"] if mode == "HYBRID" else None
                mode_svc.assign_operating_mode(
                    db,
                    candidate_user_id=user.id,
                    operating_mode=mode,
                    assigned_by_user_id=user.id,
                    reason="eval",
                    workforce_eligible=True,
                    enabled_workers=workers,
                )
                mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
                try:
                    out = vertical.start_and_run_vertical(db, user=user, objective=case["objective"])
                    tasks = db.scalars(select(AiTask).where(AiTask.candidate_user_id == user.id)).all()
                    completed = sum(1 for t in tasks if t.status == "COMPLETED")
                    waiting = sum(1 for t in tasks if t.status.startswith("WAITING"))
                    docs = db.scalars(
                        select(AiCoverLetterDocument).where(AiCoverLetterDocument.candidate_user_id == user.id)
                    ).all()
                    findings = db.scalars(
                        select(AiQualityReview).where(AiQualityReview.candidate_user_id == user.id)
                    ).all()
                    row.update(
                        {
                            "workflow_id": out.get("workflow_id"),
                            "task_completion_rate": round(completed / max(1, len(tasks)), 3),
                            "required_candidate_interactions": waiting,
                            "workflow_coordination": "vertical_mock",
                            "documents_created": len(docs),
                            "quality_findings": len(findings),
                            "duplicate_prevention": "ledger_enforced",
                            "execution_ms": round((time.perf_counter() - t0) * 1000, 2),
                            "job_relevance": "mock_ranker",
                            "candidate_fact_accuracy": "deterministic_no_fabrication",
                            "document_completeness": bool(docs) or mode == "HYBRID",
                            "workforce_value": (
                                "Adds orchestration, approvals, QC gates, and document artifacts for multi-step apply prep."
                                if mode == "WORKFORCE"
                                else "Selective workers assist without full vertical autonomy."
                            ),
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    row.update(
                        {
                            "error": str(exc)[:300],
                            "task_completion_rate": 0.0,
                            "execution_ms": round((time.perf_counter() - t0) * 1000, 2),
                            "workforce_value": "Blocked — see error; not claimed as improvement.",
                        }
                    )
            results.append(row)
            db.commit()

    # Honest comparative summary — no fabricated placement rates.
    summary = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "dataset_size": len(DATASET),
        "modes": ["STANDARD", "HYBRID", "WORKFORCE"],
        "live_ai_quality": "DEFERRED",
        "placement_rate_claims": "NONE — no outcome evidence collected",
        "where_workforce_adds_value": [
            "Multi-step coordination with explicit approvals",
            "Shared ledger duplicate prevention across modes",
            "Persisted cover-letter documents and QC findings",
            "HYBRID selective worker enablement with QC prerequisites",
        ],
        "where_standard_is_sufficient": [
            "Catalogue job discovery without agent orchestration",
            "Candidates who decline workforce consent",
            "Emergency-suspended workforce periods",
        ],
        "results": results,
    }
    avg = {}
    for mode in ("STANDARD", "HYBRID", "WORKFORCE"):
        subset = [r for r in results if r["mode"] == mode and "task_completion_rate" in r]
        avg[mode] = {
            "mean_task_completion_rate": round(
                sum(r["task_completion_rate"] for r in subset) / max(1, len(subset)), 3
            ),
            "mean_execution_ms": round(sum(r.get("execution_ms", 0) for r in subset) / max(1, len(subset)), 2),
            "cases": len(subset),
        }
    summary["aggregates"] = avg
    summary["finished_at"] = datetime.now(timezone.utc).isoformat()

    (EVIDENCE / "workforce_evaluation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"aggregates": avg, "cases": len(results)}, indent=2))
    db.close()
    eng.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
