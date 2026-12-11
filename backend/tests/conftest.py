"""
Fixtures for the SaaS backend. These tests need backend/requirements.txt installed; without
it they're skipped, so the classic engine suite still runs on a plain engine install.
"""

import importlib.util
import os

import pytest

# Tests assume the shipped domain defaults, whatever a developer's .env says. Real environment
# variables outrank .env, so pin them before any backend module reads its settings.
os.environ["PLATFORM_ZONE"] = "applyxai.com"
os.environ["AUTO_INSTITUTE_SUBDOMAIN"] = "false"
os.environ["ALLOW_DEV_LOCALHOST_DOMAINS"] = "false"

# MP5-R06: isolate unit tests from inherited shell DATABASE_URL / Redis / paid-provider keys
# and fail-open feature flags left by .env.dev or prior shell sessions.
# Opt out with APPLYX_ALLOW_ENV_DATABASE=1 only for intentional integration runs.
os.environ["APPLYX_PYTEST_ISOLATION"] = "1"
if os.environ.get("APPLYX_ALLOW_ENV_DATABASE", "").strip() != "1":
    for _contaminant in (
        "DATABASE_URL",
        "REDIS_URL",
        "RATE_LIMIT_STORAGE_URL",
        "APPLYX_PRO_DATABASE_URL",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "AI_WORKFORCE_LIVE_PROVIDER_ENABLED",
        "ALLOW_LIVE_EXTERNAL_ACTIONS",
        # Fail-closed product defaults must not inherit .env.dev pilot flags.
        "ENABLE_AI_WORKFORCE",
        "AI_WORKFORCE_SCHEDULES_ENABLED",
        "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED",
        "AI_WORKFORCE_EMAIL_ACCESS_ENABLED",
        "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED",
        "JOB_DISCOVERY_ENABLED",
        "TELEGRAM_JOB_DISCOVERY_ENABLED",
        "DESTINATION_INTEGRATIONS_ENABLED",
        "PLAYWRIGHT_RUNTIME_ENABLED",
        "JOB_SIGNUP_AUTOMATION_ENABLED",
        "ENABLE_NAUKRI",
        "ENABLE_MONETIZATION_CHECKOUT_V2",
        "PAYMENT_DEV_INSTANT_CHECKOUT",
    ):
        os.environ.pop(_contaminant, None)
    # Product defaults are ON for server career automation; unit tests stay fail-closed unless a
    # test explicitly enables live flags (avoids accidental external side effects in CI).
    os.environ["ALLOW_LIVE_EXTERNAL_ACTIONS"] = "false"
    os.environ["DESTINATION_INTEGRATIONS_ENABLED"] = "false"
    os.environ["PLAYWRIGHT_RUNTIME_ENABLED"] = "false"
    os.environ["JOB_SIGNUP_AUTOMATION_ENABLED"] = "false"
    os.environ["JOB_DISCOVERY_ENABLED"] = "false"
    os.environ["BROWSER_WORKERS_ENABLED"] = "false"
    os.environ["CAPTCHA_SOLVER_ENABLED"] = "false"
    # Force non-billable mock provider mode for the unit suite.
    os.environ.setdefault("AI_WORKFORCE_PROVIDER_MODE", "MOCK")
    os.environ.setdefault("APP_ENV", "development")

if importlib.util.find_spec("fastapi") is None or importlib.util.find_spec("sqlalchemy") is None:
    collect_ignore_glob = ["test_*.py"]
else:
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    import re

    from backend.app.api.deps import get_mailer
    from backend.app.core.config import get_settings
    from backend.app.core.cookies import CSRF_COOKIE, CSRF_HEADER
    from backend.app.core.database import build_engine, get_db
    from backend.app.core.rate_limit import RateLimiter, get_rate_limiter
    from backend.app.main import create_app
    from backend.app.models import Base

    class Outbox:
        """Captures emails instead of sending them."""

        def __init__(self):
            self.sent = []

        def send(self, email):
            self.sent.append(email)

        def last_token(self, to=None):
            for email in reversed(self.sent):
                if to is None or email.to == to:
                    match = re.search(r"token=([\w-]+)", email.body)
                    if match:
                        return match.group(1)
            raise AssertionError(f"no token email for {to}: {self.sent}")

    @pytest.fixture(autouse=True)
    def storage_dir(tmp_path, monkeypatch):
        """Uploaded files go to a per-test directory, never the real storage/."""
        path = tmp_path / "storage"
        for holder in _settings_objects():
            monkeypatch.setattr(holder, "STORAGE_DIR", path)
        return path

    @pytest.fixture(autouse=True)
    def default_email_settings(monkeypatch):
        """Tests assume the shipped defaults, whatever a developer's .env says.

        A test that calls get_settings.cache_clear() builds a second Settings object.
        Auth code keeps the original import, so both objects are patched.
        Feedback stays in the test database instead of the developer Redis broker.
        """
        for holder in _settings_objects():
            monkeypatch.setattr(holder, "REQUIRE_EMAIL_VERIFICATION", True)
            monkeypatch.setattr(holder, "SMTP_HOST", "")
            monkeypatch.setattr(holder, "MOCK_INTERVIEW_FEEDBACK_INLINE", True)
            monkeypatch.setattr(holder, "BRIEF_AUTO_SEARCH_ON_VERIFY", False)  # no live board search after a test verifies a brief

    def _settings_objects():
        from backend.app.core import config as config_module

        holders = [config_module.settings]
        current = get_settings()
        if current is not config_module.settings:
            holders.append(current)
        return holders

    @pytest.fixture
    def outbox():
        return Outbox()

    @pytest.fixture
    def limiter():
        return RateLimiter("memory://")

    @pytest.fixture
    def engine():
        # One shared in-memory connection, so every session sees the same database.
        eng = build_engine("sqlite://", poolclass=StaticPool)
        Base.metadata.create_all(eng)
        yield eng
        eng.dispose()

    @pytest.fixture
    def db(engine):
        session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
        yield session
        session.close()

    @pytest.fixture
    def app(engine, outbox, limiter):
        application = create_app()
        application.dependency_overrides[get_mailer] = lambda: outbox
        application.dependency_overrides[get_rate_limiter] = lambda: limiter
        factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

        def _override_get_db():
            session = factory()
            try:
                yield session
            finally:
                session.close()

        application.dependency_overrides[get_db] = _override_get_db
        application.state.session_factory = factory
        return application

    @pytest.fixture
    def api(app):
        return TestClient(app, raise_server_exceptions=False)

    def csrf_headers(client) -> dict:
        return {CSRF_HEADER: client.cookies.get(CSRF_COOKIE, "")}

    PASSWORD = "correct horse battery"

    def grant_catalogue_plan(db, user_or_email, code: str = "unlimited", months: int = 12):
        """Attach an active personal subscription from the seeded catalogue (caller may commit)."""
        from datetime import datetime, timedelta, timezone

        from sqlalchemy import select

        from backend.app.models import Plan, Subscription, SubscriptionStatus, User
        from backend.app.services import billing_service

        billing_service.seed_plans(db)
        if isinstance(user_or_email, str):
            user = db.scalar(select(User).where(User.email == user_or_email))
        else:
            user = user_or_email
        assert user is not None
        plan = billing_service.get_plan(db, code)
        now = datetime.now(timezone.utc)
        for old in db.scalars(
            select(Subscription).where(
                Subscription.user_id == user.id,
                Subscription.institute_id.is_(None),
                Subscription.status.in_(billing_service.ENTITLED),
            )
        ).all():
            old.status = SubscriptionStatus.CANCELLED
            old.current_period_end = now
        db.add(
            Subscription(
                user_id=user.id,
                plan_id=plan.id,
                plan=plan,
                status=SubscriptionStatus.ACTIVE,
                provider="test",
                current_period_start=now,
                current_period_end=now + timedelta(days=30 * months),
            )
        )
        db.flush()
        return plan

    def grant_metered_plan(
        db,
        user_or_email,
        *,
        applications: int = 10,
        resumes: int = 100,
        mock_interviews: int = 10,
        live_interviews: int = 10,
        code: str = "test_metered",
    ):
        """Disposable personal plan with explicit monthly quotas for limit-boundary tests."""
        from datetime import datetime, timedelta, timezone

        from sqlalchemy import select

        from backend.app.models import Plan, PlanKind, Subscription, SubscriptionStatus, User
        from backend.app.services import billing_service

        if isinstance(user_or_email, str):
            user = db.scalar(select(User).where(User.email == user_or_email))
        else:
            user = user_or_email
        assert user is not None
        plan = db.scalar(select(Plan).where(Plan.code == code))
        limits = {
            "applications_per_month": applications,
            "resumes": resumes,
            "mock_interviews_per_month": mock_interviews,
            "live_interviews": live_interviews,
            "gst_percent": 18,
            "advance_percent": 10,
        }
        if plan is None:
            plan = Plan(
                code=code,
                name="Test Metered",
                kind=PlanKind.PERSONAL,
                price_cents=0,
                currency="INR",
                interval="month",
                limits=limits,
                is_active=True,
                sort_order=900,
            )
            db.add(plan)
            db.flush()
        else:
            plan.limits = limits
            plan.is_active = True
            db.flush()
        now = datetime.now(timezone.utc)
        for old in db.scalars(
            select(Subscription).where(
                Subscription.user_id == user.id,
                Subscription.institute_id.is_(None),
                Subscription.status.in_(billing_service.ENTITLED),
            )
        ).all():
            old.status = SubscriptionStatus.CANCELLED
            old.current_period_end = now
        db.add(
            Subscription(
                user_id=user.id,
                plan_id=plan.id,
                plan=plan,
                status=SubscriptionStatus.ACTIVE,
                provider="test",
                current_period_start=now,
                current_period_end=now + timedelta(days=30),
            )
        )
        db.flush()
        return plan

    @pytest.fixture
    def make_user(api, outbox):
        """Register + verify + log in a user through the real API; returns the client."""
        def _make(email="alice@example.com", password=PASSWORD, client=None):
            client = client or api
            assert client.post("/api/auth/register", json={"email": email, "password": password}).status_code == 202
            assert client.post("/api/auth/verify-email", json={"token": outbox.last_token(email)}).status_code == 200
            resp = client.post("/api/auth/login", json={"email": email, "password": password})
            assert resp.status_code == 200, resp.text
            return client
        return _make
