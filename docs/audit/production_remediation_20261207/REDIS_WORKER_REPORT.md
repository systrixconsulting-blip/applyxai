# Redis / Worker Report — R2/R3 — 2026-12-07

## Instance

- Host: `127.0.0.1:6380` (compose `applyxainew-dev-redis`)
- Not used: port 6379 / ApplyX AI Pro Redis

## Certification (`evidence/_r2_redis_worker_cert.py`)

| Check | Result |
|-------|--------|
| External flags remain disabled | PASS |
| Broker isolated on 6380 | PASS |
| Redis PING | PASS |
| Namespace set/get | PASS |
| Duplicate prevention (SET NX) | PASS |
| Task execution (`health_ping` eager) | PASS |
| Cancel recorded | PASS |
| Retry config on feedback task | PASS |
| Beat schedule present | PASS (10 entries) |
| Worker task registry | PASS |
| Reconnect after disconnect | PASS |
| Failed task recovery | PASS |
| Candidate key isolation | PASS |
| Unauthorized external prevention | PASS |

**Summary: 17 passed / 0 failed**

Also covered by `backend/tests/test_celery_isolation.py` and `test_worker_beat_schedule.py` in the backend suite.

Evidence: `evidence/r2_redis_worker_cert.txt`
