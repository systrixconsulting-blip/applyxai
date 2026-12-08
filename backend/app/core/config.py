"""Application settings, read from environment variables (and `.env` at the project root)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STORAGE_DIR = PROJECT_ROOT / "storage"
_DEFAULT_DATABASE_URL = f"sqlite:///{(DEFAULT_STORAGE_DIR / 'applyxai.db').as_posix()}"
# Shared with whatsapp-bridge/start script in development when .env omits WHATSAPP_BRIDGE_SECRET.
DEV_WHATSAPP_BRIDGE_SECRET = "dev-whatsapp-bridge-local"


def _product_version_from_file(*, fallback: str = "1.2.27") -> str:
    """Authoritative product version is the repo-root ``VERSION`` file (first non-empty line).

    Used for API/health ``APP_VERSION`` and desktop-agent download ``AGENT_LATEST_VERSION``.
    Environment may still override either setting via pydantic-settings.
    """
    try:
        text = (PROJECT_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        if text:
            return text.splitlines()[0].strip()
    except OSError:
        pass
    return fallback


def _agent_latest_version() -> str:
    return _product_version_from_file(fallback="1.2.21")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ApplyXAI"
    APP_ENV: Literal["development", "test", "production"] = "development"
    # Exact `{label}.localhost` rows may be observed only outside production, and only when this is true.
    # Production ignores the flag. A slug is never turned into an institute without a registered row.
    ALLOW_DEV_LOCALHOST_DOMAINS: bool = False
    # Zone that institute subdomains live under: <institute>.<PLATFORM_ZONE>.
    # Production keeps applyxai.com (wildcard DNS *.applyxai.com resolves every institute).
    # Local development uses applyxai.test, e.g. abc-consulting.applyxai.test. Unlike
    # *.localhost, .test does not auto-resolve, so each PC needs a hosts entry per institute
    # (scripts/add_applyxai_test_hosts.ps1 writes them; it needs Administrator once).
    PLATFORM_ZONE: str = "applyxai.com"
    # Create <institute-name>.<PLATFORM_ZONE> automatically when an institute registers.
    # Outside production the row serves immediately. In production it is created inactive
    # (routing and TLS pending) until the wildcard edge is verified and an admin activates it.
    AUTO_INSTITUTE_SUBDOMAIN: bool = False
    # Institute APIs keep the previous membership behavior until this is turned on deliberately.
    # There is no request header that turns it off again.
    TENANT_ENFORCEMENT: bool = False
    # Central browser workers stay off until a staging rollout enables them.
    # Enabling this does not start job-site automation.
    BROWSER_WORKERS_ENABLED: bool = False
    BROWSER_WORKER_CONCURRENCY: int = 1
    BROWSER_SOURCE_CONCURRENCY: int = 1
    BROWSER_EXECUTION_TIMEOUT_SECONDS: int = 300
    BROWSER_LEASE_SECONDS: int = 60
    BROWSER_INTERVENTION_SECONDS: int = 600
    BROWSER_MAX_ATTEMPTS: int = 3
    # Real Playwright contexts. Off by default — fail-closed for external browser actions.
    PLAYWRIGHT_RUNTIME_ENABLED: bool = False
    PLAYWRIGHT_MAX_BROWSERS: int = 1
    PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER: int = 1
    PLAYWRIGHT_MAX_EXECUTIONS_PER_CANDIDATE: int = 1
    PLAYWRIGHT_NAVIGATION_TIMEOUT_MS: int = 10000
    PLAYWRIGHT_EXECUTION_TIMEOUT_SECONDS: int = 60
    PLAYWRIGHT_LEASE_SECONDS: int = 30
    PLAYWRIGHT_MAX_ATTEMPTS: int = 2
    PLAYWRIGHT_MAX_DOWNLOAD_BYTES: int = 1_000_000
    PLAYWRIGHT_SCREENSHOTS_ENABLED: bool = False
    # Central Docker browser pool (shared pool with dedicated profiles). Empty = local launch (dev/mock).
    BROWSER_CDP_ENDPOINT: str = ""
    BROWSER_HOST_MIN_INTERVAL_SECONDS: int = 5
    BROWSER_POOL_MAX_CONTEXTS: int = 25
    # Telegram discovery (Bot API only, allowlist). Empty = disabled.
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHANNEL_ALLOWLIST: str = ""
    # Scheduled catalogue feed discovery (hourly Celery). Off by default (fail-closed).
    JOB_DISCOVERY_ENABLED: bool = False
    # Destination registry + live ATS / board apply. Off by default (fail-closed).
    DESTINATION_INTEGRATIONS_ENABLED: bool = False
    # Explicit break-glass for live external apply/signup/Playwright only.
    # Does NOT authorize monetization/checkout (Form F + ENABLE_MONETIZATION_*).
    # Production refuses to start if live career-automation flags are on without this set true.
    ALLOW_LIVE_EXTERNAL_ACTIONS: bool = False
    # Unattended job-board account creation (Playwright signup). Off by default.
    JOB_SIGNUP_AUTOMATION_ENABLED: bool = False
    # MP-S5 hybrid AI workforce (registry + mock orchestration). Off by default.
    # Enabling workforce must NEVER implicitly enable live signup, submit, email, or payments.
    ENABLE_AI_WORKFORCE: bool = False
    AI_WORKFORCE_SCHEDULES_ENABLED: bool = False
    AI_WORKFORCE_LIVE_PROVIDER_ENABLED: bool = False
    AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED: bool = False
    AI_WORKFORCE_EMAIL_ACCESS_ENABLED: bool = False
    AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED: bool = False
    # Soft monthly USD budget ceiling for workforce AI calls (0 = refuse paid spend until configured).
    AI_WORKFORCE_BUDGET_USD_MONTHLY: float = 0.0
    JOB_DISCOVERY_CONCURRENCY: int = 1
    # Learned job ranker (learned-1). Falls back to baseline/brief when model file is missing.
    JOB_RANKER_ENABLED: bool = True
    JOB_RANKER_MODEL_PATH: str = "storage/models/job_ranker_v1"
    JOB_RANKER_BLEND: float = 0.7
    # Recurring job search for every verified, un-paused brief. Hours between searches; 0 turns it off.
    BRIEF_SEARCH_INTERVAL_HOURS: int = 24
    BRIEF_SEARCH_MAX_PER_TICK: int = 5
    # A brief whose last runs all failed is left alone after this many in a row and its agent is told.
    BRIEF_SEARCH_MAX_FAILURES: int = 3
    BRIEF_SEARCH_RETRY_MINUTES: int = 60
    # Start the first search as soon as an agent verifies a brief.
    BRIEF_AUTO_SEARCH_ON_VERIFY: bool = True
    # Comma-separated peers allowed to supply a forwarded client address. Production rejects "*".
    # The application still does not read X-Forwarded-Host. Nginx on this host is the trust boundary.
    TRUSTED_PROXY_IPS: str = "127.0.0.1,::1"
    # Public edge addresses a custom domain must match before routing can be marked ready.
    # Empty means the DNS check cannot confirm a target and will not change domain state.
    EDGE_IPV4: str = ""
    EDGE_IPV6: str = ""
    # none means no live DNS or ACME credentials are configured. No provider call is made.
    DNS_PROVIDER: str = "none"
    ACME_PROVIDER: str = "none"
    CERTIFICATE_RENEW_WITHIN_DAYS: int = 14
    # When true, Naukri is treated as enabled in job_sources (staging/local smoke without admin toggle).
    ENABLE_NAUKRI: bool = False
    # Phase 1 monetization: admin catalogue + optional candidate shell (not checkout).
    ENABLE_MONETIZATION_CATALOGUE: bool = False
    # Phase 2: order-first checkout — must stay false until Phase 2 / Form F rollout.
    ENABLE_MONETIZATION_CHECKOUT_V2: bool = False
    # ApplyX Connect (internal channels + candidate threads) — default off.
    ENABLE_APPLYX_CONNECT: bool = False
    # Default tracks repo-root VERSION (currently 1.2.27). Do not hardcode a divergent value.
    APP_VERSION: str = _product_version_from_file()

    SECRET_KEY: str = ""
    JWT_SECRET: str = ""
    # Older secrets, comma-separated. Decrypt only. The current SECRET_KEY still encrypts.
    FERNET_PREVIOUS_SECRETS: str = ""

    # SQLite keeps local development dependency-free; production must use PostgreSQL.
    DATABASE_URL: str = _DEFAULT_DATABASE_URL
    DATABASE_ECHO: bool = False
    # PostgreSQL statement_timeout in milliseconds. 0 disables it for maintenance.
    # SQLite ignores this value. Alembic uses the same engine, so a long migration
    # needs this set to 0 for that process.
    DATABASE_STATEMENT_TIMEOUT_MS: int = 30_000
    # Empty means external alert delivery is not configured.
    ALERT_WEBHOOK_URL: str = ""
    # Tests set this so feedback runs in the test database. Development and production stay false.
    MOCK_INTERVIEW_FEEDBACK_INLINE: bool = False
    # Empty by default so ApplyX AI never silently connects to an unrelated Redis on port 6379.
    # Isolated local infrastructure sets redis://:<password>@127.0.0.1:6380/0 explicitly.
    REDIS_URL: str = ""
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""
    CELERY_QUEUE_NAME: str = "applyxainew.default"
    CELERY_BEAT_SCHEDULE_FILENAME: str = str(DEFAULT_STORAGE_DIR / "celerybeat-schedule")
    PLAYWRIGHT_BROWSERS_PATH: str = ""

    # Comma-separated list of browser origins allowed to call the API with credentials.
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    STORAGE_DIR: Path = DEFAULT_STORAGE_DIR
    MAX_RESUME_BYTES: int = 5 * 1024 * 1024
    # Optional ClamAV (clamd) INSTREAM scan on resume upload; leave empty to disable.
    CLAMAV_HOST: str = ""
    CLAMAV_PORT: int = 3310
    CLAMAV_SCAN_TIMEOUT_SEC: float = 30.0
    # ApplyXAI Desktop — single Windows installer (Electron + embedded automation worker).
    DESKTOP_APP_SETUP_PATH: Path = PROJECT_ROOT / "dist" / "ApplyXAI-Desktop-Setup.exe"
    DESKTOP_APP_ZIP_PATH: Path = PROJECT_ROOT / "dist" / "ApplyXAI-Desktop-Windows.zip"
    # Legacy standalone agent (deprecated; kept for old deployments only).
    DESKTOP_AGENT_SETUP_PATH: Path = PROJECT_ROOT / "dist" / "ApplyXAI-Agent-Setup.exe"
    DESKTOP_AGENT_GUI_PATH: Path = PROJECT_ROOT / "dist" / "ApplyXAI-Agent-GUI.exe"
    DESKTOP_AGENT_ZIP_PATH: Path = PROJECT_ROOT / "dist" / "ApplyXAI-Agent-Windows.zip"
    AGENT_LATEST_VERSION: str = _agent_latest_version()
    AGENT_DOWNLOAD_URL: str = ""

    FIRECRAWL_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""
    # Comma-separated account emails with unlimited mock interviews (plan cap ignored for mock only).
    MOCK_INTERVIEWS_UNLIMITED_EMAILS: str = ""
    # Mock interviews each applied job allows (separate from the monthly plan cap). 0 disables the per-job limit.
    MOCK_INTERVIEWS_PER_JOB: int = 5
    WHATSAPP_BRIDGE_URL: str = "http://127.0.0.1:39219"
    WHATSAPP_BRIDGE_SECRET: str = ""
    # Meta WhatsApp Cloud API (optional; unofficial bridge remains the local/dev path).
    WHATSAPP_CLOUD_TOKEN: str = ""
    WHATSAPP_CLOUD_PHONE_NUMBER_ID: str = ""
    WHATSAPP_CLOUD_WABA_ID: str = ""
    WHATSAPP_CLOUD_VERIFY_TOKEN: str = ""
    WHATSAPP_CLOUD_APP_SECRET: str = ""
    # RazorpayX current-account number for partner payouts (Pay now). Empty = manual transfer only.
    RAZORPAYX_ACCOUNT_NUMBER: str = ""
    RAZORPAYX_KEY_ID: str = ""
    RAZORPAYX_KEY_SECRET: str = ""
    APPLYXAI_API_URL: str = "http://127.0.0.1:8010"
    OUTREACH_MAX_LEADS_PER_JOB: int = 50
    OUTREACH_AUTOMATION_ENABLED: bool = True

    # Where the SPA lives; used to build links in verification / reset emails.
    FRONTEND_URL: str = "http://localhost:5173"

    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 30
    EMAIL_VERIFICATION_HOURS: int = 24
    PASSWORD_RESET_MINUTES: int = 60
    REQUIRE_EMAIL_VERIFICATION: bool = True
    # None = Secure cookies exactly when APP_ENV is production.
    COOKIE_SECURE: bool | None = None

    # "memory://" is per-process (fine for one dev server); use Redis in production.
    RATE_LIMIT_STORAGE_URL: str = "memory://"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "ApplyXAI <no-reply@localhost>"

    PAYMENT_PROVIDER: Literal["null", "razorpay", "stripe"] = "null"
    PAYMENT_KEY_ID: str = ""
    PAYMENT_SECRET: str = ""
    PAYMENT_WEBHOOK_SECRET: str = ""
    # When true and PAYMENT_PROVIDER=null, /billing/checkout still grants plans without Razorpay (local dev only).
    PAYMENT_DEV_INSTANT_CHECKOUT: bool = False

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _blank_database_url_means_default(cls, value):
        return value if value not in (None, "") else _DEFAULT_DATABASE_URL

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def _resolve_sqlite_relative_to_project(cls, value: str) -> str:
        """Anchor `sqlite:///storage/...` to the repo root, not the process cwd (avoids backend/ vs root split)."""
        prefix = "sqlite:///"
        if not value.startswith(prefix):
            return value
        rest = value[len(prefix) :].replace("\\", "/")
        if rest.startswith("/") or (len(rest) > 1 and rest[1] == ":"):
            return value
        # Strip leading `./` or `../` so `sqlite:///../storage/applyxai.db` still lands in project storage.
        while rest.startswith("../"):
            rest = rest[3:]
        while rest.startswith("./"):
            rest = rest[2:]
        resolved = (PROJECT_ROOT / rest).resolve().as_posix()
        return f"{prefix}{resolved}"

    @field_validator("PLATFORM_ZONE", mode="before")
    @classmethod
    def _normalize_zone(cls, value):
        zone = str(value or "").strip().strip(".").lower()
        return zone or "applyxai.com"

    @field_validator("COOKIE_SECURE", mode="before")
    @classmethod
    def _blank_means_auto(cls, value):
        return None if value == "" else value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def cookie_secure(self) -> bool:
        return self.APP_ENV == "production" if self.COOKIE_SECURE is None else self.COOKIE_SECURE

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def dev_localhost_domains_enabled(self) -> bool:
        """`.localhost` names are a development observation aid, never a production trust rule."""
        return self.APP_ENV != "production" and self.ALLOW_DEV_LOCALHOST_DOMAINS

    @property
    def trusted_proxy_ips(self) -> list[str]:
        return [item.strip() for item in self.TRUSTED_PROXY_IPS.split(",") if item.strip()]

    @property
    def edge_addresses(self) -> set[str]:
        return {item.strip() for item in (self.EDGE_IPV4, self.EDGE_IPV6) if item.strip()}

    @model_validator(mode="after")
    def _development_whatsapp_bridge_secret(self) -> "Settings":
        if self.APP_ENV != "production" and not (self.WHATSAPP_BRIDGE_SECRET or "").strip():
            object.__setattr__(self, "WHATSAPP_BRIDGE_SECRET", DEV_WHATSAPP_BRIDGE_SECRET)
        return self

    @model_validator(mode="after")
    def _production_requirements(self) -> "Settings":
        if self.APP_ENV != "production":
            return self
        problems = []
        if self.OUTREACH_AUTOMATION_ENABLED and not (self.WHATSAPP_BRIDGE_SECRET or "").strip():
            problems.append(
                "WHATSAPP_BRIDGE_SECRET must be set when OUTREACH_AUTOMATION_ENABLED is true (inbound WhatsApp)"
            )
        if len(self.SECRET_KEY) < 32:
            problems.append("SECRET_KEY must be set to at least 32 characters")
        if len(self.JWT_SECRET) < 32:
            problems.append("JWT_SECRET must be set to at least 32 characters")
        if self.is_sqlite:
            problems.append("DATABASE_URL must point at PostgreSQL")
        monetization_on = self.ENABLE_MONETIZATION_CATALOGUE or self.ENABLE_MONETIZATION_CHECKOUT_V2
        if monetization_on:
            if self.PAYMENT_PROVIDER == "null":
                problems.append(
                    "PAYMENT_PROVIDER 'null' is not allowed when monetization flags are enabled"
                )
            elif self.PAYMENT_PROVIDER not in ("razorpay", "stripe"):
                problems.append("PAYMENT_PROVIDER must be razorpay or stripe when monetization is enabled")
            elif not (self.PAYMENT_KEY_ID and self.PAYMENT_SECRET and self.PAYMENT_WEBHOOK_SECRET):
                problems.append("PAYMENT_KEY_ID, PAYMENT_SECRET, and PAYMENT_WEBHOOK_SECRET must be set")
        elif self.PAYMENT_PROVIDER not in ("null", "razorpay", "stripe"):
            problems.append("PAYMENT_PROVIDER must be null, razorpay, or stripe")
        elif self.PAYMENT_PROVIDER in ("razorpay", "stripe") and not (
            self.PAYMENT_KEY_ID and self.PAYMENT_SECRET and self.PAYMENT_WEBHOOK_SECRET
        ):
            problems.append(
                "PAYMENT_KEY_ID, PAYMENT_SECRET, and PAYMENT_WEBHOOK_SECRET must be set for the selected provider"
            )
        # SMTP may be configured in the admin settings table after deploy.
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE cannot be disabled in production")
        if self.RATE_LIMIT_STORAGE_URL.startswith("memory"):
            problems.append("RATE_LIMIT_STORAGE_URL must be shared storage (Redis) in production")
        if any(item in {"*", "0.0.0.0/0", "::/0"} for item in self.trusted_proxy_ips):
            problems.append("TRUSTED_PROXY_IPS must list explicit proxy addresses")
        if "*" in self.cors_origins or not self.cors_origins or any(not origin.startswith("https://") for origin in self.cors_origins):
            problems.append("CORS_ORIGINS must list explicit https origins")
        if not (self.REDIS_URL or "").strip() or self.REDIS_URL.startswith("memory"):
            problems.append("REDIS_URL must be set to Redis")
        if self.DATABASE_ECHO:
            problems.append("DATABASE_ECHO cannot be enabled in production")
        if self.PLATFORM_ZONE == "localhost" or self.PLATFORM_ZONE.endswith((".localhost", ".test", ".local")):
            problems.append("PLATFORM_ZONE cannot be a local-only name in production")
        if self.PAYMENT_DEV_INSTANT_CHECKOUT:
            problems.append("PAYMENT_DEV_INSTANT_CHECKOUT cannot be enabled in production")
        # Monetization (Form F) is independent of career automation break-glass.
        # ALLOW_LIVE_EXTERNAL_ACTIONS only gates live apply / signup / Playwright / destinations.
        live_flags = (
            self.DESTINATION_INTEGRATIONS_ENABLED
            or self.PLAYWRIGHT_RUNTIME_ENABLED
            or self.JOB_SIGNUP_AUTOMATION_ENABLED
        )
        if live_flags and not self.ALLOW_LIVE_EXTERNAL_ACTIONS:
            problems.append(
                "DESTINATION_INTEGRATIONS_ENABLED / PLAYWRIGHT_RUNTIME_ENABLED / "
                "JOB_SIGNUP_AUTOMATION_ENABLED require ALLOW_LIVE_EXTERNAL_ACTIONS=true in production"
            )
        if problems:
            raise ValueError("Invalid production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
