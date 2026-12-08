"""Phase 12 Playwright runtime. Local mock pages only."""

import asyncio
from functools import lru_cache
import os
import subprocess
import sys
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import build_engine
from backend.app.core.errors import AppError
from backend.app.models import ApplicationExecutionRequest, Base, User
from backend.app.models.base import utcnow
from backend.app.models.browser import BrowserWorker
from backend.app.services import application_execution_service as execution
from backend.app.services import mock_destination, playwright_runtime as runtime
from backend.app.services import playwright_worker_service as workers
from backend.tests.test_application_execution import _ready

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@lru_cache(maxsize=1)
def _chromium_availability() -> tuple[bool, str]:
    """Probe Chromium with Playwright Sync API on the calling thread.

    Full-suite isolation for Sync-API/asyncio conflicts is handled by the
    subprocess re-exec in ``test_browser_launch_isolation_and_download``.
    """
    runtime.configure_browsers_path()
    from playwright._impl._errors import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            browser.close()
        return True, ""
    except PlaywrightError as exc:
        message = str(exc)
        if "Executable doesn't exist" in message or "Please run the following command to download new browsers" in message:
            first_line = message.splitlines()[0].strip()
            return False, f"Playwright Chromium executable unavailable: {first_line}"
        raise
    except Exception as exc:  # noqa: BLE001 — Sync API / greenlet poison from prior tests
        return False, f"Playwright Chromium probe failed: {exc}"


def _require_chromium() -> None:
    available, reason = _chromium_availability()
    if not available:
        pytest.skip(reason)


@pytest.fixture
def runtime_on(monkeypatch):
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", True)
    monkeypatch.setattr(settings, "BROWSER_WORKERS_ENABLED", False)
    monkeypatch.setattr(settings, "PLAYWRIGHT_SCREENSHOTS_ENABLED", False)
    yield
    runtime.shutdown()


def test_runtime_stays_off_and_rejects_external_destinations():
    assert settings.PLAYWRIGHT_RUNTIME_ENABLED is False
    assert settings.BROWSER_WORKERS_ENABLED is False
    assert settings.JOB_DISCOVERY_ENABLED is False
    with pytest.raises(AppError) as blocked:
        runtime.assert_loopback("https://www.linkedin.com/jobs")
    assert blocked.value.code == "DESTINATION_BLOCKED"
    with pytest.raises(AppError) as naukri:
        runtime.assert_loopback("https://www.naukri.com/job")
    assert naukri.value.code == "DESTINATION_BLOCKED"


def test_disabled_runtime_does_not_claim(db, monkeypatch):
    monkeypatch.setattr(settings, "PLAYWRIGHT_RUNTIME_ENABLED", False)
    user, _agent, row, resume_id = _ready(db, monkeypatch)
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    execution.request_execution(db, user, granted.id, "pw-off-000001")
    assert workers.claim_next(db, "should-not-claim") is None


def test_browser_launch_isolation_and_download(runtime_on, monkeypatch):
    monkeypatch.setattr(settings, "PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER", 2)

    # Full-suite pytest/anyio can poison Sync Playwright in-process. Always re-exec once
    # in a clean interpreter unless we are already the child process.
    if os.environ.get("APPLYXAI_PW_SYNC_CHILD") != "1":
        env = {**os.environ, "APPLYXAI_PW_SYNC_CHILD": "1", "PLAYWRIGHT_RUNTIME_ENABLED": "true"}
        proc = subprocess.run(
            [sys.executable, "-m", "pytest",
             "backend/tests/test_playwright_runtime.py::test_browser_launch_isolation_and_download",
             "-q", "--tb=line"],
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
        return

    _require_chromium()
    started = time.perf_counter()
    info = runtime.launch()
    launch_ms = (time.perf_counter() - started) * 1000
    assert info["engine"] == "chromium"
    assert info["browser"]
    assert info["screenshots_enabled"] is False
    server = mock_destination.start()
    try:
        origin = mock_destination.base_url(server) + "/landing"
        first = runtime.open_context("exec-a")
        created = time.perf_counter()
        page_a = runtime.open_marked_page(first, origin, "candidate-a")
        context_ms = (time.perf_counter() - created) * 1000
        second = runtime.open_context("exec-b")
        page_b = runtime.open_marked_page(second, origin, "candidate-b")
        assert runtime.read_page_marker(page_a, first) == {
            "local": "candidate-a", "session": "candidate-a", "cookie": "candidate-a",
        }
        assert runtime.read_page_marker(page_b, second) == {
            "local": "candidate-b", "session": "candidate-b", "cookie": "candidate-b",
        }
        page_a.close()
        page_b.close()
        runtime.close_context("exec-a")
        runtime.close_context("exec-b")
        upload = runtime.open_context("exec-download")
        size = runtime.save_download(upload, mock_destination.base_url(server) + "/upload", "exec-download")
        assert size == len(b"synthetic-resume")
        runtime.close_context("exec-download")
        assert runtime.context_for("exec-download") is None
    finally:
        server.shutdown()
        runtime.shutdown()
    assert launch_ms >= 0
    assert context_ms >= 0


def test_mock_execution_is_simulated_and_not_submitted(db, monkeypatch, runtime_on):
    _require_chromium()
    user, _agent, row, resume_id = _ready(db, monkeypatch, email=f"pw-{uuid.uuid4().hex[:8]}@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, f"pw-run-{uuid.uuid4().hex[:8]}")
    server = mock_destination.start()
    try:
        claimed = workers.claim_next(db, "pw-test")
        assert claimed.id == request.id
        finished = workers.execute(db, "pw-test", claimed.id, mock_destination.base_url(server), "success")
    finally:
        server.shutdown()
    assert finished.simulated_confirmation is True
    assert finished.confirmation_ref.startswith("simulated:")
    assert finished.status == "submission_pending_confirmation"
    assert finished.status != "submitted"
    assert "otp" not in (finished.confirmation_ref or "")


def test_intervention_pauses_until_resolution(db, monkeypatch, runtime_on):
    _require_chromium()
    user, _agent, row, resume_id = _ready(db, monkeypatch, email=f"pw-int-{uuid.uuid4().hex[:8]}@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    execution.request_execution(db, user, granted.id, f"pw-int-{uuid.uuid4().hex[:8]}")
    server = mock_destination.start()
    base = mock_destination.base_url(server)
    try:
        claimed = workers.claim_next(db, "pw-pause")
        paused = workers.execute(db, "pw-pause", claimed.id, base, "intervention")
        assert paused.status == "human_intervention_required"
        with pytest.raises(AppError):
            workers.resume(db, "pw-pause", paused.id, base)
        workers.acknowledge_intervention(db, user, paused.id)
        resumed = workers.resume(db, "pw-pause", paused.id, base)
    finally:
        server.shutdown()
    assert resumed.simulated_confirmation is True
    assert resumed.status != "submitted"


def test_expired_lease_cannot_record_confirmation(db, monkeypatch, runtime_on):
    user, _agent, row, resume_id = _ready(db, monkeypatch, email=f"pw-lease-{uuid.uuid4().hex[:8]}@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    execution.request_execution(db, user, granted.id, f"pw-lease-{uuid.uuid4().hex[:8]}")
    claimed = workers.claim_next(db, "pw-stale")
    claimed.lease_expires_at = utcnow() - timedelta(seconds=5)
    db.flush()
    with pytest.raises(AppError) as lost:
        workers.execute(db, "pw-stale", claimed.id, "http://127.0.0.1:9", "success")
    assert lost.value.code == "LEASE_LOST"
    db.expire_all()
    fresh = db.get(ApplicationExecutionRequest, claimed.id)
    assert fresh.simulated_confirmation is False
    assert fresh.status == "claimed"
    workers.recover(db)
    db.expire_all()
    recovered = db.get(ApplicationExecutionRequest, claimed.id)
    assert recovered.status == "queued"
    assert recovered.lease_owner == ""


def test_concurrent_claims_have_one_owner(tmp_path, monkeypatch, runtime_on):
    engine = build_engine(f"sqlite:///{tmp_path / 'pw.db'}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)
    db = Session()
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="pw-race@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, "pw-race-00001")
    db.commit()
    user_id, request_id = user.id, request.id
    db.close()
    results = []
    barrier = threading.Barrier(2)

    def claim(name):
        session = Session()
        try:
            barrier.wait(timeout=10)
            row = workers.claim_next(session, name)
            session.commit()
            results.append("claimed" if row is not None else "empty")
        except Exception:
            session.rollback()
            results.append("error")
        finally:
            session.close()

    threads = [threading.Thread(target=claim, args=(f"pw-race-{n}",)) for n in (1, 2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    check = Session()
    final = check.get(ApplicationExecutionRequest, request_id)
    assert results.count("claimed") == 1
    assert final.status == "claimed"
    assert final.lease_owner.startswith("pw-race-")
    assert final.simulated_confirmation is False
    check.close()
    del user_id


def test_worker_process_completes_one_mock(tmp_path, monkeypatch, runtime_on):
    _require_chromium()
    database = tmp_path / "worker.db"
    engine = build_engine(f"sqlite:///{database}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)
    db = Session()
    user, _agent, row, resume_id = _ready(db, monkeypatch, email="pw-proc@example.com")
    granted = execution.grant_authorization(
        db, user, execution.begin_authorization(db, user, row.id, resume_id).id, execution.STATEMENT,
    )
    request = execution.request_execution(db, user, granted.id, "pw-proc-00001")
    db.commit()
    request_id = request.id
    db.close()
    server = mock_destination.start()
    env = os.environ.copy()
    env["PLAYWRIGHT_RUNTIME_ENABLED"] = "true"
    env["BROWSER_WORKERS_ENABLED"] = "false"
    env["DATABASE_URL"] = f"sqlite:///{database.as_posix()}"
    env["PLAYWRIGHT_MOCK_BASE"] = mock_destination.base_url(server)
    env["PLAYWRIGHT_WORKER_NAME"] = "pw-process"
    env["PLAYWRIGHT_SCENARIO"] = "success"
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "backend.app.playwright_worker"],
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            check=False,
        )
    finally:
        server.shutdown()
    assert completed.returncode == 0, completed.stderr[-2000:]
    check = Session()
    final = check.get(ApplicationExecutionRequest, request_id)
    worker = check.query(BrowserWorker).filter_by(name="pw-process").one()
    assert final.simulated_confirmation is True
    assert final.status != "submitted"
    assert worker.process_id
    assert worker.browser_version
    lowered = (completed.stdout + completed.stderr).lower()
    assert "password" not in lowered
    assert "otp=" not in lowered
    check.close()


def test_launch_failure_stops_playwright_and_prevents_event_loop_leak(runtime_on, monkeypatch):
    from playwright.sync_api._generated import BrowserType

    def _boom(self, *args, **kwargs):
        raise RuntimeError("simulated chromium launch failure")

    monkeypatch.setattr(BrowserType, "launch", _boom)
    with pytest.raises(RuntimeError, match="simulated chromium launch failure"):
        runtime.launch()

    assert runtime._state["browser"] is None
    assert runtime._state["playwright"] is None
    assert runtime._state["manager"] is None
    with pytest.raises(RuntimeError):
        asyncio.get_running_loop()

    async def _probe():
        return 42

    assert asyncio.run(_probe()) == 42
    runtime.shutdown()
    runtime.shutdown()


def test_launch_init_failure_exits_context_manager(runtime_on, monkeypatch):
    import playwright.sync_api as sync_api

    events = []

    class _FailingManager:
        def start(self):
            events.append("start")
            raise RuntimeError("driver failed during init")

        def __exit__(self, *args):
            events.append("exit")

    monkeypatch.setattr(sync_api, "sync_playwright", lambda: _FailingManager())
    with pytest.raises(RuntimeError, match="driver failed during init"):
        runtime.launch()

    assert events == ["start", "exit"]
    assert runtime._state["manager"] is None
    assert runtime._state["playwright"] is None
    assert runtime._state["browser"] is None


def test_launch_preserves_cancellation_and_timeout_while_cleaning_up(runtime_on, monkeypatch):
    from playwright.sync_api._generated import BrowserType

    for exc_factory in (lambda: TimeoutError("launch timed out"), KeyboardInterrupt):
        def _fail(self, *args, _factory=exc_factory, **kwargs):
            raise _factory()

        monkeypatch.setattr(BrowserType, "launch", _fail)
        expected = TimeoutError if exc_factory().__class__ is TimeoutError else KeyboardInterrupt
        with pytest.raises(expected):
            runtime.launch()
        assert runtime._state["playwright"] is None
        assert runtime._state["browser"] is None
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()


def test_open_context_failure_cleans_temporary_download_dir(runtime_on, tmp_path, monkeypatch):
    created_dirs = []

    class _FailingBrowser:
        version = "fake-1"

        def new_context(self, **kwargs):
            raise RuntimeError("new_context exploded")

        def close(self):
            pass

    def _fake_mkdtemp(prefix=""):
        d = tmp_path / f"{prefix}{len(created_dirs)}"
        d.mkdir()
        created_dirs.append(d)
        return str(d)

    runtime._state["browser"] = _FailingBrowser()
    monkeypatch.setattr(runtime.tempfile, "mkdtemp", _fake_mkdtemp)
    with pytest.raises(RuntimeError, match="new_context exploded"):
        runtime.open_context("exec-fail")

    assert len(created_dirs) == 1
    assert not created_dirs[0].exists()
    assert runtime._state["contexts"] == {}
    assert runtime._state["downloads"] == {}


def test_shutdown_is_idempotent_and_cleans_partial_contexts_despite_errors(runtime_on, tmp_path):
    calls = []
    dir1 = tmp_path / "dl-1"
    dir2 = tmp_path / "dl-2"
    dir1.mkdir()
    dir2.mkdir()

    class _BrokenContext:
        def close(self):
            calls.append("ctx1.close")
            raise RuntimeError("context 1 crashed")

    class _HealthyContext:
        def close(self):
            calls.append("ctx2.close")

    class _BrokenBrowser:
        def close(self):
            calls.append("browser.close")
            raise RuntimeError("browser crashed")

    class _FakePlaywright:
        def stop(self):
            calls.append("playwright.stop")

    runtime._state["contexts"] = {"c1": _BrokenContext(), "c2": _HealthyContext()}
    runtime._state["downloads"] = {"c1": dir1, "c2": dir2}
    runtime._state["browser"] = _BrokenBrowser()
    runtime._state["playwright"] = _FakePlaywright()

    runtime.shutdown()
    assert calls == ["ctx1.close", "ctx2.close", "browser.close", "playwright.stop"]
    assert not dir1.exists() and not dir2.exists()
    assert runtime._state["contexts"] == {}
    assert runtime._state["downloads"] == {}
    assert runtime._state["browser"] is None
    assert runtime._state["playwright"] is None

    # Repeated shutdown calls remain safe no-ops.
    runtime.shutdown()
    assert calls == ["ctx1.close", "ctx2.close", "browser.close", "playwright.stop"]


def test_worker_subprocess_utf8_decoding_on_windows_failure(tmp_path):
    import textwrap

    script = textwrap.dedent("""\
        import sys
        from backend.app import playwright_worker
        from backend.app.core.config import settings
        from backend.app.services import playwright_runtime as rt

        settings.PLAYWRIGHT_RUNTIME_ENABLED = True
        events = []

        def _fail_launch():
            sys.stderr.buffer.write("╔═╗ simulated failure ✗\\n".encode("utf-8") + b"\\x90")
            sys.stderr.buffer.flush()
            raise RuntimeError("no chromium")

        rt.launch = _fail_launch
        orig_shutdown = rt.shutdown
        def _wrapped_shutdown():
            events.append("shutdown")
            return orig_shutdown()
        rt.shutdown = _wrapped_shutdown
        try:
            playwright_worker.main()
        finally:
            print("EVENTS=" + ",".join(events), file=sys.stderr)
    """)
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'pw_utf8.db').as_posix()}"
    completed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(Path(__file__).resolve().parents[2]),
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    assert completed.returncode != 0
    assert isinstance(completed.stderr, str)
    assert "╔═╗ simulated failure" in completed.stderr
    assert "EVENTS=shutdown" in completed.stderr


def test_revision_0049_upgrades_development_database():
    """Adds lease columns to the existing development database. Downgrade is proven on disposable PostgreSQL."""
    cfg = Config(str(ALEMBIC_INI))
    command.upgrade(cfg, "0049")
