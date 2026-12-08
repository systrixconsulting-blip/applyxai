# Performance Limitations

**Status:** **PASS WITH LIMITATIONS** (local baseline only)  
**Evidence:** `evidence/r2_perf_cert.txt`, `evidence/r2_perf_cert.json`  
**Hardware class:** developer workstation + single-process local API (`http://127.0.0.1:8010`) — **not** production capacity

## Workload

| Item | Value |
| --- | --- |
| Endpoints | `/api/health`, `/api/site/public` |
| Realistic candidate activity? | **No** — health/public site only; no resume upload, job search, apply orchestration, or worker-heavy paths |
| Live boards / email / payments | Not exercised |
| Duration | Short burst waves (sub-second to ~16s per wave) |

## Observed waves

| Wave | Concurrent users | OK/Total | RPS | P50 (ms) | P95 (ms) | Errors | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| concurrency_10 | 10 | 10/10 | 125.88 | 64.46 | 74.18 | 0 | Warm path |
| concurrency_50 | 50 | 40/50 | 2.54 | 170.64 | 15007.32 | 10 | Single `--reload` worker shed under mid-burst |
| concurrency_100 | 100 | 100/100 | 134.02 | 97.31 | 156.1 | 0 | Settled burst after prior wave |
| public_site_10 | 10 | 10/10 | 11.28 | 433.31 | 836.16 | 0 | Heavier public payload |

P99, sustained CPU/memory, DB pool saturation, Redis utilization, and worker queue depth were **not** instrumented as first-class metrics in this cert script — do not invent them.

## Recovery

Process remained responsive after the shedding wave (subsequent c=100 succeeded). This is **not** a staged failover or multi-instance recovery test.

## Remaining staging requirements

- Multi-worker / reverse-proxy staging environment
- Candidate-realistic mix (auth, resumes, jobs list, preparations) with mock destinations only
- Measure P50/P95/P99, error rate, CPU, RSS, PG connections, Redis memory/ops, Celery depth
- Approved capacity objective before **250 / 500** concurrent users (DEF-015)
- No production SLA claims from this laptop baseline
