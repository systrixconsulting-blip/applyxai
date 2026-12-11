# MP5-R03 — Local performance certification

**Date:** 2026-12-08 (final acceptance gate)  
**Scope:** Local developer workstation only — **not** hosted production capacity.  
**Intended architecture under test:** PostgreSQL `:5435` + Redis `:6380` + live HTTP API `:8010` + mock AI / mock external adapters.  
**Harness:** `scripts/mp_s5_pg_redis_perf_cert.py`  
**Evidence:** `evidence/pg_redis_performance_cert.json`

SQLite/in-process harness results (`scripts/mp_s5_perf_cert.py`) are retained historically and are **not** used as certification of the PostgreSQL/Redis architecture.

## Pre-declared thresholds (local lab)

| Metric | Threshold |
| --- | --- |
| Error rate | ≤ 5% |
| p95 API latency | ≤ 3000 ms |
| p99 API latency | ≤ 8000 ms |

## Workload

Authenticated session reuse (login once per mode) against concurrent GETs for STANDARD / HYBRID / WORKFORCE at **10 / 25 / 50 / 100** concurrent candidates.

## Results (PostgreSQL + Redis + HTTP API)

| Stage | STANDARD | HYBRID | WORKFORCE |
| --- | --- | --- | --- |
| 10 | PASS | PASS | PASS |
| 25 | PASS | PASS | PASS |
| 50 | PASS | PASS | PASS |
| 100 | PASS | PASS | PASS |

**Passed stages:** 12 / 12  
**Deferred:** 0  
**Local certification:** **PASS**

Representative latencies (from evidence JSON; WORKFORCE@100): p50 ≈ 404 ms, p95 ≈ 748 ms, p99 ≈ 820 ms, error_rate 0.

### Utilization snapshot (post-run)

| Resource | Observation |
| --- | --- |
| Redis | ~4.65M used memory; 2 connected clients |
| PostgreSQL (`applyxainew_test`) | 6 connections total / 1 active at sample |
| Host | 8 CPU; lab Windows workstation |

Ledger / budget contention and duplicate consequential actions: not observed as failures under this read-heavy concurrent API load (shared-ledger duplicate rejection remains covered by workforce unit/integration packs).

## Classification

**DONE for local PostgreSQL/Redis HTTP performance pack** at 10–100 concurrent on this workstation.  
**Not** a hosted production capacity claim. Do not extrapolate to production SLA.
