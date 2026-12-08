# Change log — remediation wave R0/R1 (partial R2)

Uncommitted working tree preserved; these are additional remediation edits.

| Area | Files |
| --- | --- |
| Fail-closed config | `backend/app/core/config.py`, `.env.example` |
| External action gates | `backend/app/core/external_actions.py` (new), `startup_validation.py` |
| Apply / signup / pool | `application_execution_service.py`, `browser_apply_service.py`, `linkedin_easy_apply_service.py`, `naukri_apply_service.py`, `facebook_jobs_apply_service.py`, `job_signup_service.py`, `browser_pool_service.py` |
| Free resume quota | `backend/app/core/plans.py` (`resumes: 1`) |
| Tests | `test_external_actions_containment.py` (new), `test_isolation.py`, `test_portal_system.py`, `test_settings.py` |
| Evidence | `docs/audit/production_remediation_20261207/*` |
