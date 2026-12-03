# Site audit comparison — local vs production

**Generated:** 2026-12-01  
**Local:** Vite `http://127.0.0.1:5173`, API `http://127.0.0.1:8010`  
**Production:** `https://applyxai.com`  
**Method:** Read-only HTTP checks (same surface as `scripts/smoke_production.sh`, plus marketing routes and plans).

---

## Executive summary

| Area | Result |
|------|--------|
| Core smoke (`/api/health`, `/api/site/public`, robots, agent-release) | **Match** — all HTTP 200, `success: true` where applicable |
| Public marketing pages (`/`, `/login`, `/privacy`) | **Match** — all HTTP 200 |
| Plans API | **Match** — both return plan catalogue JSON |
| SEO (`robots.txt`, `sitemap.xml`) | **Match** — identical robots rules; both serve sitemap |
| Desktop agent release | **Match** — version **1.2.22**, same download path |
| Health metadata | **Mismatch (ops)** — production reports `env: "development"` (same as local) |
| Candidate catalogue (`/api/catalogue`) | **Match** — both **404** (feature gated / not mounted for anonymous callers at time of check) |

Overall: **public site and API smoke behaviour align** between local and production. The main actionable delta is production **environment labelling** on `/api/health`, not functional outage on checked routes.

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

1. Set production `APP_ENV` (or equivalent) so `/api/health` reflects production.
2. Re-run after deploy: `BASE_URL=https://applyxai.com ./scripts/smoke_production.sh`
3. For authenticated journeys: Playwright `frontend/e2e/smoke.spec.ts` with `E2E_EMAIL` / `E2E_PASSWORD`.
4. When Phase 1 catalogue is enabled for candidates, re-compare `GET /api/catalogue` and pricing UI.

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