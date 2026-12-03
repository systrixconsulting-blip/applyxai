# Phase 9.1 — Discovery security and reliability hardening

**Classification:** IMPLEMENTED AND SECURITY-TESTED

The existing catalogue and discovery pipeline were hardened. No new job source was added. LinkedIn and Naukri stay unsupported. No live feed was fetched. Browser workers stayed off. `TENANT_ENFORCEMENT` was not changed. This is local SQLite evidence, not a production rollout.

## Files changed

Created:

- `backend/app/services/outbound_fetch.py`
- `backend/alembic/versions/20261202_0045_discovery_hardening.py`
- `backend/tests/test_discovery_hardening.py`
- `docs/PHASE9_1_DISCOVERY_SECURITY_HARDENING_AUDIT.md`

Modified:

- `backend/app/services/job_discovery.py`
- `backend/app/services/job_match.py`
- `backend/app/models/job.py`
- `backend/app/models/discovery.py`
- `backend/app/models/__init__.py`
- `backend/app/api/admin_job_sources.py`
- `backend/tests/test_job_discovery.py`

## SSRF protection

`fetch_text` allows only `http` and `https` on ports 80 and 443. It rejects URLs with embedded credentials, numeric hosts, `localhost`, and `metadata.google.internal`. It resolves the host once, rejects the whole result if any address is loopback, private, link-local, multicast, reserved, unspecified, documentation-range, or the cloud metadata addresses `169.254.169.254` and `fd00:ec2::254`, and passes only that checked IP to the connector. The connector does not resolve the name again. Redirects are not followed automatically. Each redirect is checked the same way before another connection, with a limit of two hops. Connect, read, and total timeouts are 5, 8, and 15 seconds. Responses stop at 1,000,000 bytes. XML is rejected when it contains a doctype or entity declaration, is malformed, exceeds 2,000 elements, or is deeper than 20 levels.

## Source authorization

Registration leaves `authorization_status` as `pending` and `permission_status` as `pending_review`. Approval records the permission basis, terms reference, authorized URL, approving user, approval time, and review date. The stored status is `operator_recorded`. The API also returns `provider_verified: false`. Enabling requires `approved`, a future review date, and a robots decision of `allow`. An administrator registering a URL does not make the source enabled or provider-verified. Suspension stores a reason and turns the source off.

## Robots policy

Before a feed can be enabled, the pipeline reads `robots.txt` for that origin through the same destination checks. `Disallow` rules for `*` and `ApplyXAI-Discovery/1.0` are applied to the feed URL. The decision is stored on the source. A fetch failure or an unreadable policy is `unavailable`, and enablement fails closed. Public access to a URL is not treated as permission to collect it. A discovery run also refuses a source whose stored robots decision is not `allow`.

## Rate limits and locks

The in-memory rate map is no longer the control. `last_fetch_at` is updated with a conditional database update, so another worker sharing the database observes the same gap. A run claims `run_lease_owner` and `run_lease_expires_at` with a conditional update. A second claim fails while the lease is current. The lease is released when the run finishes or fails. Recovery after 120 seconds marks the run failed and clears the lease so a restart does not leave the source locked and does not insert a second copy for the same idempotency key.

The concurrent test uses two claims on one SQLite database. It does not start two operating-system worker processes.

## Deduplication and field history

Candidate selection uses `company_key`, `title_key`, and city instead of the first 500 canonical rows. Description similarity runs only on that set. A 600-row catalogue still linked a later matching listing as a duplicate and left the original row canonical. Uncertain overlaps remain `needs_review`.

A refresh may replace a non-empty field only when it comes from the same source and its completeness is at least the stored completeness. Otherwise the stored value remains and `job_field_changes` records `kept`. Blank fields can be filled and are recorded as `filled_blank`. Same-source changes at equal or higher completeness are recorded as `updated`.

## Matching

The engine remains `baseline-1`. The score formula is unchanged. Each result now includes the score, dimensions evaluated, comparable count, missing information, positive matches, mismatches, and the engine version. Confidence is `insufficient` unless at least three dimensions had candidate data to compare. The explanation says an insufficient comparison is not a high-confidence match.

Four labeled examples were checked: a full profile, a partial skill overlap, a profile with no candidate data, and a job with no comparable requirements. All four matched the expected labels. That is 4 of 4 on this synthetic set. It is not a measured accuracy rate against real applications.

## Migration results

Revision `0045` revises `0044`. On a disposable SQLite database the test created a pre-0044 `jobs` row and an application, stamped `0043`, upgraded to `0044`, confirmed `ix_jobs_listing_status` and `job_sources`, upgraded to `0045`, then downgraded to `0043`. The original job title and application row were still present, and the Phase 9 and 9.1 columns were gone after downgrade.

`TEST_POSTGRES_URL` was not set. PostgreSQL was not migrated. The historical `0040` SQLite failure was not repaired.

## Tests

```text
python -m pytest backend/tests/test_discovery_hardening.py backend/tests/test_job_discovery.py backend/tests/test_ingest.py backend/tests/test_activity_services.py backend/tests/test_activity_api.py backend/tests/test_models.py backend/tests/test_worker_beat_schedule.py backend/tests/test_automation_api.py::test_celery_schedules_the_housekeeping_tasks -q --tb=line
```

94 tests, progress 100%, exit code 0. Eight of those are the new hardening tests, including private IPv4 and IPv6 destinations, DNS rebinding, redirects to a metadata address, unexpected ports, oversized responses, XML entity payloads, robots failures, unapproved enablement, lease and rate-limit claims, deduplication past 500 rows, field precedence, incomplete matching, and the `0044`/`0045` disposable migration.

## Known limitations

No live publisher was contacted, so robots and feed behavior are proven against injected responses. The production socket opener was not pointed at a public host in this run. Two database claims are not a multi-process load test. Similarity is still token overlap. PostgreSQL was not executed. Operator approval is not provider authorization.

## Production readiness

Not production-ready. Scheduled discovery and browser workers remain off. Passing these tests does not authorize collection from an external source.

Phase 10 was not started.
