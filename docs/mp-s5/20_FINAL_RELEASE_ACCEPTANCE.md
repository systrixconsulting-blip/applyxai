# MP-S5 — Final release acceptance (proposed 1.3.0)

**Current VERSION file:** `1.2.27`  
**Proposed bump:** `1.3.0` — **not applied**  
**Alembic head:** `0079`  
**Gate completed:** 2026-12-08 (acceptance closure + OpenAI integration)  
**Evidence index:** `evidence/final_acceptance_gate_summary.json`, `evidence/backend_skip_reconciliation.md`, `21_OPENAI_INTEGRATION_AND_PILOT.md`

---

## 1. Backend skipped-test reconciliation

| Prior | Latest isolated (post-fix) |
| --- | --- |
| 1154 passed | **1168 passed / 2 skipped / 0 failed** |
| Earlier interim | 1152 passed / 11 skipped (9 process-recovery PG-gated) |

**Resolved:** process-recovery tests now run in the isolated suite (SQLite `db` fixture).  
**Remaining expected skips:** PostgreSQL-only migration + statement_timeout probes (require `TEST_POSTGRES_URL`).  
Detail: `evidence/backend_skip_reconciliation.md`

## 1b. Business scope note (2026-12-08)

- **MP-MON-12 Employer Contract Management — CLOSED — OUT OF SCOPE** (owner-approved). Not a release blocker. See `docs/monetization/OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md`.
- **MP-MON-03 Discounts / Promotions — CLOSED — OUT OF SCOPE** (owner-approved). No coupons/promo engines. Fixed catalogue pricing remains. See `docs/monetization/OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md`.
- Job discovery, employer information, GST, checkout infrastructure, ledger, partner commissions, AI workforce, and candidate/institute/partner commerce remain in scope.
- VERSION unchanged (`1.2.27`).
- Classified pending inventory: `docs/governance/FINAL_PENDING_INVENTORY_1_2_27.md`.
- Engineering lock: `docs/governance/RELEASE_1_2_27_ENGINEERING_LOCK.md` (Alembic `0081`, `requirements.lock`).

## 2. Final MP-S5 local acceptance decision

**LOCAL CONDITIONAL GO** for the proposed 1.3.0 candidate.

Browser, PG/Redis performance, process recovery, backup/restore, and dual-system workforce remain locally certified. OpenAI LIVE adapter is **implemented** and fail-closed; billable use requires owner authorization.

## 3. Phase tracker

See `05_PHASED_TRACKER.md` (phases 30–32 DONE local; live AI certification deferred).

## 4. Actual OpenAI provider integration status

| Capability | Status |
| --- | --- |
| Shared encrypted platform key reuse | **DONE** |
| LIVE gateway via `ai_service.complete_json_messages` | **DONE** |
| Unconditional LIVE refusal removed (replaced by gated LIVE) | **DONE** |
| Default budgets zero / fail closed | **DONE** |
| Billable pilot executed | **NO** |

## 5. Eleven-worker AI capability matrix

| Worker | AI role | Class |
| --- | --- | --- |
| Career Manager | Planning | LIVE_INTEGRATED (gated) |
| Career Analyst | Conversation | LIVE_INTEGRATED (gated) |
| Profile Analyst | Interpretation | LIVE_INTEGRATED (gated) |
| Job Discovery | Deterministic sources | SERVICE_INTEGRATED |
| Job Matching | Rank + AI explanations | LIVE_INTEGRATED (gated) |
| Account Creation | Mock portals + ledger | FUNCTIONAL_MOCK |
| Resume Specialist | Generation assist | LIVE_INTEGRATED (gated) |
| Cover Letter Specialist | Generation + documents | LIVE_INTEGRATED (gated) |
| Application Manager | Mock apply + ledger | FUNCTIONAL_MOCK |
| Mail Manager | Classify/draft (outbound still mock/gated) | FUNCTIONAL_MOCK |
| Quality Control | Deterministic gates + semantic QC | LIVE_INTEGRATED (gated) |

`validated_live` remains **false** until an authorized billable pilot completes.

## 6. Shared credential reuse verification

Workforce LIVE calls resolve credentials exclusively through `platform_settings_service.get_effective_ai` → decrypt `api_key_encrypted`. No second API key. Automated HTTP fixture test asserts `Authorization: Bearer` uses the seeded platform key.

## 7. Provider security and budget verification

Verified in code + automated tests:

- Encrypted key reuse; no secret leakage in API snapshots
- OpenAI / OpenAI-compatible only for LIVE workforce JSON
- Consent, operating mode, emergency suspension gates
- Global + candidate budgets; transactional reservations
- Timeouts / bounded retries via shared `ai_service`
- No silent mock fallback on LIVE errors
- LIVE AI does **not** unlock live external automation

## 8. Automated provider integration test results

`test_mp5_openai_provider_integration.py` + closure matrix updates: **passed** (HTTP fixtures only; **0** real OpenAI credits).

## 9. Latest full regression

| Suite | Result |
| --- | --- |
| Backend isolated | **1168 passed / 2 skipped / 0 failed** |
| Frontend Vitest | **244 passed** |
| TypeScript | **PASS** |
| Playwright (prior gate) | **8 passed** (20 scenarios) |
| PG/Redis perf (prior gate) | **12/12 PASS** |
| Process recovery | included in backend (9) + prior infra PASS |
| OpenAI+closure focused | **18 passed** |

## 10. Controlled pilot readiness

Proposed only (see `21_OPENAI_INTEGRATION_AND_PILOT.md`):

- Global budget USD 5; candidate budget USD 5; one synthetic WORKFORCE candidate
- Schedules / portals / applications / browser / mailbox / outbound email / monetization **OFF**
- **Not executed** — awaiting owner authorization

## 11. Remaining limitations

- Live AI quality not billably validated
- Live portals/applications/email deferred
- Hosted capacity not claimed
- `validated_live` remains false until authorized pilot

## 12. Explicit owner authorization requirements

1. Approve `VERSION` bump `1.2.27` → `1.3.0` (optional, separate from pilot).
2. Approve enabling `AI_WORKFORCE_LIVE_PROVIDER_ENABLED` with non-zero budgets for the pilot.
3. Approve use of the existing administrator OpenAI key for the synthetic candidate only.
4. Acknowledge live external actions stay disabled.
5. Acknowledge no automatic activation of existing candidates.

**VERSION remains `1.2.27`.**
