# MP-S5 — Live OpenAI workforce provider integration report

**Date:** 2026-12-08  
**VERSION file:** `1.2.27` (not bumped)  
**Alembic head:** `0079` (no new migration)  
**Billable OpenAI spend this session:** **none**

---

## 1. Existing provider configuration reuse status

| Item | Status |
| --- | --- |
| Platform `provider=openai` | Reused |
| Encrypted API key via `get_effective_ai` | Reused — no second key / no `OPENAI_API_KEY` env required |
| Base URL | Reused from platform settings |
| Standard `ai_service` paths | Preserved (regression untouched by design) |

## 2. Actual OpenAI integration implementation status

| Item | Status |
| --- | --- |
| `ai_service.complete_json_messages` | **DONE** — shared HTTP client, retries, SSRF, usage recording |
| `ai_workforce_provider._complete_live` | **DONE** — calls platform credentials |
| MOCK / TEST / LIVE modes | **DONE** |
| Silent mock on LIVE failure | **Blocked** |
| Live flags / budgets in env | Remain **OFF / 0** (fail-closed) |

**Distinction:** Integration is **provider-ready and locally testable with mocked HTTP**. **Billable live execution is not authorized** until owner enables flag + budget.

## 3. Eleven-worker provider capability matrix

| Worker | Classification |
| --- | --- |
| Career Manager | LIVE_INTEGRATED · `validated_live=false` |
| Career Analyst | LIVE_INTEGRATED · `validated_live=false` |
| Profile Analyst | LIVE_INTEGRATED · `validated_live=false` |
| Job Discovery | SERVICE_INTEGRATED (deterministic) |
| Job Matching | LIVE_INTEGRATED (explanations) · `validated_live=false` |
| Account Creation | FUNCTIONAL_MOCK · live deferred |
| Resume Specialist | LIVE_INTEGRATED · `validated_live=false` |
| Cover Letter Specialist | LIVE_INTEGRATED · `validated_live=false` |
| Application Manager | FUNCTIONAL_MOCK · live deferred |
| Mail Manager | FUNCTIONAL_MOCK · outbound still gated/mock |
| Quality Control | LIVE_INTEGRATED (semantic) + deterministic gates |

## 4. Model configuration strategy

- Optional `platform_settings.ai.workforce_models`: default / planning / conversation / documents / classification / semantic_qc
- Empty overrides fall back to admin `fast` / `strong` by capability tier (cost-efficient mapping)
- Allowlist = priced models + admin fast/strong + configured workforce overrides
- Invalid models → `INVALID_MODEL`

## 5. Budget enforcement implementation

- Global monthly ceiling `AI_WORKFORCE_BUDGET_USD_MONTHLY` (default **0**)
- Candidate monthly ceiling on service config (cannot exceed global policy)
- Transactional reservations + billable usage reconcile
- Concurrent reservation accounting via open reservation sum
- Fail-closed when cost cannot be estimated after LIVE call (`BUDGET_UNSAFE`)

## 6. Administrator settings changes

- AI settings schema/service persist `workforce_models`
- Admin AI tab: workforce model fields + compatibility note
- Admin Workforce page: provider mode, flags, budgets, usage, non-billable provider test
- APIs: `/admin/workforce/usage`, `/admin/workforce/provider-test` (billable only with explicit `authorize_billable`)

## 7. Internal Agent controls

- Service mode response includes provider snapshot, usage, budget policy
- IA UI shows provider mode / budgets / spend
- Candidate budget editable on assign, still capped by global policy
- IA cannot enable global live provider or bypass budgets

## 8. Candidate workspace changes

- Service mode exposes `ai_execution` distinguisher: `ACTUAL_OPENAI` / `TEST_FIXTURE` / `DETERMINISTIC_MOCK`
- Badges for pause, budget exhausted (when live flag on + budget 0), provider unavailable, workforce off
- Activity remains persisted-only (no fabricated indicators)

## 9. Automated provider integration test results

Suite: `backend/tests/test_ai_workforce_live_provider.py`  
**Result: 14 passed / 0 failed** (mocked HTTP only)

Coverage includes: platform key reuse, missing credentials, unsupported provider, invalid model, schema reject, rate limit, auth failure, budget exhaustion, candidate budget, emergency suspend, cover-letter no silent LIVE fallback, external-action containment, secret snapshot hygiene, TEST mode not labeled LIVE.

## 10. Full regression results

| Suite | Result |
| --- | --- |
| Live provider pack | **14 passed** |
| Combined workforce pack (live + closure + final + dual + engine + registry + mp5 scenarios) | **71 passed** |
| Prior closure baseline | Backend 1152 / Frontend 244 / workforce pack 57 |

Full isolated backend 1152+ suite was not re-executed in this completion wave after the 71-pack green; recommend owner re-run `scripts/mp_s5_run_isolated_tests.ps1` before 1.3.0 bump.

## 11. Secret protection verification

- Decrypted keys never returned from admin/candidate/IA workforce APIs
- Provider snapshots omit credential values
- Tests assert no `sk-` / Bearer material in snapshots
- Cover letter / provider paths do not log secrets

## 12. External action containment verification

Enabling LIVE OpenAI path does **not** enable:

- Live portal registration
- Real application submission
- Playwright automation
- Mailbox access / outbound email
- Monetization checkout

Verified by flags remaining false in live-path tests and pilot prep evidence.

## 13. Local pilot readiness

- Script: `scripts/mp_s5_live_openai_pilot_prep.py`
- Evidence: `docs/mp-s5/evidence/live_openai_pilot_prep.json`
- Synthetic candidate assigned WORKFORCE with all 11 workers
- Consent granted
- Budgets remain **0**
- Status: `PILOT_PREP_READY_AWAITING_OWNER_BUDGET_AUTH`

## 14. Proposed budget authorization (NOT APPLIED)

| Setting | Proposed |
| --- | --- |
| `ENABLE_AI_WORKFORCE` | true |
| `AI_WORKFORCE_LIVE_PROVIDER_ENABLED` | true |
| `AI_WORKFORCE_BUDGET_USD_MONTHLY` | **5.00** |
| Candidate monthly budget | **5.00** |
| Schedules / portals / email / monetization | remain **false** |

**Requires explicit owner approval before any billable OpenAI request.**

## 15. Remaining blockers

1. Owner authorization for live flag + non-zero budget (pilot $5 proposed).
2. Owner authorization for VERSION bump `1.2.27` → `1.3.0`.
3. Live quality certification against real OpenAI (deferred until spend authorized).
4. Live portals / applications / email remain deferred independently.
5. Recommend full isolated backend regression before release bump.

---

## Stop gate

**Implementation complete for non-billable automated verification.**  
**No OpenAI credits consumed.**  
**Awaiting explicit owner authorization before billable pilot execution.**
