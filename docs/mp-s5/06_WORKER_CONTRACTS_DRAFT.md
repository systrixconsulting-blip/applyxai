# MP-S5 — Eleven worker contracts (draft)

**Status:** Proposed design from inventory `03_REUSE_INVENTORY.md`. Not source-certified.  
**Common fields every worker must expose:** stable ID, typed I/O, allowed tools, candidate scope, timeout, retry policy, configuration version, audit events.

## Shared rules

- Candidate scope is mandatory; never trust client-supplied candidate identity.
- Side effects recheck authorization immediately before execute.
- Deterministic safety failures cannot be overridden by LLM output.
- Interview coaching is **not** in this registry.

| ID | Worker | Input (min) | Output (min) | Allowed tools (reuse) | Timeout / retry (proposed) |
| --- | --- | --- | --- | --- | --- |
| 01 | Career Manager | candidate_id, goals_ref, budget | workflow_id, task_graph, schedule | pipeline, brief journey, task engine | 60s plan; bounded replan; escalate on FAIL |
| 02 | Career Analyst | conversation_id, workflow_id | message, clarifications, approval prompts | `career_ai_service`, brief suggest/score, chat | 45s; 1 retry soft LLM errors |
| 03 | Profile Analyst | candidate_id, profile_version | verified_facts, gaps, provenance | master profile + profile AI suite | 90s; no invent |
| 04 | Job Discovery | goals, sources allowlist | job_ids, freshness, dedupe report | `job_discovery`, brief search | per-source lease; respect `JOB_DISCOVERY_ENABLED` |
| 05 | Job Matching | candidate_id, job_ids, prefs | ranked list, evidence, eligibility flags | `job_match`, `job_ranker_service` | 30s batch; no live side effects |
| 06 | Account Creation | candidate_id, job_id, career_url, portal/tenant, profile_version, workflow_id | account_state, readiness_ts, attempt_id, mock_flag | portal resolve, signup adapter (mock/live), vault refs | long-running; no blind retry on UNKNOWN |
| 07 | Resume Specialist | job_id, profile_version | artifact_id, version, provenance | `resume_ai_service`, PDF/DOCX checks | 120s |
| 08 | Cover Letter | job_id, resume_artifact | letter_artifact \| skipped | cover-letter prompts / screening | 60s; skip if unnecessary |
| 09 | Application Manager | job_id, artifacts, account_readiness | package_id, mock/live outcome | prep + execution + mock destination | FSM-bound; separate apply approval |
| 10 | Mail Manager | candidate_id, mailbox scope | classifications, draft_ids | mailbox, mail_apply draft, Gmail vault | no send without approval |
| 11 | Quality Control | stage, artifacts, evidence | PASS \| PASS_WITH_WARNINGS \| FAIL | verification, trust, validation hooks | independent; never silent-edit |

## Worker 06 — Account Creation states

`NOT_REQUIRED` · `EXISTING_UNVERIFIED` · `APPROVAL_REQUIRED` · `QUEUED` · `REGISTERING` · `VERIFICATION_REQUIRED` · `READY` · `MANUAL_REQUIRED` · `BLOCKED` · `FAILED` · `UNKNOWN_OUTCOME` · `REVOKED`

- `READY` requires verified portal evidence.  
- Mock readiness must set `mock_flag=true` and never satisfy live submission gates.  
- Adapter: `resolve` → `prepare` → `execute(approval, idempotency_key)` → `reconcile` → `disconnect`.

## Dependency (from MP-S5 §3)

Matching → eligibility QC → account resolution → approval (if needed) → registration → verification → account readiness.  
Document tasks may run in parallel after matching. Submission cannot proceed if portal requires account and readiness ≠ READY (live) / mock-READY (mock mode only).
