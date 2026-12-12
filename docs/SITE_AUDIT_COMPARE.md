# Site audit comparison — local vs production

## Soft-launch refresh — 2026-12-12 (1.3.0)

**Production:** `https://applyxai.com`  
**Posture:** [docs/SOFT_LAUNCH_1_3_0.md](./SOFT_LAUNCH_1_3_0.md)  
**Method:** `smoke_production.sh` + `verify_production_ops.sh` + public HTTPS checks.

| Check | Production result |
|-------|-------------------|
| `GET /api/health` | 200 — `version: 1.3.0`, **`env: production`** |
| `GET /api/site/public` | 200 |
| `GET /api/site/robots.txt` | 200 — `User-agent: *` |
| `GET /api/site/agent-release` | 200 — **version 1.3.0**, download `/api/automation/desktop-agent/download` |
| Desktop installer on host | `dist/ApplyXAI-Desktop-Setup.exe` (+ `-v1.3.0.exe`) present |
| `GET /api/catalogue` | **404** (monetization catalogue OFF) |
| `verify_production_ops.sh` | **OK** (warn: payment≠razorpay expected; ClamAV info; mock abandon log warn OK) |
| systemd | backend + celery **active**; backup timer **enabled** |
| Alembic | **0089** |

**Closed since 2026-12-01 audit:** production no longer reports `env: development`; agent-release aligned to **1.3.0**.

---

**Original compare generated:** 2026-12-01  
**Local (historical):** Vite `http://127.0.0.1:5173`, API `http://127.0.0.1:8010`  
**Production:** `https://applyxai.com`  
**Method:** Read-only HTTP checks (same surface as `scripts/smoke_production.sh`, plus marketing routes and plans).

---

## Executive summary (2026-12-01 baseline)

| Area | Result |
|------|--------|
| Core smoke (`/api/health`, `/api/site/public`, robots, agent-release) | **Match** — all HTTP 200, `success: true` where applicable |
| Public marketing pages (`/`, `/login`, `/privacy`) | **Match** — all HTTP 200 |
| Plans API | **Match** — both return plan catalogue JSON |
| SEO (`robots.txt`, `sitemap.xml`) | **Match** — identical robots rules; both serve sitemap |
| Desktop agent release | **Match** — version **1.2.22**, same download path *(superseded 2026-12-12 → 1.3.0)* |
| Health metadata | **Mismatch (ops)** — production reported `env: "development"` *(fixed 2026-12-12 → `production`)* |
| Candidate catalogue (`/api/catalogue`) | **Match** — both **404** (feature gated / not mounted for anonymous callers at time of check) |

Overall (baseline): **public site and API smoke behaviour align** between local and production. The main actionable delta was production **environment labelling** on `/api/health` — **resolved at soft-launch**.

---

## Route matrix

| Check | Local | Production |
|-------|-------|------------|
| `GET /api/health` | 200 | 200 |
| `GET /api/site/public` | 200 | 200 |
| `GET /api/site/agent-release` | 200 | 200 |
| `GET /api/site/robots.txt` | 200 | 200 |
| `GET /api/site/sitemap.xml` | 200 | 200 |
| `GET /api/plans` | 200 | 200 |
| `GET /` (SPA) | 200 (5173) | 200 |
| `GET /login` | 200 | 200 |
| `GET /privacy` | 200 | 200 |
| `GET /api/catalogue` | 404 | 404 |

---

## Payload comparison

### `/api/health`

| Field | Local | Production |
|-------|-------|------------|
| `status` | `ok` | `ok` |
| `app` | `ApplyXAI` | `ApplyXAI` |
| `version` | `0.1.0` | `0.1.0` |
| `env` | `development` | `development` |
| `automation_poll` | `resume-idle-v2` | `resume-idle-v2` |

**Note:** Production should normally expose `env: "production"` (or similar) for operators and monitoring. Verify `.env` / `APP_ENV` on the server.

### `/api/site/public`

Top-level keys: **identical** — `branding`, `banner`, `landing`, `legal`, `seo`.

(CMS-driven text fields were empty in both responses at check time; structure parity only.)

### `/api/site/agent-release`

| Field | Local | Production |
|-------|-------|------------|
| `version` | `1.2.22` | `1.2.22` |
| `download_url` | `/api/automation/desktop-agent/download` | same |

### `/api/site/robots.txt`

Both responses include the same `User-agent`, `Allow`/`Disallow` rules, and `Sitemap: https://applyxai.com/sitemap.xml`.

---

## Gaps vs full “codebase audit”

This document is **runtime / public-site** comparison only. It does **not** replace:

- Historical reports such as `APPLYX_AI_COMPLETE_AUDIT.md` (not present in git history) and [archived `AUDIT.md`](./archive/AUDIT.md).
- Monetization gate evidence under `docs/monetization/`.
- Desktop Naukri/LinkedIn worker audit (separate automation scope).
- On-host ops checks (`scripts/verify_production_ops.sh` — systemd, Redis rate limit, Celery beat).

---

## Recommended follow-ups

1. ~~Set production `APP_ENV` so `/api/health` reflects production.~~ **Done 2026-12-12.**
2. Re-run after each deploy: `BASE_URL=https://applyxai.com ./scripts/smoke_production.sh`
3. For authenticated journeys: Playwright `frontend/e2e/smoke.spec.ts` with `E2E_EMAIL` / `E2E_PASSWORD`.
4. When Phase 1 catalogue is enabled for candidates, re-compare `GET /api/catalogue` and pricing UI.
5. Soft-launch notes (SMTP/Authenticode waivers, Form F DEFER; ClamAV enabled): see [SOFT_LAUNCH_1_3_0.md](./SOFT_LAUNCH_1_3_0.md).

---

## How to refresh this report

```powershell
# From repo root — quick health compare
Invoke-WebRequest http://127.0.0.1:8010/api/health -UseBasicParsing
Invoke-WebRequest https://applyxai.com/api/health -UseBasicParsing
```

```bash
BASE_URL=http://127.0.0.1:8010 ./scripts/smoke_production.sh
BASE_URL=https://applyxai.com ./scripts/smoke_production.sh
```