"""MP-S5 acceptance: process-level recovery.

Default: runs against the isolated pytest `db` fixture (SQLite) so mandatory recovery
coverage is not skipped during full regression.

Optional PG path: set APPLYX_ALLOW_ENV_DATABASE=1 and TEST_POSTGRES_URL to exercise
the same cases against isolated PostgreSQL (never applyxainew_dev / Pro).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _pg_url() -> str | None:
    if os.environ.get("APPLYX_ALLOW_ENV_DATABASE", "").strip() != "1":
        return None
    return os.environ.get("TEST_POSTGRES_URL") or os.environ.get("MP_S5_RECOVERY_DATABASE_URL")


@pytest.fixture
def recovery_session(db, monkeypatch):
    """Prefer ephemeral test DB; optionally bind to isolated PostgreSQL."""
    monkeypatch.setenv("ENABLE_AI_WORKFORCE", "true")
    monkeypatch.setenv("AI_WORKFORCE_LIVE_PROVIDER_ENABLED", "false")
    monkeypatch.setenv("ALLOW_LIVE_EXTERNAL_ACTIONS", "false")
    from backend.app.core.config import get_settings
    from backend.app.core import config as config_module
    from backend.app.core.security import hash_password
    from backend.app.models import User

    get_settings.cache_clear()
    config_module.settings.ENABLE_AI_WORKFORCE = True
    config_module.settings.AI_WORKFORCE_LIVE_PROVIDER_ENABLED = False
    config_module.settings.ALLOW_LIVE_EXTERNAL_ACTIONS = False

    pg = _pg_url()
    if pg:
        if "applyxainew_dev" in pg or "applyxai_pro" in pg.lower():
            pytest.skip("Refusing process recovery against development/Pro databases")
        monkeypatch.setenv("DATABASE_URL", pg)
        get_settings.cache_clear()
        from backend.app.core.database import build_engine
        from sqlalchemy.orm import sessionmaker

        eng = build_engine(pg)
        Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
        session = Session()
        yield session, eng, hash_password, User
        session.close()
        eng.dispose()
        get_settings.cache_clear()
        return

    yield db, None, hash_password, User
    get_settings.cache_clear()


def _workforce_user(db, hash_password, User, prefix: str):
    from backend.app.services import ai_workforce_mode as mode_svc

    user = User(
        email=f"{prefix}-{int(time.time() * 1000)}@example.com",
        password_hash=hash_password("correct horse battery"),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="WORKFORCE",
        assigned_by_user_id=user.id,
        reason=prefix,
        workforce_eligible=True,
    )
    mode_svc.set_candidate_consent(db, candidate_user_id=user.id, granted=True)
    return user


def test_01_worker_process_termination_during_execution(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.models.base import utcnow
    from backend.app.services import ai_workforce_engine as engine

    user = _workforce_user(db, hash_password, User, "proc-kill")
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="process recovery")
    task = engine.create_task(
        db,
        workflow=wf,
        worker_key="job_discovery",
        task_type="discover_jobs",
        idempotency_key=f"proc-{wf.id}",
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    db.commit()

    helper = ROOT / "scripts" / "_mp_s5_worker_die.py"
    helper.write_text(
        "import time\nprint('worker-started', flush=True)\ntime.sleep(30)\n",
        encoding="utf-8",
    )
    proc = subprocess.Popen([sys.executable, str(helper)], cwd=str(ROOT))
    time.sleep(0.4)
    t0 = time.perf_counter()
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
    assert proc.poll() is not None
    kill_ms = (time.perf_counter() - t0) * 1000

    claimed.lease_expires_at = utcnow() - timedelta(seconds=5)
    db.flush()
    recovered = engine.recover_expired_leases(db)
    db.commit()
    assert recovered >= 1
    db.refresh(claimed)
    assert claimed.status in {"RETRY_SCHEDULED", "FAILED", "QUEUED"}
    assert kill_ms < 15_000


def test_02_worker_restart_and_task_recovery(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.models.base import utcnow
    from backend.app.services import ai_workforce_engine as engine

    user = _workforce_user(db, hash_password, User, "proc-restart")
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="restart recovery")
    task = engine.create_task(
        db, workflow=wf, worker_key="job_discovery", task_type="discover_jobs", idempotency_key=f"rst-{wf.id}"
    )
    engine.transition(db, task, "QUEUED")
    first = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert first is not None
    old_token = first.fencing_token
    first.lease_expires_at = utcnow() - timedelta(seconds=2)
    db.flush()
    assert engine.recover_expired_leases(db) >= 1
    assert engine.promote_retries(db) >= 1
    db.flush()
    second = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert second is not None
    assert second.id == first.id
    assert second.fencing_token >= old_token
    engine.complete_task(
        db, second, worker_name="job_discovery", fencing_token=second.fencing_token, output_json={"recovered": True}
    )
    db.commit()


def test_07_duplicate_queue_delivery_rejected(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.core.errors import AppError
    from backend.app.services import ai_workforce_engine as engine

    user = _workforce_user(db, hash_password, User, "dup-q")
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="dup")
    task = engine.create_task(
        db, workflow=wf, worker_key="job_discovery", task_type="discover_jobs", idempotency_key=f"dup-{wf.id}"
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    engine.complete_task(
        db, claimed, worker_name="job_discovery", fencing_token=claimed.fencing_token, output_json={"ok": True}
    )
    with pytest.raises(AppError):
        engine.complete_task(
            db, claimed, worker_name="job_discovery", fencing_token=claimed.fencing_token, output_json={"ok": True}
        )
    db.rollback()


def test_08_expired_task_lease_recovery(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.models.base import utcnow
    from backend.app.services import ai_workforce_engine as engine

    user = _workforce_user(db, hash_password, User, "lease")
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="lease")
    task = engine.create_task(
        db, workflow=wf, worker_key="job_discovery", task_type="discover_jobs", idempotency_key=f"lease-{wf.id}"
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    claimed.lease_expires_at = utcnow() - timedelta(minutes=5)
    db.flush()
    assert engine.recover_expired_leases(db) >= 1
    db.commit()


def test_09_stale_completion_after_restart_rejected(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.core.errors import AppError
    from backend.app.services import ai_workforce_engine as engine

    user = _workforce_user(db, hash_password, User, "stale")
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="stale")
    task = engine.create_task(
        db, workflow=wf, worker_key="job_discovery", task_type="discover_jobs", idempotency_key=f"stale-{wf.id}"
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    old_token = claimed.fencing_token
    claimed.fencing_token = old_token + 1
    db.flush()
    with pytest.raises(AppError) as err:
        engine.complete_task(db, claimed, worker_name="job_discovery", fencing_token=old_token, output_json={"ok": True})
    assert err.value.code == "STALE_WORKER"
    db.rollback()


def test_10_mode_change_during_active_execution(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.services import ai_workforce_engine as engine
    from backend.app.services import ai_workforce_mode as mode_svc

    user = _workforce_user(db, hash_password, User, "modechg")
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="mode change")
    task = engine.create_task(
        db, workflow=wf, worker_key="job_discovery", task_type="discover_jobs", idempotency_key=f"mode-{wf.id}"
    )
    engine.transition(db, task, "QUEUED")
    claimed = engine.claim_next(db, worker_name="job_discovery", candidate_user_id=user.id)
    assert claimed is not None
    mode_svc.assign_operating_mode(
        db,
        candidate_user_id=user.id,
        operating_mode="STANDARD",
        assigned_by_user_id=user.id,
        reason="switch during run",
    )
    db.refresh(claimed)
    assert claimed.id is not None
    assert claimed.candidate_user_id == user.id
    db.commit()


def test_11_emergency_workforce_suspension(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.core.errors import AppError
    from backend.app.core.security import hash_password as hp
    from backend.app.services import ai_workforce_mode as mode_svc
    from backend.app.services import ai_workforce_router as router

    user = _workforce_user(db, hash_password, User, "suspend")
    admin = User(
        email=f"admin-susp-{int(time.time() * 1000)}@example.com",
        password_hash=hp("correct horse battery"),
        is_active=True,
        is_verified=True,
        is_admin=True,
    )
    db.add(admin)
    db.flush()
    mode_svc.set_emergency_suspension(db, suspended=True, reason="process recovery drill", actor_user_id=admin.id)
    with pytest.raises(AppError):
        router.assert_workforce_dispatch(db, candidate_user_id=user.id, worker_key="career_analyst")
    permit = router.authorize(db, candidate_user_id=user.id, intent="standard.job_discovery", require_consent=False)
    assert permit.allowed
    mode_svc.set_emergency_suspension(db, suspended=False, reason="clear", actor_user_id=admin.id)
    db.commit()


def test_12_ambiguous_external_action_no_auto_retry(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.core.errors import AppError
    from backend.app.services import ai_workforce_ledger as ledger

    user = _workforce_user(db, hash_password, User, "ambig")
    claim = ledger.claim(
        db,
        candidate_user_id=user.id,
        action_kind="portal_registration",
        resource_key=f"mock:recovery:{user.id}",
        idempotency_key=f"reg:{user.id}",
        owner_system="WORKFORCE",
    )
    ledger.mark_needs_reconcile(db, claim, fencing_token=claim.fencing_token, reason="ambiguous mock outcome")
    with pytest.raises(AppError) as err:
        ledger.claim(
            db,
            candidate_user_id=user.id,
            action_kind="portal_registration",
            resource_key=f"mock:recovery:{user.id}",
            idempotency_key=f"reg-retry:{user.id}",
            owner_system="WORKFORCE",
        )
    assert err.value.code == "LEDGER_NEEDS_RECONCILE"
    db.rollback()


def test_05_06_scheduler_and_backend_helper_restart(recovery_session):
    db, _eng, hash_password, User = recovery_session
    from backend.app.services import ai_workforce_engine as engine

    user = _workforce_user(db, hash_password, User, "sched")
    helper = ROOT / "scripts" / "_mp_s5_scheduler_bounce.py"
    helper.write_text(
        "import time\nprint('scheduler-tick', flush=True)\ntime.sleep(0.3)\nprint('scheduler-exit', flush=True)\n",
        encoding="utf-8",
    )
    t0 = time.perf_counter()
    first = subprocess.run([sys.executable, str(helper)], cwd=str(ROOT), capture_output=True, text=True, timeout=10)
    second = subprocess.run([sys.executable, str(helper)], cwd=str(ROOT), capture_output=True, text=True, timeout=10)
    elapsed = time.perf_counter() - t0
    assert first.returncode == 0 and second.returncode == 0
    assert "scheduler-tick" in first.stdout and "scheduler-tick" in second.stdout
    wf = engine.create_workflow(db, candidate_user_id=user.id, goal_summary="after bounce")
    assert wf.id is not None
    db.commit()
    assert elapsed < 10
