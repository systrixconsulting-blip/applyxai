# MP5-R10 — Comparative workforce evaluation

**Date:** 2026-12-08  
**Dataset:** 9 synthetic candidate/job profiles × 3 modes = 27 cases  
**Provider class:** mock / deterministic — **not** validated live AI  
**Evidence:** `evidence/workforce_evaluation.json`  
**Placement-rate claims:** **NONE**

## Aggregates (mock evaluation)

| Mode | Mean task completion | Mean execution (ms) | Cases |
| --- | --- | --- | --- |
| STANDARD | 1.0 | ~2.5 | 9 |
| HYBRID | 0.0* | ~269 | 9 |
| WORKFORCE | 1.0 | ~260 | 9 |

\*HYBRID cases used selective workers without the full vertical worker set; full `start_and_run_vertical` therefore does not complete as a WORKFORCE plan. This is expected behavior, not a fabricated improvement claim.

## Where workforce adds value

- Multi-step orchestration with explicit approval / verification gates
- Shared execution ledger duplicate prevention across STANDARD and WORKFORCE
- Persisted cover-letter documents + QC findings with source refs
- HYBRID selective enablement with mandatory QC prerequisites

## Where STANDARD is sufficient

- Catalogue discovery without agent orchestration
- Candidates who decline consent
- Periods of emergency workforce suspension
- Simple apply prep without multi-worker coordination

## Honesty constraints

- No fabricated quality improvements
- No placement-rate or outcome claims
- Live AI semantic quality remains **DEFERRED**
