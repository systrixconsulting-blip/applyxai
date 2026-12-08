# Feature inventory — PR-20261207

**Sources:** `frontend/src/App.tsx`, `backend/app/api/*`, `backend/app/services/*`, `docs/BACKLOG.md`, closure audits.  
**Classification key:** IMPLEMENTED | PARTIAL | BROKEN (failing tests) | MISSING | MARKETING_ONLY | FLAG_GATED

| ID | Feature | Classification | Evidence |
|----|---------|----------------|----------|
| F-AUTH | Register / login / verify / password reset / CSRF cookies | IMPLEMENTED | `api/auth.py`, Vitest + pytest auth suites |
| F-RBAC | Candidate / admin / institute / partner / internal agent guards | IMPLEMENTED | `App.tsx` Require* + staff APIs |
| F-PROFILE | Profile, questions, preferences, LinkedIn sync | IMPLEMENTED | `/app/profile`, `/profile/linkedin` |
| F-RESUME | Upload, templates, AI tailor | PARTIAL / BROKEN | MVP code; **resume API tests failing** `PLAN_LIMIT_REACHED` (0/month) |
| F-JOBSEARCH | Catalogue, brief search, marketplace `/jobs/search`, discovery | PARTIAL | Defaults ON; board scrape gated; no licensed board APIs |
| F-JOBMATCH | baseline-1 / brief-1 / learned-1 ranker | PARTIAL | `job_ranker_service.py`; needs labels/model ops |
| F-DISMISS | Candidate dismiss/restore | IMPLEMENTED | `/jobs/for-you/{id}/dismiss` |
| F-PREP | Application preparation + dual approval | IMPLEMENTED | preparations APIs + staff UI |
| F-APPLY-DESKTOP | LinkedIn Easy Apply / Naukri desktop agent | PARTIAL | `automation/`, `runAiBot.py` |
| F-APPLY-SERVER | Playwright ATS + LI/Naukri/FB engines | PARTIAL | Flag defaults ON locally; captcha pauses; ToS risk |
| F-SIGNUP | Auto job-site signup + OTP | PARTIAL | Assisted-only emptied; fragile live UIs |
| F-MAIL | Candidate Gmail vault / mail-apply | PARTIAL | `candidate_gmail`, `mail_apply_service` |
| F-MOCKINT | Mock interview | PARTIAL | Code present; several API tests failed in this audit |
| F-LIVEINT | Live interview coach / orders | PARTIAL | Null payment path tests failed |
| F-BILLING | Plans, Razorpay/Stripe, refunds | PARTIAL | `PAYMENT_PROVIDER=null` default; checkout v2 flag OFF |
| F-ORDERS | Checkout v2 / catalogue orders | FLAG_GATED | `ENABLE_MONETIZATION_CHECKOUT_V2=false` |
| F-CONNECT | ApplyX Connect | FLAG_GATED | `ENABLE_APPLYX_CONNECT=false` |
| F-INSTITUTE | Institute portal, students, billing pages | PARTIAL | Vitest failures on placement/student flows |
| F-PARTNER | Partner portal | PARTIAL | KYC/commission code; dashboard gaps noted in backlog |
| F-ADMIN | Users, orgs, outreach, job sources, finance, portals | PARTIAL | Admin Vitest 3 failures |
| F-OUTREACH | Admin WhatsApp outreach | PARTIAL | Automation tick ON by default |
| F-COMPANY | Company directory, AI trust, career URL tooling | PARTIAL | Scripts + services; Firecrawl key optional |
| F-AI-WORKFORCE | 10 named AI workers / Career Manager orchestration | MARKETING_ONLY / MISSING | No registry in backend; MP-S5 NOT_STARTED |
| F-QC-WORKER | Quality Control AI worker | MISSING | Human agent reviews exist; no QC worker entity |
| F-TENANT | Hostname tenant enforcement | FLAG_GATED | `TENANT_ENFORCEMENT=false` |
| F-DESKTOP | Electron shell + agent | PARTIAL | Desktop package present |
| F-ANDROID | Mobile app | MISSING | No Android tree (prior deep audit) |

---

## Architecture notes (Phase 1)

- **Stack:** FastAPI + React/Vite + Celery + Electron agent + Selenium/Playwright automation.
- **Local runtime observed:** uvicorn on `:8010` returns `env: development`, OpenAPI `/api/docs` **200**.
- **Prod-risk defaults in code:** `JOB_DISCOVERY_ENABLED`, `DESTINATION_INTEGRATIONS_ENABLED`, `PLAYWRIGHT_RUNTIME_ENABLED`, `ENABLE_NAUKRI` default **True** after four-partials work — unsafe for production without env overrides.
- **Dirty tree:** Hundreds of modified/untracked files including untracked Alembic `0053`–`0074` — production deploy from this tree is not source-control clean.
