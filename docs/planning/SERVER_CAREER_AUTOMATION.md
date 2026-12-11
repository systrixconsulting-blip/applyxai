# Server-side career automation

**Status:** Implemented (local)  
**Owner decision:** Desktop app is view + mock/live interview + chat only. Apply / signup / profile fill / LinkedIn sync run on the server (central Chromium / Playwright).

## Pipeline

1. Internal Agent **verifies** the candidate job brief.  
2. `career_automation_service.start_from_brief_verify` creates a durable `career_workflows` row + `search` step.  
3. `approve_and_run` / Celery `career-automation-tick` advances: search → match → **signup** (if vault missing) → **profile_fill** → apply_browser | apply_mail.  
4. Apply reuses `job_brief_service._auto_apply_one` → prep → Playwright execution or `mail_apply_service`.  
5. SMS OTP → candidate chat (`resume_with_sms_otp`). Email OTP → Gmail vault poll.  
6. Captcha → optional Admin 2Captcha/CapSolver (one attempt) → otherwise `needs_agent`.  
7. After auto-signup succeeds, `job_site_profile_fill_service.enqueue_fill` fills the board account from Master Profile.

## Account fill (Master Profile → board)

- Table: `job_site_profile_completions` (percent, missing_sections, status).  
- Service: `job_site_profile_fill_service` with adapters for every `SIGNUP_URLS` key (LinkedIn + Naukri deep; others best-effort).  
- LinkedIn profile sync: `linkedin_profile_playwright_service` + Celery `applyxai.run_linkedin_profile_sync` (no desktop).  
- Staff: Internal Logins → Fill profile / completeness %. Candidate Vault shows the same.  
- Apply gate: registration-required boards need vault login + completeness ≥ `JOB_SITE_PROFILE_APPLY_GATE_PERCENT` (default 40).

## Flags (defaults ON)

- `ALLOW_LIVE_EXTERNAL_ACTIONS`
- `PLAYWRIGHT_RUNTIME_ENABLED`
- `BROWSER_WORKERS_ENABLED`
- `DESTINATION_INTEGRATIONS_ENABLED`
- `JOB_SIGNUP_AUTOMATION_ENABLED`
- `JOB_DISCOVERY_ENABLED`

Unit tests force these **off** in `conftest.py` for isolation.

## Captcha admin

Admin → Settings → Integrations → Captcha solver (`PUT /api/admin/settings/captcha`).  
Encrypted key in `platform_settings.browser`; env fallback `CAPTCHA_API_KEY` / `CAPTCHA_PROVIDER`.

## Desktop

`POST /api/automation/start` starts **server** career automation (no `NO_AGENT`).  
`POST /api/automation/profile-sync/start` queues **server** LinkedIn sync (requires Vault LinkedIn login, not a paired device).

The packaged `agent-worker.exe` remains for **device wake/pairing only**.  
`agent/supervisor.py` **refuses all desktop engine runs** (apply and profile sync).  
Legacy `queue_legacy_agent_run` is test-only.

## Non-goals

Guaranteed green “100%” badge on every live board UI forever. Captcha / OTP / Connections / endorsements / verifications remain honest pauses or manual checklist.

## Acceptance checklist

- [x] Brief verify creates career workflow  
- [x] Candidate Start automation works without desktop  
- [x] Captcha provider + key save in admin (no plaintext on GET)  
- [x] SMS OTP chat resume; email OTP with Gmail vault  
- [x] Server LinkedIn profile sync readiness without device  
- [x] Profile fill adapters for all SIGNUP_URLS  
- [x] Career enqueue signup → profile_fill → apply  
- [x] Desktop supervisor refuses profile sync + apply  
- [x] Celery beat runs `applyxai.career_automation_tick` every 60s (`backend/app/worker.py`)  
- [x] Admin workers shows Playwright / CDP readiness (`admin_service.workers` → Admin Settings)  
