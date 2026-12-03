# 13 — Performance and scalability

**Read-only review — no load tests executed.**

---

## Architecture

| Tier | Technology |
|------|------------|
| API | FastAPI + uvicorn (`applyxai-backend` systemd) |
| Workers | Celery (`applyxai-celery`) |
| Cache / rate limit | Redis |
| DB | PostgreSQL (production) |
| Static SPA | Vite build served via nginx |
| Desktop | Electron + local worker subprocess |

---

## Positive patterns

- httpx connection pooling for AI (`ai_service.py` L44–47)
- Redis rate limits in production (not `memory://`)
- Celery for async outreach/automation tasks
- Pagination on list APIs (applications, admin lists — spot-checked in tests)

---

## Risks / unknowns

| Topic | Severity | Notes |
|-------|----------|-------|
| Horizontal API scaling | MEDIUM | Single EC2 pattern implied; no k8s manifests |
| Celery queue depth monitoring | MEDIUM | Not verified on host |
| Desktop automation CPU | MEDIUM | Chrome + Selenium per user machine |
| SQLite dev vs PG prod parity | MEDIUM | CI optional Postgres migrate |
| CDN for desktop installer | LOW | Large binary download from API |

---

## Issues

### AUDIT-DEEP-030 — No load test artefacts

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | No k6/locust in repo |
| **Impact** | Unknown capacity |
| **Resolution** | Master plan Stage 6 performance testing |

---

## Verdict

**CONDITIONAL** — architecture supports modest multi-tenant SaaS. **Enterprise scale unproven** without load tests and observability (see `01`, `15`).