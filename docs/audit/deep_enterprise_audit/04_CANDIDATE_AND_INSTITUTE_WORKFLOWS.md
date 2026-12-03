# 04 — Candidate and institute workflows

---

## Candidate journey (implemented)

| Stage | Frontend | Backend / tests |
|-------|----------|-----------------|
| Register / verify | `pages/auth/*` | `test_auth_api.py` |
| Onboarding / preferences | `OnboardingPage`, preferences | `test_preferences_api.py` (CI) |
| Resumes | `ResumesPage` | `test_resumes_api.py` (CI); malware scan optional |
| Jobs / applications | `JobsPage`, `ApplicationsPage` | `test_isolation.py`, application APIs |
| Automation | `AutomationPage`, desktop connect | `test_automation_api.py`, `test_agent_connect.py` |
| Mock / live interview | lazy routes | `test_mock_interviews_api.py`, `test_live_interview.py` |
| Billing / plans | `BillingPage`, `PaymentHistoryPage` | `test_billing_api.py`, `test_plans_api.py` |
| Catalogue (flagged) | `CandidateCataloguePage` | `test_monetization_phase1.py` |

Guards: `RequireOnboarded` redirects until search preferences configured (`session.tsx`).

---

## Institute journey

| Stage | Frontend | Backend |
|-------|----------|---------|
| Institute workspace | `/institute/*` in `App.tsx` | `backend/app/api/institute.py` |
| Students, seats, invites | `institute/Pages.tsx` | `test_institute_partner.py` |
| Outreach (institute) | institute outreach pages | `institute_outreach.py` |

Isolation between institutes is enforced in service layer (tests in `test_institute_partner.py` — in 168 bundle).

---

## Issues

### AUDIT-DEEP-017 — Candidate catalogue disabled by default

| Field | Value |
|-------|--------|
| **Severity** | LOW (by design) |
| **Evidence** | `ENABLE_MONETIZATION_CATALOGUE=false` in `config.py`; anonymous `GET /api/catalogue` → 404 (no route at root; authenticated `/api/catalogue/products` returns empty when flag off) |
| **File** | `backend/app/api/catalogue.py` L22–23 |
| **Impact** | Candidate monetization UX empty until flag + publish workflow |
| **Resolution** | OD-05 + Phase 1 acceptance before enable in prod |

### AUDIT-DEEP-018 — Institute mobile / responsive not audited visually

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | No Playwright run in this audit |
| **Impact** | UX risk only |
| **Resolution** | Run e2e with institute fixture account |

---

## Data isolation

`test_isolation.py` validates resumes, profile, preferences, applications, jobs, and exports cannot cross users — **PASS** in enterprise bundle.

## Verdict

Candidate and institute **core flows are implemented and isolation-tested**. **NO-GO** for paid catalogue/production billing until flags, migration 0041, and payment provider fixed (see `05`, `12`).