# Account profile fill — acceptance

## LinkedIn (server)

1. Candidate has Master Profile + LinkedIn Vault login (no desktop).  
2. `GET /api/automation/profile-sync/readiness` → ready.  
3. `POST /api/automation/profile-sync/start` queues Celery `run_linkedin_profile_sync`.  
4. Automation logs show `profile_section_*` / `profile_sync_finished`.  
5. Staff can start the same via `POST /api/staff/candidates/{id}/profile-sync/start`.

## All boards

1. After auto-signup succeeds, profile fill is enqueued automatically.  
2. Staff Logins shows Profile % + **Fill profile**.  
3. Candidate Vault shows completeness + Fill profile.  
4. Career apply path: missing vault → `signup` → `profile_fill` → `apply_*`.  
5. Completeness below gate blocks browser apply with a clear reason.

## Honest pauses

OTP / captcha / identity → status `paused` + `intervention_type`; manual checklist (connections/endorsements) always listed in LinkedIn missing_sections.
