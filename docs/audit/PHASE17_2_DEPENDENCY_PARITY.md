# Phase 17.2 — Development Dependency Reproducibility Parity

**Execution Date:** 2026-12-03
**Repository:** `D:\xampp\htdocs\applyxainew`
**Branch:** `socialapp`
**Status:** **BASELINE RECORDED (NO BLANKET UPGRADES EXECUTED)**

---

## 1. Python Runtime & Package Parity (`venv` vs Requirements vs Staging Image)

- **Local Interpreter:** Python `3.12.10` (`MSC v.1943 64 bit AMD64`)
- **CI (`.github/workflows/ci.yml`):** `python-version: "3.12"`
- **Staging Container (`backend/Dockerfile.staging`):** `FROM python:3.12-slim`

| Package | Local `venv` | Spec (`requirements.txt` / `backend/requirements.txt`) | Parity Note |
|---|---|---|---|
| `fastapi` | `0.165.0` | `>=0.115,<1` | Unpinned upper minor; staging uses loose ranges too |
| `starlette` | `1.10.0` | Transitive (`fastapi`) | Matches FastAPI 0.165.0 |
| `httpx` | `0.29.0` | `>=0.27,<1` | M17.1-B `httpx2` cookie jar issue handled in `test_auth_api.py` |
| `playwright` | `1.65.3` | `==1.65.3` | Exact pin; Chromium `1255` installed on `D:\Playwright\applyxainew` |
| `psycopg` / `psycopg-binary` | `3.3.9` | `psycopg[binary]>=3.2,<4` | Compatible (`libpq-dev` + wheel in staging) |
| `redis` | `8.2.0` | Transitive (`celery[redis]`) | High major `8.x`; verify live `redis-py` in M17.3 staging container |
| `celery` | `5.7.0` | `celery[redis]>=5.4,<6` | Compatible; solo pool on Windows, prefork/threads on Linux |
| `sqlalchemy` | `2.0.58` | `>=2.0.30,<2.1` | Compatible |
| `alembic` | `1.20.1` | `>=1.13,<2` | Compatible |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.3` | `>=2.7,<3` / `>=2.3,<3` | Compatible |
| `argon2-cffi` / `cryptography` / `PyJWT` / `pyotp` | `25.1.0` / `45.0.7` / `2.15.1` / `2.12.4` | Bounded ranges | Compatible |
| `langchain` / `langchain-openai` / `langchain-google-genai` / `langgraph` | `1.3.14` / `1.4.2` / `4.3.2` / `1.2.10` | Exact pins | Locked identically |

---

## 2. Node.js, npm & Lockfile Parity

| Dimension | Local Host | CI (`.github/workflows/ci.yml`) | Drift / Risk |
|---|---|---|---|
| Node.js runtime | **`v26.13.0`** | **`22`** (`node-version: "22"`) | Local Node 26 exceeds CI Node 22 LTS; do not change global Node (protects `Applyxaipro`) |
| npm | `11.20.0` | Bundled with Node 22 (`npm 10.x`) | Harmless `npm warn Unknown env config "devdir"` locally |
| `frontend/package-lock.json` | `lockfileVersion: 3` (`vite 8.3.3`, `vitest 5.0.3`, `typescript 7.0.2`, `react 19.3.0`, `@playwright/test 1.64.1`) | `npm ci` against `frontend/package-lock.json` | Frontend `@playwright/test` (`1.64.1` → `chromium-1248`) differs by 1 minor from Python `playwright==1.65.3` (`chromium-1255`); both cached separately on `D:\Playwright\applyxainew` |
| `desktop/package-lock.json` | `lockfileVersion: 3`, **`version: 1.2.22`** (synced from `1.2.21`), `electron 33.4.11`, `electron-builder 25.1.8`, `electron-updater 6.8.9`, `typescript 5.9.3` | Not in CI | Metadata aligned cleanly without dependency upgrades |

---

## 3. Recommended Reproducible Environment Strategy & Unresolved Risks

1. **Python lockfile for staging builds (M17.3 prerequisite):** Generate an audited `requirements.lock` (e.g., `pip freeze` or `pip-compile --generate-hashes` inside `python:3.12-slim`) so `backend/Dockerfile.staging` does not drift across rebuilds on unpinned upper bounds (`fastapi>=0.115,<1`, `redis` 8.x, `uvicorn`, `pydantic`).
2. **Project-scoped Node 22 parity:** Use a directory-scoped `.nvmrc` (`22`) with `fnm` / `nvm-windows` only per shell session if CI parity testing is needed — never alter the global system `node` binary that `Applyxaipro` may use.
3. **Playwright alignment:** Either keep `D:\Playwright\applyxainew` holding both `1255` and `1248`, or align `@playwright/test` to `1.65.x` in a dedicated future frontend dependency maintenance slice so only one Chromium revision is downloaded.
4. **Unresolved dependency advisories / security audit:** Desktop `npm install --package-lock-only` reported `22 vulnerabilities (4 moderate, 16 high, 2 critical)` in transitive Electron/builder dev/runtime trees; defer `npm audit` / `pip-audit` remediation to the dedicated pre-release security milestone without breaking locked builds mid-phase.
