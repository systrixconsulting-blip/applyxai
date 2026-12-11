#!/usr/bin/env python3
"""Seed disposable applyxainew_test with synthetic MP-S5 records for backup/restore and eval."""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Never inherit paid/live settings for seeding.
os.environ.setdefault("ENABLE_AI_WORKFORCE", "true")
os.environ.setdefault("AI_WORKFORCE_LIVE_PROVIDER_ENABLED", "false")
os.environ.setdefault("AI_WORKFORCE_BUDGET_USD_MONTHLY", "0")
os.environ.setdefault("ALLOW_LIVE_EXTERNAL_ACTIONS", "false")
os.environ.setdefault("APP_ENV", "development")

DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://applyxai:applyxai@127.0.0.1:5435/applyxainew_test",
)
if "applyxainew_dev" in DB_URL or "applyxai_pro" in DB_URL.lower():
    raise SystemExit("Refusing to seed development or Pro databases.")


def main() -> int:
    from sqlalchemy.orm import sessionmaker

    from backend.app.core.database import build_engine
    from backend.app.core.security import hash_password
    from backend.app.models import (
        StaffAssignmentStatus,
        StaffCandidateAssignment,
        StaffMember,
        StaffMemberRole,
        StaffMemberStatus,
        User,
        UserProfile,
    )
    from backend.app.models.ai_workforce import (
        AiCandidateGoal,
        AiCandidateMemory,
        AiCoverLetterDocument,
        AiSharedExecutionLedger,
        AiAuditEvent,
    )
    from backend.app.services import ai_workforce_ledger as ledger
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_vertical as vertical
    from backend.app.services.ai_workforce_registry import ensure_registry

    engine = build_engine(DB_URL)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = Session()
    try:
        ensure_registry(db)
        password = hash_password("SyntheticTest!ChangeMe")

        def ensure_user(email: str, *, admin: bool = False) -> User:
            from sqlalchemy import select

            from backend.app.models import SearchConfig

            u = db.scalar(select(User).where(User.email == email))
            if u is None:
                u = User(
                    email=email,
                    password_hash=password,
                    is_active=True,
                    is_verified=True,
                    is_admin=admin,
                    first_name="Synthetic",
                    last_name=email.split("@")[0][:20],
                )
                db.add(u)
                db.flush()
                db.add(UserProfile(user_id=u.id, headline="Synthetic profile", current_title="Engineer"))
                db.flush()
            else:
                if admin:
                    u.is_admin = True
                    db.flush()
            # Skip onboarding gate: preferences.search.configured must be true for /app routes.
            if db.scalar(select(SearchConfig).where(SearchConfig.user_id == u.id)) is None:
                db.add(
                    SearchConfig(
                        user_id=u.id,
                        keywords=["Software Engineer"],
                        location="Bengaluru",
                        easy_apply_only=False,
                        experience_level=["Mid-Senior level"],
                        job_type=["Full-time"],
                        on_site=["Remote"],
                    )
                )
                db.flush()
            return u

        cand = ensure_user("mp5.candidate@example.test")
        cand2 = ensure_user("mp5.candidate2@example.test")
        agent = ensure_user("mp5.agent@example.test")
        unauth = ensure_user("mp5.unauth.agent@example.test")
        admin = ensure_user("mp5.admin@example.test", admin=True)

        for staff_user in (agent, unauth):
            from sqlalchemy import select

            existing = db.scalar(select(StaffMember).where(StaffMember.user_id == staff_user.id))
            if existing is None:
                db.add(
                    StaffMember(
                        user_id=staff_user.id,
                        role=StaffMemberRole.INTERNAL_AGENT,
                        status=StaffMemberStatus.ACTIVE,
                    )
                )
        db.flush()

        from sqlalchemy import select

        if db.scalar(
            select(StaffCandidateAssignment).where(
                StaffCandidateAssignment.staff_user_id == agent.id,
                StaffCandidateAssignment.candidate_user_id == cand.id,
            )
        ) is None:
            db.add(
                StaffCandidateAssignment(
                    staff_user_id=agent.id,
                    candidate_user_id=cand.id,
                    status=StaffAssignmentStatus.ACTIVE,
                )
            )
        db.flush()

        mode_svc.assign_operating_mode(
            db,
            candidate_user_id=cand.id,
            operating_mode="WORKFORCE",
            assigned_by_user_id=agent.id,
            reason="synthetic seed",
            workforce_eligible=True,
        )
        mode_svc.set_candidate_consent(db, candidate_user_id=cand.id, granted=True)
        mode_svc.ensure_config(db, cand2.id)  # remains STANDARD

        db.add(
            AiCandidateGoal(
                candidate_user_id=cand.id,
                title="Software Engineer search",
                summary="Synthetic career objective: Software Engineer roles",
                status="active",
                provenance="synthetic_seed",
            )
        )
        existing_mem = db.scalar(
            select(AiCandidateMemory).where(
                AiCandidateMemory.candidate_user_id == cand.id,
                AiCandidateMemory.memory_key == "preference.location",
            )
        )
        if existing_mem is None:
            db.add(
                AiCandidateMemory(
                    candidate_user_id=cand.id,
                    memory_key="preference.location",
                    memory_kind="preference",
                    value_json={"city": "Bengaluru"},
                    provenance="synthetic_seed",
                )
            )
        db.add(
            AiCoverLetterDocument(
                candidate_user_id=cand.id,
                title="Synthetic cover letter",
                company="Acme",
                job_title="Software Engineer",
                body="Dear hiring team,\n\nVerified synthetic letter.\n",
                version=1,
                status="pending_review",
                artifact_hash=("a" * 64),
                provenance="synthetic_seed",
                content_json={"fabricated": False},
            )
        )
        claim = ledger.claim(
            db,
            candidate_user_id=cand.id,
            action_kind="portal_registration",
            resource_key="mock:naukri",
            idempotency_key="synthetic:reg:1",
            owner_system="WORKFORCE",
        )
        ledger.complete(db, claim, fencing_token=claim.fencing_token, evidence={"synthetic": True})
        db.add(
            AiAuditEvent(
                candidate_user_id=cand.id,
                actor_type="system",
                event_type="synthetic.seed",
                detail_json={"ok": True},
            )
        )
        db.flush()

        result = vertical.start_and_run_vertical(
            db, user=cand, objective="Synthetic objective for Software Engineer roles"
        )
        db.commit()
        print(
            {
                "candidate": str(cand.id),
                "candidate2": str(cand2.id),
                "agent": str(agent.id),
                "unauth_agent": str(unauth.id),
                "admin": str(admin.id),
                "workflow_id": result.get("workflow_id"),
                "database": DB_URL.split("/")[-1],
            }
        )
        return 0
    except Exception as exc:
        db.rollback()
        print(f"SEED_FAILED: {exc}", file=sys.stderr)
        raise
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
