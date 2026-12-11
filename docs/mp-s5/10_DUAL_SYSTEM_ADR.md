# MP-S5-D01 — Dual-system architecture ADR

**Status:** ACCEPTED for local implementation  
**Date:** 2026-12-08  
**Alembic:** `0077` (additive) on top of certified `0075`/`0076`

## Decision

ApplyX AI permanently runs **three candidate operating modes**:

| Mode | Path |
| --- | --- |
| **STANDARD** | Existing ApplyX AI system only (default for all candidates). |
| **HYBRID** | Existing system + selected AI workers (prerequisites auto-included; QC cannot be disabled). |
| **WORKFORCE** | Full eleven-agent workforce on shared services. |

The Internal Agent (human staff) assigns modes. The Internal Agent is **not** an AI worker.

## Execution paths

1. **Existing system path** — discovery, matching, prep, execution, mail-apply remain available via `standard.*` intents under every mode.
2. **Workforce path** — Career Manager plans + durable `ai_tasks` with leases/fencing; gated by `ENABLE_AI_WORKFORCE`, candidate mode, consent, budgets, and emergency suspension.
3. **Hybrid path** — same workforce engine, but only assigned workers may execute; STANDARD services continue for unassigned capabilities.

## Shared safeguards

- **Shared execution ledger** (`ai_shared_execution_ledger`) coordinates portal registration and application submit across STANDARD and WORKFORCE.
- **Config revision fencing** rejects stale workers after mode changes.
- **Feature flags** remain fail-closed; live portal/email/paid providers stay off by default.
- **No separate candidate databases**; no duplicate business engines.

## Consent and entitlements

Internal Agent assignment does not replace candidate consent. Live budgets default to zero globally and per candidate.
