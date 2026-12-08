# MP-S5 phased tracker

**Release target:** proposed 1.3.0  
**Baseline freeze:** pending owner D1  
**Branch:** pending owner D2 (`feature/mp-s5-workforce-1.3.0` proposed)

| Phase | Work | Gate | Status |
| --- | --- | --- | --- |
| 01–03 | Freeze 1.2.27; inventory; architecture + portal scope approval | Owner D1–D4 | **DONE** — freeze `df855b2`; branch `feature/mp-s5-workforce-1.3.0`; design pack accepted |
| 04–06 | Schema/migrations; eleven-worker registry; provider gateway contracts | Migration + provider contracts pass | **04–05 in progress** — migration `0075` + registry + flags; gateway pending |
| 07–10 | Durable tasks, dependencies, recovery, schedules, memory | Isolation + crash tests | Pending |
| 11–12 | Career Manager + Career Analyst | Valid plans + verified conversation | Blocked |
| 13–15 | Profile, Discovery, Matching adapters + eligibility QC | Baseline comparison | Blocked |
| 16–18 | Account Creation Agent (mock): capability registry, consent, reconcile | No live traffic | Blocked |
| 19–22 | Resume, Cover Letter, Application, Mail specialists (mock) | Versioned docs + drafts | Blocked |
| 23 | Independent QC across stages | Safety FAIL blocks | Blocked |
| 24–27 | Candidate + admin UX, approvals/accounts centres, budgets | UI reflects persisted state | Blocked |
| 28–29 | Feedback, security, privacy certification | Packs green | Blocked |
| 30–32 | Full E2E, perf/recovery, release audit, staging acceptance | Owner staging auth | Blocked |
| Rollout | Portal-by-portal live signup pilot | Separate owner D6 | Deferred |

## Evidence index (this session)

| Artifact | Path |
| --- | --- |
| Baseline verification | `docs/mp-s5/00_BASELINE_VERIFICATION.md` |
| Owner decisions | `docs/mp-s5/01_OWNER_DECISIONS.md` |
| Reuse matrix (quick) | `docs/mp-s5/02_SERVICE_REUSE_MATRIX_DRAFT.md` |
| Full inventory | `docs/mp-s5/03_REUSE_INVENTORY.md` |
| ADR draft | `docs/mp-s5/04_ARCHITECTURE_ADR_DRAFT.md` |
| This tracker | `docs/mp-s5/05_PHASED_TRACKER.md` |
| Worker contracts draft | `docs/mp-s5/06_WORKER_CONTRACTS_DRAFT.md` |
| Portal capability matrix draft | `docs/mp-s5/07_PORTAL_CAPABILITY_MATRIX_DRAFT.md` |
