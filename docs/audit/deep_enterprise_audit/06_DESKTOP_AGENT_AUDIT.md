# 06 — Desktop agent audit (v1.2.22)

**Release identity:** Root `VERSION` → **1.2.22** (`/api/site/agent-release` local + prod).  
**Standalone agent package:** `agent/VERSION.txt` still **1.1.8** (legacy).

---

## Components

| Layer | Path | Role |
|-------|------|------|
| Electron shell | `desktop/` | `main.ts`, `electron-builder.yml`, embeds worker |
| Worker subprocess | `desktop/src/agent-process.ts` | Spawns `agent-worker.exe` |
| Python agent API client | `agent/client.py`, `desktop_worker.py` | Pairs with backend `/api/agent/*` |
| Automation engine | `automation/runner.py`, `runAiBot.py` (repo root) | LinkedIn job apply loop |
| Backend agent API | `backend/app/api/agent.py` | Pairing, polling, events, downloads |

---

## Verified (static / API)

| Check | Result |
|-------|--------|
| Download endpoint | `/api/site/agent-release` → `download_url` `/api/automation/desktop-agent/download` |
| Pairing rate limits | `agent.py` L29–33 `10/minute` |
| Device auth | Bearer token via `get_current_device` (not cookies) |
| Auto-update hook | `desktop/src/autoUpdate.ts` |
| Human connect approval | `connect/start` + `connect/poll` — user approves in browser |
| Worker wake port | `AGENT_WAKE_PORT` in `desktop/src/config.ts` |

---

## Not executed in audit

| Check | Reason |
|-------|--------|
| Installer run / startup | No non-destructive Windows UI automation requested |
| Full apply loop on Naukri/LinkedIn | User forbade real third-party interaction |
| Binary signature / code signing | Not in repo evidence |

---

## Issues

### AUDIT-DEEP-010 — Version file drift in `agent/`

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | `agent/VERSION.txt` 1.1.8 vs `VERSION` 1.2.22 |
| **Impact** | Wrong version reported if legacy standalone agent used |
| **Resolution** | Align or mark deprecated |

### AUDIT-DEEP-021 — Worker binary presence environment-dependent

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `agent-process.ts` searches `resourcesPath` and `dist/agent-worker.exe` |
| **Impact** | Dev machines without built worker see warnings |
| **Resolution** | Release pipeline must ship installer with worker (CI `engine` job) |

### AUDIT-DEEP-022 — Logging to local files

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | `automation/runner.py` run workspace `engine.log`, `events.jsonl` |
| **Impact** | Support depends on user supplying logs |
| **Resolution** | Optional upload to `/api/agent` event batch (implemented — verify retention) |

---

## Tests

| Suite | Result |
|-------|--------|
| `test_agent_connect.py` | Pass (168 bundle) |
| `test_automation_api.py` | Pass (168 bundle) |
| `tests/test_agent_credentials.py` | CI engine job (not run locally — import path) |

---

## Verdict

Desktop integration **architecturally complete** (pairing, device auth, update channel). **Operational readiness** depends on production `APP_ENV`, migration, and signed release artifacts — **CONDITIONAL** for beta users with documented controls.