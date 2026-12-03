# 08 — Job discovery audit

---

## Sources

| Source | Mechanism | Status |
|--------|-----------|--------|
| User automation (LinkedIn/Naukri) | Desktop engine discovers jobs during run | **Live code**; portal-dependent |
| Backend job records | Created when applications ingested / synced | `backend/app/api/jobs.py`, applications |
| Company directory | Admin/ingest pipelines | `test_company_directory.py`, migration 0038 |
| Firecrawl outreach scrape | Admin outreach jobs | Requires `FIRECRAWL_API_KEY` |
| Ingest API | `backend/tests/test_ingest.py` | Tested in CI |

There is **no single unified “job board aggregator”** beyond automation + outreach scrape + stored application jobs.

---

## Configuration

- Job sources toggled via admin platform settings (`test_platform_settings.py::test_admin_activates_job_sources`)
- `ENABLE_NAUKRI` env bypass for staging (`config.py`)

---

## Recommendation engine

- Job list APIs filter by user visibility (`test_isolation.py` job privacy)
- AI matching via `resume_match`, `jd_extract` tasks (`ai_service.py` `AiTask`)

---

## Issues

### AUDIT-DEEP-026 — Ingest / scrape optional dependencies

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | Outreach tests skip/fail without Firecrawl |
| **Impact** | Job discovery from scrape inactive until keys set |
| **Resolution** | Key management + monitoring |

### AUDIT-DEEP-027 — Published contacts feature

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | Migration `20261010_0024_job_published_contacts.py` |
| **Impact** | Data quality depends on ingestion pipeline |
| **Resolution** | QA sample of job contact fields |

---

## Verdict

Job discovery is **automation-centric and partially admin-augmented**, not a standalone marketplace. Suitable for **CONDITIONAL** product positioning with clear limits.