# Phase 17.1 — Dependency Reproducibility Baseline (M17.1-E)

**Date:** 2026-12-03  
**Scope:** Python manifests (`requirements.txt`, `backend/requirements.txt`, `requirements-dev.txt`), Frontend (`frontend/package.json`, `frontend/package-lock.json`), Desktop (`desktop/package.json`, `desktop/package-lock.json`), CI workflow (`.github/workflows/ci.yml`), and Staging Docker image (`backend/Dockerfile.staging`)  
**Policy observed:** Read-only audit; **no** blanket upgrades/downgrades performed and **no** global Node.js changes made.

---

## 1. Observed Runtime Versions vs. CI / Container Targets

| Component | Local Environment (Observed 2026-12-03) | CI (`.github/workflows/ci.yml`) | Staging Image (`backend/Dockerfile.staging`) | Drift / Risk |
|---|---|---|---|---|
| **Python** | `3.12.10` (`.\venv\Scripts\python.exe`) | `3.12` (`actions/setup-python@v5`) | `python:3.12-slim` | Patch parity depends on runner/base image build date; no `.python-version` / `runtime.txt` |
| **Node.js** | `v26.13.0` | `22` (`actions/setup-node@v4`) | N/A (backend image) | **HIGH:** Local Node `v26` is two major releases ahead of CI Node `22`; `frontend/package-lock.json` was generated/resolved with modern npm & packages (`@types/node ^26.6.4`) |
| **npm** | `11.20.0` | Bundled with Node 22 (`npm 10.x`) | N/A | Lockfile format `lockfileVersion: 3` compatible, but minor peer-tree differences possible during `npm ci` on CI |
| **Desktop in CI** | Local `desktop/` (`v1.2.22`) | **Not present in `.github/workflows/ci.yml`** | N/A | Desktop `tsc` / `electron-builder` unvalidated in CI |

---

## 2. Python Dependency Inventory & Constraint Drift

### 2.1 Installed Core Packages (`venv`) vs. Manifest Specifiers

| Package | Manifest File & Specifier | Installed (`venv`) | Observed Compatibility / Drift Finding |
|---|---|---|---|
| `fastapi` | `backend/requirements.txt`: `fastapi>=0.115,<1` | `0.165.0` | Broad `<1` range pulled `0.165.0` (which in turn required `starlette==1.10.0`) |
| `starlette` | Transitive via `fastapi` | `1.10.0` | Preferentially imports `httpx2` in `starlette.testclient` |
| `httpx` | `backend/requirements.txt`: `httpx>=0.27,<1` | `0.29.0` | Installed alongside `httpx2==2.17.0` pulled by `starlette==1.10.0`; `IndexedCookieJar` vs `CookieJar` domain sorting surfaced M17.1-B |
| `httpx2` | Transitive via `starlette==1.10.0` | `2.17.0` | **Direct cause** of different cookie jar behavior vs `httpx` 0.27/0.29 when setting cookies without domain |
| `httpcore` / `httpcore2` | Transitive | `1.0.9` / `2.17.0` | Dual stack active inside `venv` |
| `pydantic` | `backend/requirements.txt`: `pydantic>=2.7,<3` | `2.14.4` | Unpinned minor drift across fresh installs |
| `pydantic-settings` | `backend/requirements.txt`: `pydantic-settings>=2.3,<3` | `2.16.3` | Unpinned minor drift |
| `sqlalchemy` | `backend/requirements.txt`: `sqlalchemy>=2.0.30,<2.1` | `2.0.58` | Broad minor range |
| `alembic` | `backend/requirements.txt`: `alembic>=1.13,<2` | `1.20.1` | Broad minor range |
| `psycopg` | `backend/requirements.txt`: `psycopg[binary]>=3.2,<4` | `3.3.9` | Broad minor range |
| `celery` | `backend/requirements.txt`: `celery[redis]>=5.4,<6` | `5.7.0` | Broad minor range |
| `redis` | Transitive via `celery[redis]` | `8.2.0` | Major `8.x` unpinned by `celery[redis]` |
| `playwright` | `backend/requirements.txt`: `playwright==1.65.3` | `1.65.3` | **Exact pin (`==`)** — good; note frontend `@playwright/test` resolved to `1.64.1` (minor skew) |
| `publicsuffixlist` | `backend/requirements.txt`: `publicsuffixlist==1.1.2.20261130` | `1.1.2.20261130` | **Exact pin (`==`)** — good |
| `argon2-cffi` | `backend/requirements.txt`: `argon2-cffi>=23.1,<26` | `25.1.0` | Broad major range (`23`–`25`) |
| `cryptography` | `backend/requirements.txt`: `cryptography>=42,<46` | `45.0.7` | Broad major range (`42`–`45`) |
| `PyJWT` | `backend/requirements.txt`: `PyJWT>=2.9,<3` | `2.15.1` | Broad minor range |
| `limits` | `backend/requirements.txt`: `limits>=3.13,<6` | `5.8.0` | Broad major range (`3`–`5`) |
| `pytest` | `requirements-dev.txt`: `pytest>=8,<9` | `8.4.2` | Broad minor range |
| `pytest-asyncio` | `requirements-dev.txt`: `pytest-asyncio>=0.24,<1` | `0.26.0` | Broad minor range (`asyncio_mode = auto` in `pytest.ini`) |
| `langchain` | `requirements.txt`: `langchain==1.3.14` | `1.3.14` | **Exact pin (`==`)** |
| `langchain-openai` | `requirements.txt`: `langchain-openai==1.4.2` | `1.4.2` | **Exact pin (`==`)** |
| `langchain-google-genai` | `requirements.txt`: `langchain-google-genai==4.3.2` | `4.3.2` | **Exact pin (`==`)** |
| `langgraph` | `requirements.txt`: `langgraph==1.2.10` | `1.2.10` | **Exact pin (`==`)** |
| `selenium` | `requirements.txt`: **unconstrained** (`selenium`) | `4.54.0` | **HIGH DRIFT:** no upper bound at all |
| `undetected-chromedriver` | `requirements.txt`: **unconstrained** | `3.5.5` | **HIGH DRIFT:** unpinned runtime scraper dependency |
| `requests`, `flask`, `pyautogui`, `soundcard`, `numpy`, `setuptools` | `requirements.txt`: **unconstrained** | e.g. `requests==2.34.2` | **HIGH DRIFT:** completely unpinned in `requirements.txt`; no Python lockfile (`requirements.lock` / `pip-compile`) |

### 2.2 Python Drift Assessment

1. **No Python lockfile exists:** Fresh installs in CI (`.github/workflows/ci.yml`), staging Docker (`backend/Dockerfile.staging`), and local `venv` run `pip install -r requirements.txt -r backend/requirements.txt -r requirements-dev.txt` without constraints/hashes. Two builds days apart can silently resolve different minor/major transitive dependencies (e.g., `starlette 1.10.0` + `httpx2 2.17.0` vs earlier `starlette 0.4x` + `httpx 0.28.x`).
2. **Root `requirements.txt` mixes unpinned engine/agent libs** (`selenium`, `requests`, `flask`, `numpy`, `setuptools`, `pyautogui`, `soundcard`) with strictly pinned LangChain libraries.
3. **`backend/requirements.txt` uses multi-major ranges** (`cryptography>=42,<46`, `limits>=3.13,<6`, `fastapi>=0.115,<1`, `httpx>=0.27,<1`), making deterministic staging builds impossible without a compiled lockfile.

---

## 3. Frontend & Desktop Manifest / Lockfile Audit

### 3.1 Frontend (`frontend/package.json` & `frontend/package-lock.json`)

- **Lockfile present:** `frontend/package-lock.json` (`lockfileVersion: 3`, `5,444` lines).
- **Declared vs. Locked Versions (selected critical packages):**

| Package | `frontend/package.json` | `frontend/package-lock.json` | Notes |
|---|---|---|---|
| `react` / `react-dom` | `^19.3.0` | `19.3.0` | Exact caret match in lockfile |
| `vite` | `^8.3.3` | `8.3.3` | Locked via `npm ci` in CI |
| `typescript` | `^7.0.2` | `7.0.2` | Note TS `7.0.2` in frontend vs `5.9.3` in desktop |
| `vitest` | `^5.0.3` | `5.0.3` | Passes 36 files / 166 tests |
| `@playwright/test` | `^1.56.1` | `1.64.1` | Drifted from backend `playwright==1.65.3` |
| `@types/node` | `^26.6.4` | `26.6.4` | Aligned with local Node `v26.13.0`, ahead of CI Node `22` |

- **Finding:** CI correctly uses `npm ci` against `frontend/package-lock.json`, preventing accidental runtime drift during CI, **but** Node `v26` locally vs `22` in CI + `@types/node ^26.6.4` means local `node_modules` was generated on Node 26 and CI has `node-version: "22"` without an `engines` field in `frontend/package.json`.

### 3.2 Desktop (`desktop/package.json` & `desktop/package-lock.json`)

- **Lockfile present:** `desktop/package-lock.json` (`lockfileVersion: 3`, `6,457` lines).
- **Version mismatch detected:** `desktop/package.json` declares `"version": "1.2.22"` (matching `VERSION`), whereas `desktop/package-lock.json` still records `"version": "1.2.21"` at lines 3 and 8 (`package-lock.json` was not refreshed when `VERSION` bumped `1.2.21 -> 1.2.22`).
- **Declared vs. Locked Versions:**

| Package | `desktop/package.json` | `desktop/package-lock.json` |
|---|---|---|
| `electron` | `^33.2.0` | `33.4.11` |
| `electron-builder` | `^25.1.8` | `25.1.8` |
| `electron-updater` | `^6.6.2` | `6.6.2` |
| `express` | `^4.21.2` | `4.21.2` |
| `http-proxy-middleware` | `^3.0.3` | `3.0.3` |
| `keytar` | `^7.9.0` | `7.9.0` |
| `typescript` | `^5.7.2` | `5.9.3` |

---

## 4. Recommended Reproducible Dependency Strategy (No Blanket Upgrades Now)

Execute in **M17.2 / Staging Stabilization** (only after Phase 17.1 Git baseline approval):

1. **Generate compiled Python lockfiles (`uv pip compile` or `pip-tools`):**
   - Keep `requirements.txt`, `backend/requirements.txt`, and `requirements-dev.txt` as top-level inputs, but generate `requirements.lock` / `backend/requirements.lock` (frozen from the validated Python 3.12 environment, e.g., `pip freeze` / `pip-compile --generate-hashes`) and install from `-r ... -c requirements.lock` in `backend/Dockerfile.staging` and `.github/workflows/ci.yml`.
2. **Tighten unpinned root packages (`requirements.txt`):**
   - Add conservative upper-bound caps (`<next_major`) around `selenium`, `undetected-chromedriver`, `flask`, `requests`, `numpy`, `setuptools`, `pyautogui`, `soundcard` matching the currently tested versions so fresh local venvs cannot break unexpectedly.
3. **Align CI & local Node versions cleanly without disturbing other host projects:**
   - Decide single Node LTS baseline (either `22.x` in `.nvmrc` + `engines` or upgrade CI `node-version` after verifying all packages) without mutating system-wide Node mid-M17.1; document local Node version check in setup runbook.
4. **Sync `desktop/package-lock.json` on next deliberate version bump (`npm install --package-lock-only`):**
   - Do **not** change `1.2.22` during M17.1; fix `scripts/build_desktop.ps1` / release checklist for future releases so `package-lock.json` header `"version"` stays aligned with `VERSION`.
5. **Align Playwright versions (`@playwright/test` vs `backend/requirements.txt`):**
   - Keep `playwright==1.65.3` synced with staging image Chromium install step (`python -m playwright install chromium`) and add a desktop `npm ci && npx tsc --noEmit` job to `.github/workflows/ci.yml`.
