# 07 — Naukri and LinkedIn automation

**Scope:** Code and unit tests only — **no live portal login or job submission**.

---

## Code map

| Portal | Implementation | Tests |
|--------|----------------|-------|
| LinkedIn apply | `runAiBot.py`, `automation/runner.py` | Engine tests in CI; `test_automation_api.py` |
| LinkedIn profile sync | `automation/linkedin_profile/sync.py`, `runLinkedInProfileSync.py` | `test_linkedin_profile_sync_api.py`, `test_profile_sync_e2e.py` |
| Naukri apply | `automation/sources/naukri.py`, `naukri_links.py` | `tests/test_naukri_apply_loop.py`, `tests/test_challenges.py` |
| Challenges / captcha | `automation/sources/challenges.py` | `test_challenges.py` |
| Source rotation | `automation/sources/rotation.py` | Admin job sources in `test_platform_settings.py` |

---

## Feature gating

| Control | Location |
|---------|----------|
| `ENABLE_NAUKRI` env | `config.py` L37 |
| Admin job source toggles | Platform settings (`linkedin`, `naukri`) |
| Run kind `linkedin_profile_sync` | Migration 0033; agent overview |

---

## Human-in-the-loop

- Pause/stop via control file (`automation/runner.py` docstring L11–13)
- Login challenges emit `login_required` (`test_naukri_apply_loop.py`, `test_challenges.py`)
- Duplicate prevention: history CSVs in workspace (`runner.py` L7–8)
- Duplicate applications: backend application status + engine history

---

## Issues

### AUDIT-DEEP-023 — Naukri disabled by default

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `ENABLE_NAUKRI=False` default |
| **Impact** | Naukri path inactive until admin/env enable |
| **Resolution** | Document enablement + staging validation |

### AUDIT-DEEP-024 — Fragile against portal UI changes

| Field | Value |
|-------|--------|
| **Severity** | HIGH (operational) |
| **Evidence** | Selenium-style scripts in `naukri.py` / engine |
| **Impact** | Breakage without monitoring |
| **Resolution** | Staging smoke + versioned engine releases |

### AUDIT-DEEP-025 — Root `tests/test_*` not collected in default audit run

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | `pytest tests/test_naukri_apply_loop.py` collection error locally |
| **Impact** | CI `engine` job runs packaging/credentials tests — extend local docs |
| **Resolution** | Run `python -m pytest tests/...` with `APP_ENV=test` per CI |

---

## Verdict

Automation **implemented with tests for challenge handling and honesty constraints** (no fake success on captcha). **NO-GO** for unattended enterprise scale without monitoring, staging proof, and legal/compliance review of auto-apply.