# Performance report — R2 local baseline

**Status:** PASS WITH LIMITATIONS (local single-process baseline)  
**Evidence:** `evidence/r2_perf_cert.txt`, `evidence/r2_perf_cert.json`, `evidence/_r2_perf_cert.py`

## Scope

Staged concurrency against local API `http://127.0.0.1:8010` only (`/api/health`, `/api/site/public`). No live boards, payments, or email.

## Observed

| Wave | Typical result |
|------|----------------|
| Warmup health | ~50ms, 200 OK |
| concurrency_10 | 10/10 |
| concurrency_50 | majority OK (single `--reload` worker sheds under mid-burst) |
| concurrency_100 | can reach 100/100 when settled |
| public_site_10 | 10/10 |

## Classification

- **Local baseline certified** for smoke capacity on this host.
- **Not** production capacity certification.
- Waves **250 / 500 deferred** until staged multi-worker / hosted environment.
- Do not use these numbers as SLA claims.
