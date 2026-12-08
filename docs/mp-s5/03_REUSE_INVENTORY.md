# MP-S5 — Reuse inventory (repository validated)

**Date:** 2026-12-08  
**Repo:** `D:\xampp\htdocs\applyxainew`  
**Baseline:** `VERSION` = `1.2.27` · Alembic head revision id = **`0074`**  
**Classification:** `implemented` | `partial` | `reusable` | `missing` | `blocked` | `unverified`  
**Source:** Principal-engineer verification + dedicated inventory pass. Design status only — not implementation certification.

**Headline:** No AI workforce registry, Career Manager orchestrator, worker lifecycle, prompt/tool versioning, or memory policy. Domain services are **reusable** under new worker wrappers. Live apply/signup remain **blocked** by fail-closed flags. Docs historically mark MP-S5 / MP-CH-06 as NOT_STARTED.

---

## 0. Version and migration anchors

| Item | Path / symbol | Status | Note |
| --- | --- | --- | --- |
| Product version | `VERSION` → `1.2.27` | implemented | Authoritative |
| Settings default | `config.py` `APP_VERSION = "0.1.0"` | partial | Stale vs `VERSION` |
| Desktop agent | `agent/VERSION.txt` → `1.1.8` | implemented | Separate product |
| Alembic head | `revision = "0074"` / `down_revision = "0073"` | implemented | Id is `0074`, not filename |
| Entry gate (prior) | `docs/audit/.../MP_S5_ENTRY_READINESS.md` | reusable | Superseded for sequencing by `00_BASELINE_VERIFICATION.md` freeze gate |

---

## 1. Eleven logical workers

### 01 Career Manager — **missing** (human Internal Agent implemented)

- No `CareerManager` / `AiWorker` registry.
- Human ops: `api/staff.py`, `frontend/src/pages/internal/*`, staff RBAC.
- Journey proxies: `job_brief_service`, `pipeline_service`, `application_preparation_service.pipeline_view`.
- Reuse as HITL spine; AI Career Manager must *call* existing services — do not rename staff into AI worker.

### 02 Career Analyst — **partial** / **reusable**

- `career_ai_service`, `job_brief_service.suggest_from_resume` / `score_job`, `common_answers_ai_service` (`career_goals`).
- Route: `POST /api/profile/sections/career/ai-enhance`.
- Tests: `test_career_ai_service.py`, `test_job_brief.py`.
- Gap: not sole writer on primary candidate thread; no verified-results/approvals contract.

### 03 Profile Analyst — **partial** / **reusable**

- `master_profile_service`, profile AI enhance suite, resume intake.
- Routes: `/api/profile/ai-enhance` + section AI routes.
- Model: master profile on `UserProfile` (migration `0032`).
- Gap: worker identity, provenance/memory policy, cost caps.

### 04 Job Discovery Agent — **partial** (engine implemented; wrapper missing; schedule **blocked**)

- `job_discovery.py`, Celery `discover_jobs` / `scheduled_brief_searches`, admin job sources.
- Flag: `JOB_DISCOVERY_ENABLED=False`.
- Tests: `test_job_discovery.py`, `test_discovery_hardening.py`.

### 05 Job Matching Agent — **partial** / **reusable**

- `job_match.py`, `job_ranker_service` (`ENGINE_VERSION = "learned-1"`), embeddings (`0073`).
- Flag: `JOB_RANKER_ENABLED=True` (offline-safe).
- Gap: independent eligibility QC + agent eval telemetry.

### 06 Candidate Account Creation Agent — **partial** / live **blocked**

- `job_signup_service` (+ playbooks, browser, OTP), `JobSiteSignupJob`, `PortalAccountTask`, staff auto-signup APIs.
- Gates: `JOB_SIGNUP_AUTOMATION_ENABLED` + `ALLOW_LIVE_EXTERNAL_ACTIONS`.
- Tests: `test_job_signup.py`, `test_external_actions_containment.py`.
- Closest existing automation for worker 06; wrap with typed prepare/execute/reconcile + mock-first.

### 07 Resume Specialist — **partial** / **reusable**

- `resume_ai_service`, `resume_service`, prep packaging; `AiTask` RESUME_*.
- Tests: resume AI/API/limits suites.
- Gap: versioned job-specific artifacts + QC linkage as worker.

### 08 Cover Letter Specialist — **partial** / **reusable**

- Intake `cover_letter`, screening narratives, `POST /api/agent/runs/{run_id}/ai/cover-letter`.
- Dedicated specialist service: **missing**.

### 09 Application Manager — **partial** (workflow implemented; AI worker missing; live **blocked**)

- Prep FSM + dual approvals + execution orchestrator + destination adapters + Playwright stack.
- Routes: `/api/application-preparations/*`, `/api/application-executions/*`.
- Keep approval/authorization FSMs intact.

### 10 Mail Manager — **partial**; OAuth Mail Manager **missing**; Connect **blocked**

- `mail_apply_service`, `mailbox_service`, `gmail_vault_service`, `ApplicationEmailLog`.
- Flag: `ENABLE_APPLYX_CONNECT=False`.
- Gap: authorized recruiter classify + draft-only policy; no unapproved send.

### 11 Quality Control — **missing** as worker; signals **partial**

- `job_verification_service`, company trust/AI review, agent_review, resume patch validation.
- No independent PASS / PASS_WITH_WARNINGS / FAIL evidence entity.

### Outside registry

- Mock/live interview coaching remains outside the eleven-worker registry.

---

## 2. Feature flags

| Flag | Default | Status | MP-S5 note |
| --- | --- | --- | --- |
| `ALLOW_LIVE_EXTERNAL_ACTIONS` | false | implemented / live blocked | Apply/signup/Playwright/destinations only — not payments |
| `DESTINATION_INTEGRATIONS_ENABLED` | false | blocked | Live submit |
| `PLAYWRIGHT_RUNTIME_ENABLED` | false | blocked | Live browser |
| `JOB_SIGNUP_AUTOMATION_ENABLED` | false | blocked | Live signup |
| `JOB_DISCOVERY_ENABLED` | false | blocked (schedule) | Celery discover no-op |
| `BROWSER_WORKERS_ENABLED` | false | blocked | |
| `JOB_RANKER_ENABLED` | true | implemented | Safe offline |
| `ENABLE_APPLYX_CONNECT` | false | blocked | |
| `ENABLE_MONETIZATION_*` | false | blocked | Never grants signup/submit |
| Workforce / AI-agent flag | — | **missing** | Add default OFF |
| Admin AI features | applications/resume/mock/profile_sync/outreach | implemented | No workforce toggle |

---

## 3. Portal system — **implemented** (AI portal worker missing)

- Models: `EmployerPortal`, `CompanyTrust`, `JobVerification`, `CompanyAiReview`, `PortalAccountTask`, `ApplicationEmailLog`, `AdminPlatformAccount`.
- Migration `0056`; services `portal_service.*`; admin `/api/admin/portals`; staff `/api/internal/portals`; candidate Gmail portal-tasks.
- Tests: `test_portal_system.py`, `test_staff_portals.py`.

---

## 4. Job signup automation — **partial** / live **blocked**

- State machine: queued → running → waiting_*_otp → succeeded / needs_agent / failed.
- Migration `0071`; Celery `expire_job_signup_otps`.
- Gate: `assert_signup_automation_allowed()`.

---

## 5. Application prep / execution / approvals — **implemented** substrate

- Prep FSM, versioned approvals, authorization begin/grant, execution orchestrator.
- Unified states migrations `0046`–`0052`.
- Destination seeds include LinkedIn/Naukri/Facebook (`0074`) — live blocked.

---

## 6. Queue / Redis / outbox

| Piece | Status |
| --- | --- |
| Celery `worker.py` + beat schedule | implemented (ops, not workforce queues) |
| Broker isolation (`assert_isolated_broker_url`) | implemented |
| Transactional outbox / durable event bus | **missing** |
| Playwright worker process | partial / blocked |

---

## 7. AI provider gateway — **partial**

- `ai_service.py`: OpenAI / compatible / Gemini; retries; rough cost; URL safety.
- Domain AI services reusable.
- Missing: workforce `AiTask` types, prompt versioning, per-workflow budgets.

---

## 8. Candidate chat / goals / memory

| Piece | Status |
| --- | --- |
| Candidate ↔ Internal Agent chat | implemented (human) |
| Prep chat Q&A | implemented |
| Career goals preference field | partial |
| AI long-term memory / worker memory policy | **missing** |

---

## 9. Frontend workforce claims

- `Landing.tsx`: workforce OUT OF SCOPE for 1.2.27 — honesty preserved.
- Internal Agent UI and desktop Agent Connect are **not** the eleven-worker product.
- No multi-agent workforce dashboard route.

---

## 10. Cross-cutting gaps

| Capability | Status |
| --- | --- |
| AI worker registry / lifecycle | missing |
| Durable task graph + dependencies | missing |
| Shared specialist queue orchestration | missing |
| Prompt/model/tool versioning | missing |
| Permission bundles + memory policy | missing |
| Worker evaluation / cost monitoring | missing |
| Labeled human vs AI identity | partial |

---

## 11. Quick matrix

| # | Worker | Classification | Best reuse seed |
| --- | --- | --- | --- |
| 01 | Career Manager | missing (+ human implemented) | job brief + staff + prep/exec FSMs |
| 02 | Career Analyst | partial | career_ai + brief scoring |
| 03 | Profile Analyst | partial | master profile + profile AI |
| 04 | Job Discovery | partial / schedule blocked | job_discovery + Celery |
| 05 | Job Matching | partial | job_match + ranker |
| 06 | Account Creation | partial / live blocked | job_signup_* + PortalAccountTask |
| 07 | Resume Specialist | partial | resume_ai + prep packaging |
| 08 | Cover Letter | partial | intake + agent cover-letter route |
| 09 | Application Manager | partial / live blocked | prep + execution + adapters |
| 10 | Mail Manager | partial; OAuth missing | mail_apply + IMAP + Gmail vault |
| 11 | Quality Control | missing (signals partial) | verification + agent_review |

---

## 12. Sequencing implication (unchanged)

1. Freeze 1.2.27 safety delta; authorize branch.  
2. Scaffold registry + workforce flag (OFF) — do not market until certified.  
3. Wrap existing services as typed tools; mock registration/applications first.  
4. Keep live external flags fail-closed until separate owner authorization.
