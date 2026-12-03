# Phase 9 — Job discovery and source integration

**Classification:** IMPLEMENTED — CONNECTOR VALIDATION INCOMPLETE

Discovery is implemented on the existing `jobs` catalogue and covered by local SQLite tests. No live external source was called. LinkedIn and Naukri are registered as unsupported. The RSS parser was tested with fixture XML only. Scheduled discovery stays off unless `JOB_DISCOVERY_ENABLED` is set. This is not production-ready, and it is not evidence that a provider has authorized collection.

## 1. Existing job architecture findings

The shared catalogue is `jobs`. One row is unique on `(platform, external_id)`. Desktop automation and application ingest create those rows through `application_service.upsert_job`. Candidate reads in `GET /api/jobs` join `applications`, so a candidate only sees postings their own automation already encountered.

There is no second job board. `institute_scrape_jobs` collects institute leads, not job postings. `automation_jobs` is a desktop run, not a listing. Platform settings store two boolean flags, `linkedin` and `naukri`, for that desktop engine. `ENABLE_NAUKRI` can force the Naukri flag on for staging. Neither flag is an authorized discovery API.

No existing task deduplicates listings across sources, expires a posting from source evidence, or stores candidate-job match scores. Celery beat already runs housekeeping and was extended with one gated task. Phase 8 browser workers remain disabled and are not used to collect jobs.

```text
admin registers an authorized feed
        |
        v
job_sources (enabled false until an admin enables it)
        |
        v
discovery run  --fixture or explicit feed fetch-->  normalize
        |
        v
dedupe against jobs (platform + external id, canonical URL, title/company/description)
        |
        +-- new or updated canonical jobs row
        +-- duplicate row pointing at canonical_job_id
        +-- needs_review row left unmerged
        |
        v
candidate or assigned Internal Agent requests match refresh
        |
        v
job_matches for that candidate only
```

## 2. Existing catalogue reused

`jobs` remains the catalogue. Applications still point at `jobs.id`. New columns describe lifecycle, location parts, skills, salary metadata, and a self-reference for duplicates. Existing ingested rows default to `listing_status=active` and stay readable.

`platform_settings.job_sources` was not replaced. Desktop LinkedIn and Naukri toggles still control the desktop engine only.

## 3. Source capability matrix

| Source | Access method | Authentication | Fields | Refresh | Rate limit | Terms | Attribution | Cost | Available now |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LinkedIn | Not authorized | Would require a protected account session | Not collected | Not applicable | Not applicable | Automated collection is prohibited for this phase | Not applicable | Not used | Unsupported. Cannot be enabled |
| Naukri | Not authorized | Would require a protected account session | Not collected | Not applicable | Not applicable | Automated collection is prohibited for this phase | Not applicable | Not used | Unsupported. Cannot be enabled |
| Admin-registered public RSS or Atom feed | `public_feed` | None in the adapter. An optional secret can be stored and is never returned | Title, link, id, description, company, location, date when the feed contains them | Re-running the same external id updates that listing | `rate_limit_per_minute`, default 30 | Only a feed URL the operator is permitted to read | The listing URL is kept | No provider fee in this adapter | Code path exists. Not validated against a live feed |

No employer-page crawler, job-board API, or licensed data provider is connected. A mock adapter is not presented as a live integration.

## 4. Authorized access methods

Discovery accepts an admin-configured `http` or `https` feed URL. Hosts ending in `linkedin.com` or `naukri.com` are rejected. The fetcher does not solve CAPTCHA, bypass MFA, reuse a candidate session, or call Phase 8 browser workers. A timeout or rate limit fails that run. It does not mark the catalogue expired. HTML scraping and robots bypasses are not implemented. A configured feed is the operator's assertion that the feed may be read. That assertion was not verified against a live publisher.

## 5. Files created and modified

Created:

- `backend/app/models/discovery.py`
- `backend/app/services/job_discovery.py`
- `backend/app/services/job_match.py`
- `backend/app/api/admin_job_sources.py`
- `backend/alembic/versions/20261202_0044_job_discovery.py`
- `backend/tests/test_job_discovery.py`
- `docs/PHASE9_JOB_DISCOVERY_SOURCE_INTEGRATION_AUDIT.md`

Modified:

- `backend/app/models/job.py`
- `backend/app/models/__init__.py`
- `backend/app/api/jobs.py`
- `backend/app/api/staff.py`
- `backend/app/main.py`
- `backend/app/worker.py`
- `backend/app/core/config.py`
- `backend/tests/test_automation_api.py`
- `.env.example`

No portal was redesigned. `TENANT_ENFORCEMENT` and `BROWSER_WORKERS_ENABLED` still default to false.

## 6. Database changes and migration revision

Alembic revision `0044` revises `0043`.

Added on `jobs`: listing status, canonical job id, country, city, employer website, application URL, responsibilities, required and preferred skills, experience range, salary currency and period, education, industry, posted, expires, last refreshed, completeness, and verification status.

New tables: `job_sources`, `job_discovery_runs`, `job_matches`. `job_matches` is unique on `(user_id, job_id)`.

Downgrade drops those three tables and the new `jobs` columns. It does not delete job rows, users, or institutes. SQLite tests build the schema with `Base.metadata.create_all`. PostgreSQL was not migrated. The historical SQLite chain still fails at revision `0040`, so this phase did not replay every migration from empty.

## 7. Normalized job schema

A catalogue row keeps its internal id, `platform` as the source key, and `external_id`. Title, company, description, skills, experience range, salary range, currency, period, employment type, work arrangement, location, city, country, education, industry, posting URL, application URL, posted time, expiry, discovery time, refresh time, listing status, verification status, and completeness are stored when the source provides them.

Unknown salary, dates, employment type, and work arrangement stay null or blank. They are not guessed. `Permanent` does not become `full_time`. A non-numeric salary stays null.

Listing statuses used here are `active`, `updated`, `expired`, `unavailable`, `duplicate`, and `discovered` (including uncertain rows). `archived` and `rejected` are reserved and not assigned by this pipeline.

## 8. Deduplication policy

1. The same source key and external id updates that row. A later refresh from the same listing may replace its own fields.
2. The same canonical URL, after removing `utm_` parameters and a trailing slash, links the new source row to the existing canonical job with `listing_status=duplicate`.
3. The same normalized company, title, and city, with description token overlap of at least 0.85, is the same kind of duplicate.
4. Overlap from 0.55 up to but not including 0.85 inserts a separate row with `verification_status=needs_review`. It is not merged and it is excluded from catalogue search and matching.
5. Below 0.55, the row stays its own canonical job.
6. A duplicate may fill blank fields on the canonical row. It does not replace a value the canonical row already has.

Search and matching use rows whose `canonical_job_id` is null, so duplicate source rows do not produce a second recommendation.

## 9. Discovery pipeline

`JOB_DISCOVERY_ENABLED` defaults to false. The beat task `applyxai.discover_jobs` runs hourly and returns 0 while the flag is false, before it reads sources.

An admin can register a feed, enable that source, and run it. Builtin LinkedIn and Naukri rows cannot be enabled. A run has an idempotency key. The same key returns the original run and does not insert another copy. A second run is refused while another run is `running`, up to `JOB_DISCOVERY_CONCURRENCY` (default 1). A run still `running` after 120 seconds is marked `failed` with category `timeout`. Jobs are left as they were.

Each source has its own local rate gap derived from `rate_limit_per_minute`. Failures are categorized as `invalid_response`, `timeout`, `rate_limit`, `authentication_failure`, `source_unavailable`, `source_disabled`, or `unsupported`. A disabled source does not fetch.

Expiry and unavailable status are set only from that listing's `expires_at` or `available=false`.

## 10. Candidate matching algorithm

Engine version `baseline-1`. The score is the mean of the dimensions that can actually be compared, from 0 to 100.

Compared dimensions are required skills, stated experience range, location or remote arrangement, stated education text, and salary when both the candidate minimum and the job maximum exist. A missing candidate value adds no points. A missing job value is skipped instead of being invented. Remote is treated as location-compatible because the job states that arrangement.

The explanation includes the sentence that the score is not a guarantee of eligibility or selection. Refreshing writes one `job_matches` row per candidate and canonical job. A second refresh updates that row and records the engine version. Matches are generated only when that candidate, or an Internal Agent with an active assignment, requests a refresh. The scheduler does not score every user.

## 11. API changes

Catalogue and matches, authenticated:

- `GET /api/jobs/catalogue`
- `GET /api/jobs/catalogue/{job_id}`
- `GET /api/jobs/matches`
- `POST /api/jobs/matches/refresh`
- `GET /api/jobs/matches/{match_id}`

Existing `GET /api/jobs` and `GET /api/jobs/{job_id}` still return only the caller's applications.

Filters on the catalogue include keyword, company, country, city, skill, employment type, work arrangement, salary bounds, source, and listing status. Page size cannot exceed 100. Page cannot exceed 10,000. Results omit duplicate and `needs_review` rows.

Admin, Super Admin on a platform host:

- `GET /api/admin/job-sources`
- `GET /api/admin/job-sources/health`
- `POST /api/admin/job-sources`
- `POST /api/admin/job-sources/{key}/enable`
- `POST /api/admin/job-sources/{key}/disable`
- `POST /api/admin/job-sources/{key}/credential`
- `POST /api/admin/job-sources/{key}/credential/revoke`
- `POST /api/admin/job-sources/{key}/discover`
- `GET /api/admin/job-sources/{key}/runs`

Staff:

- `GET /api/staff/candidates/{candidate_id}/matches` after the existing assignment check.

## 12. Administrative changes

No new admin screen was added. Source registration, enablement, health, history, and credentials are API operations on the existing admin router. Responses expose `credential_configured` and never the ciphertext or the submitted secret. Health reports enabled sources, the scheduler flag, failure counts, rate-limit counts, and running runs. It does not include candidate match explanations.

## 13. Tenant-isolation checks

`TENANT_ENFORCEMENT` was not turned off or weakened. No institute-wide match route was added. A match read requires the owning candidate user id, otherwise the response is 404. An Internal Agent without an active assignment receives 403 and cannot refresh matches. A non-admin receives 403 on source administration. Super Admin remains `is_admin` on the platform host and is not granted by staff membership. Source health does not list another candidate's matches.

## 14. Security tests

Local SQLite, inside `backend/tests/test_job_discovery.py`:

- LinkedIn registration and enablement return 409.
- A stored secret is absent from the credential response and the source list.
- A candidate cannot open `/api/admin/job-sources`.
- Another user, including an admin user, receives 404 for a candidate match id.
- An unassigned agent cannot refresh a candidate.
- Catalogue page size 101 returns 422.
- Blocked LinkedIn and Naukri hosts are rejected before a fetch.

These are local tests. There is no staging or production evidence.

## 15. Regression tests

```text
python -m pytest backend/tests/test_job_discovery.py backend/tests/test_ingest.py backend/tests/test_activity_api.py backend/tests/test_activity_services.py backend/tests/test_worker_beat_schedule.py backend/tests/test_models.py backend/tests/test_automation_api.py::test_celery_schedules_the_housekeeping_tasks -q --tb=line
```

86 tests, progress 100%, exit code 0. The 6 discovery tests are included. The housekeeping assertion now expects `applyxai.discover_jobs`, which returns immediately while the flag is false.

## 16. Performance measurements

On this workstation, ingesting 200 distinct listings and reading the first 20 catalogue matches for the keyword `Role` took 0.4702 seconds. The test asserts that this stays under 5 seconds. No CPU or memory profiler was attached. Deduplication scanned at most 500 canonical rows per comparison. No live feed, no network, and no second worker process was involved. This does not show production throughput.

## 17. Rollback instructions

1. Set `JOB_DISCOVERY_ENABLED=false` and restart the API and Celery worker. The hourly task returns 0.
2. Disable a source with `POST /api/admin/job-sources/{key}/disable`. A disabled source does not fetch.
3. Revoke a stored secret with `POST /api/admin/job-sources/{key}/credential/revoke`.
4. Leave interrupted runs in place. Recovery marks a run that is still `running` after 120 seconds as `failed` and does not expire listings.
5. Schema rollback, only if the new discovery fields are unused: `alembic -c backend/alembic.ini downgrade 0043`. That drops `job_sources`, `job_discovery_runs`, `job_matches`, and the new `jobs` columns. It does not delete existing job, candidate, or institute rows.
6. Do not delete `jobs` rows as a rollback step.

## 18. Known limitations

No live RSS, employer, or licensed feed was validated. LinkedIn and Naukri cannot be enabled. The feed fetcher does not read robots.txt. The operator-supplied URL is the permission boundary. Description similarity is token overlap, not a semantic matcher, and the similar-row scan stops at 500 canonical jobs. Same-source refresh overwrites that listing's own non-empty fields. Average match quality was not measured against a labeled set. PostgreSQL revision `0044` was not executed. Login is still not limited to members of a serving institute host.

## 19. Production readiness assessment

Not production-ready. The scheduler is off. No staging host fetched a source. No production integration exists. Passing fixture tests does not show that an external job source is connected or authorized.

Phase 10 was not started.
