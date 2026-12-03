# 01 — Production operations audit

**Date:** 2026-12-01  
**Methods:** `scripts/verify_ec2_ops.ps1` → SSH; HTTP probes; read-only `grep` of `.env` keys (secrets redacted).

---

## Infrastructure verified

| Check | Result | Evidence |
|-------|--------|----------|
| `applyxai-backend` | Active, enabled | `verify_production_ops.sh` stdout |
| `applyxai-celery` | Active, enabled | Same |
| Redis rate limiting | OK | `RATE_LIMIT_STORAGE_URL=redis://localhost:6379/1` |
| `redis-cli ping` | PONG | Ops script |
| Smoke (`smoke_production.sh`) | OK | Health + site public + robots + agent-release |
| HTTPS | 200, HSTS present | `Invoke-WebRequest https://applyxai.com` |
| Reverse proxy / TLS | OK (implicit) | Valid HTTPS, nginx-style headers in responses |

---

## Issues

### AUDIT-DEEP-001 — Production `APP_ENV=development`

| Field | Value |
|-------|--------|
| **Severity** | CRITICAL |
| **Evidence** | SSH: `APP_ENV=development` in `/home/ubuntu/applyxai/.env`; `GET /api/health` → `"env":"development"` |
| **File** | `backend/app/core/config.py` (`APP_ENV`); `backend/app/api/health.py` (exposes env) |
| **Impact** | Skips `_production_requirements` validator (`config.py` L165–192); enables OpenAPI (`main.py` L62); `cookie_secure` follows non-production path |
| **Resolution** | Set `APP_ENV=production` after satisfying all production validator checks (secrets, PostgreSQL, Razorpay, Redis rate limit, etc.) — **requires change window, not performed in audit** |

### AUDIT-DEEP-002 — `PAYMENT_PROVIDER=null` on production

| Field | Value |
|-------|--------|
| **Severity** | CRITICAL |
| **Evidence** | SSH `.env`: `PAYMENT_PROVIDER=null`; ops script WARN: not razorpay |
| **File** | `backend/app/services/payments/null.py`; `backend/app/core/config.py` L179–180 |
| **Impact** | Subscription/checkout can grant entitlements without payment processor when null/dev checkout paths are used |
| **Resolution** | Configure `PAYMENT_PROVIDER=razorpay` + keys + webhook secret; verify billing webhooks in non-prod first |

### AUDIT-DEEP-003 — OpenAPI public on applyxai.com

| Field | Value |
|-------|--------|
| **Severity** | HIGH |
| **Evidence** | HTTP 200 on `/api/docs` and `/api/openapi.json` |
| **File** | `backend/app/main.py` L62–68 |
| **Impact** | Full API surface enumeration for attackers; incongruent with enterprise hardening |
| **Resolution** | Fix AUDIT-DEEP-001; confirm docs disabled in production |

### AUDIT-DEEP-007 — ClamAV not configured

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | Ops verify: `INFO: ClamAV not configured` |
| **File** | `backend/app/core/config.py` `CLAMAV_HOST` |
| **Impact** | Resume upload AV scan skipped |
| **Resolution** | Deploy clamd or accept documented risk for uploads |

### AUDIT-DEEP-009 — Celery beat / mock interview maintenance

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | WARN: no `abandon_stale_mock_interviews` in journal last 25h |
| **File** | `backend/tests/test_mock_interview_abandon.py`; Celery beat schedule |
| **Impact** | Stale mock sessions may persist; inconclusive without longer observation |
| **Resolution** | Confirm beat schedule on server; monitor 48h |

### AUDIT-DEEP-008 — Backups not evidenced

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `scripts/backup_postgres.sh` exists (template); SSH `crontab -l` empty |
| **File** | `scripts/backup_postgres.sh` |
| **Impact** | DR/RPO not demonstrated |
| **Resolution** | Schedule backups, test restore, document in runbook |

---

## Root cause: why `/api/health` shows `env=development`

The health endpoint returns `settings.APP_ENV` literally (`backend/app/api/health.py` L26). Production `.env` sets **`APP_ENV=development`**, so the API reports development **by configuration**, not by bug in the health handler.

Pydantic production validation **does not run** when `APP_ENV != "production"`, which explains simultaneous presence of `PAYMENT_PROVIDER=null`, public OpenAPI, and “ok” smoke tests.

---

## Monitoring

| Item | Status |
|------|--------|
| Central APM / metrics | **Not verified** in repo or SSH (no Datadog/Sentry wiring confirmed on host) |
| Structured production logging | **Partial** — journalctl samples show alembic on worker restart |
| CI | `.github/workflows/ci.yml` — backend, engine, frontend jobs |

See [`15_PRODUCTION_GAPS.md`](./15_PRODUCTION_GAPS.md) for consolidated gap list.