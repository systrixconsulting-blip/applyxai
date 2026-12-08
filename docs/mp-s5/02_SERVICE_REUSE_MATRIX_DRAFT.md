# MP-S5 — Service reuse matrix (draft)

**Status:** Superseded for detail by `03_REUSE_INVENTORY.md` (2026-12-08). Retained as quick index.  
**Classification:** `implemented` | `partial` | `reusable` | `missing` | `blocked` | `unverified`

## Eleven workers

| ID | Worker | Classification | Primary reuse / gap |
| --- | --- | --- | --- |
| 01 | Career Manager | **missing** | No durable workflow/task-graph planner. Closest: `pipeline_service`, `execution_orchestrator`, Celery schedules in `worker.py`. |
| 02 | Career Analyst | **partial** | `career_ai_service`, `ai_service`, agent chat paths; no candidate-thread “only writer” registry or verified-results contract. |
| 03 | Profile Analyst | **reusable** | `master_profile_service`, `profile_*` AI services, resume parse/intake; need provenance/gap schema for workforce memory. |
| 04 | Job Discovery Agent | **reusable** | `job_discovery.py`, discovery models/migrations `0044`/`0045`, gated by `JOB_DISCOVERY_ENABLED`. |
| 05 | Job Matching Agent | **reusable** | `job_match.py`, `job_ranker_service.py`, embeddings migration `0073`; eligibility QC incomplete as independent gate. |
| 06 | Candidate Account Creation Agent | **partial** | Strong building blocks: `employer_portals`, `portal_account_tasks`, `job_site_signup_*`, `job_signup_service` + playbooks/OTP/browser; staff API auto-signup. Missing: typed adapter contract, capability registry as reviewed matrix, MP-S5 account states, candidate approval-scoped prepare/execute/reconcile APIs, mock-first workforce flag. Live path **blocked** by flags. |
| 07 | Resume Specialist | **reusable** | `resume_service`, `resume_ai_service`, tailor/preview routes; need versioned job-specific artifact + QC linkage. |
| 08 | Cover Letter Specialist | **partial** | Cover letter fields in resume AI + `agent.py` cover-letter route; not a standalone versioned specialist with skip policy. |
| 09 | Application Manager | **reusable** | `application_preparation_service`, approvals, `application_execution_service`, `execution_orchestrator`, `mock_destination`; live submit gated. |
| 10 | Mail Manager | **partial** | `mailbox_service`, `candidate_gmail`, `mail_apply_service`, `application_email_logs`; no “authorized recruiter classify + draft only” worker contract. Outbound send must stay approval-gated. |
| 11 | Quality Control | **partial** | Scattered checks: job verification, company trust, preparation validation, ranker disclaimer. No independent PASS / PASS_WITH_WARNINGS / FAIL evidence entity. |
| — | Interview coaching | **out of registry** | `mock_interviews`, `live_interviews` — preserve outside eleven-worker registry per spec. |

## Cross-cutting platform

| Area | Classification | Notes |
| --- | --- | --- |
| Feature flags / external containment | **implemented** | `external_actions.py`, Settings validators, `test_external_actions_containment.py` (dirty tree includes further tests). |
| Workforce feature flag + `/ai/*` API family | **missing** | Spec routes not present; frontend marketing already removed (`Landing.tsx` comment). |
| Celery / Redis coordination | **reusable** | `backend/app/worker.py`; signup OTP expiry, discovery, browser recovery tasks exist. |
| Transactional outbox | **unverified / likely missing** | Need explicit inventory of outbox pattern vs direct Celery enqueue. |
| AI provider gateway | **partial** | `ai_service.py` has provider settings, retries, rough cost ledger; need allowlists/budgets per workflow. |
| Approvals | **partial** | Preparation dual approval + job brief approval refs; signup/application exact-action approvals need workforce-scoped entities. |
| Credential vault | **partial** | Ciphertext fields on portal/signup/platform accounts + Gmail vault; never put secrets in prompts (enforce in Account Creation Agent). |
| Admin ops | **partial** | Portal admin/staff APIs exist; no `/admin/ai/*` workforce overview. |

## Proposed logical entities vs existing tables

| Proposed | Existing analogue | Action |
| --- | --- | --- |
| `ai_workers` / `ai_workflows` / `ai_tasks` | None dedicated | **New** (or thin registry over Celery + new tables) |
| `ai_task_dependencies` / `ai_task_attempts` | Execution attempts / browser executions | Prefer new graph tables; reuse attempt patterns |
| `ai_conversations` / `ai_messages` | Agent/support chat fragments | **Unverified** — inventory chat tables before new |
| `ai_candidate_goals` / `ai_candidate_memory` | Preferences / master profile | Extend or new scoped memory |
| `ai_quality_reviews` | `job_verifications`, company trust | New unified QC evidence |
| `ai_approvals` | Preparation approvals | Extend model for signup vs apply exact actions |
| `portal_capabilities` | `employer_portals.account_policy` + destinations | Formalize reviewed capability registry |
| `candidate_portal_accounts` | `portal_account_tasks`, job logins | Normalize readiness states |
| `portal_registration_attempts` | `job_site_signup_jobs` | Adapt/extend for idempotency + reconcile |
| `ai_provider_usage` / `ai_audit_events` | AI cost records / admin audit | Extend |

## Account Creation adapter mapping (existing → proposed)

| Proposed | Existing symbol |
| --- | --- |
| `resolve(job)` | Portal resolution in `portal_service` / job brief / destination host matching (**validate**) |
| `prepare(candidate, destination)` | Signup field/profile requirements — **partial** |
| `execute(approval, idempotency_key)` | `job_signup_service.enqueue` / browser playbooks — live gated |
| `reconcile(attempt)` | Signup job status + OTP wait — **partial**; unknown-outcome policy needed |
| `disconnect(account)` | **missing / unverified** candidate disconnect API |

## Safety defaults for 1.3.0 initial workforce release

- Workforce flag **OFF**
- Mock registration / mock applications only
- Preserve `ALLOW_LIVE_EXTERNAL_ACTIONS=false`, `JOB_SIGNUP_AUTOMATION_ENABLED=false`
- Payment flags never unlock signup/submit

## Inventory completeness

Full symbol/route/test enumeration is in progress (parallel inventory pass). This draft is sufficient for owner architecture discussion, not for migration authoring.
