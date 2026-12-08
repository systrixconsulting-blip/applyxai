# Company & job discovery report — PR-20261207

## Executed

- Code/architecture review of `job_discovery.py`, `board_scraper_service.py`, company directory services, admin Job Sources UI.
- Pytest: `test_job_discovery.py` (partial fail), `test_jobs_marketplace.py` (**pass**), related company tests included in full suite when complete.
- Config: `JOB_DISCOVERY_ENABLED=True` by default (prod risk).

## Not executed

- Live scrape of LinkedIn/Naukri/aggregators against production internet for this audit.
- Firecrawl-backed enrichment without confirming key presence.
- Full company master import volume validation.

## Findings

| Topic | Status |
|-------|--------|
| Feed ingest + robots/approval gates | Implemented |
| Board HTML scrape | Implemented; fragile |
| Marketplace search API | Implemented (tested) |
| Duplicate detection | Implemented (Jaccard / external_id) |
| Expired vacancy handling | Partial |
| Career URL verification scripts | Present under `scripts/` — not re-run end-to-end here |
| Matching authorization test | **FAIL** in this audit |

## Classification

**PASS WITH LIMITATIONS** for catalogue/marketplace unit paths; **FAIL** on matching authorization regression; **NOT TESTED** for live multi-board discovery at scale.
