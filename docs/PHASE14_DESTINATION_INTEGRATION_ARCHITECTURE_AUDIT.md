# Phase 14 — Destination integration architecture audit

**Status:** Inspection complete. The implementation record is `docs/PHASE14_DESTINATION_INTEGRATION_AUDIT.md`.
**Production readiness:** Not assumed. Phase 15 is not started.

## Current destination architecture

`application_destinations` is one row per hostname. It stores `capability` (`supported_api`, `authorized_browser`, `human_assisted`, `unsupported`, `blocked`), `mock_only`, and `automation_allowed`. LinkedIn and Naukri are seeded blocked. `mock.applyxai.test` is the only host the Phase 13 orchestrator will execute, and only as a local mock. `describe_destination` treats public reachability as irrelevant: `automation_allowed` is forced false and `external_contact` is false.

Phase 9 job sources are a separate discovery registry and stay behind `JOB_DISCOVERY_ENABLED=false`. They are not an application-submission path.

Candidate authorization, execution requests, attempts, events, evidence, interventions, and worker leases stay on the Phase 11 and Phase 13 tables. Phase 13.1 events already store previous status, new status, actor, and worker. Adapters must not update those rows.

## Supported integration methods

The current code has one method: the local mock browser flow. Official APIs, employer APIs, portals, and OAuth are not implemented. This phase adds the method and permission fields, and adapters that declare operations. Only `local_mock` on `mock.applyxai.test` may run. Other methods can be registered and reviewed. Their submit operation stays blocked.

## Authorization requirements

Phase 11 authorization remains the only candidate submission consent. It is already candidate, job, destination, version, and resume specific, expiring, and revocable. Agent approval does not grant it. Execution also requires an approved destination permission. Public DNS or an open website is not permission.

Permission states are `unregistered`, `pending_review`, `operator_recorded`, `provider_verified`, `approved`, `suspended`, `rejected`, and `expired`. Evidence recording sets `operator_recorded`. It does not set `provider_verified` or `approved`. Approval is a separate super-admin action. LinkedIn and Naukri cannot be approved.

## Provider restrictions

LinkedIn and Naukri remain `blocked` and `rejected`. No scrape, login, MFA, CAPTCHA, or unsupported submit path is added. A future official integration would need a new review. This phase does not perform that review.

## Candidate data flow

The authorization screen already shows employer, job, location, destination URL, resume name, and confirmed answers to the owning candidate. It will also show integration method, permission state, and the destination's declared data categories. Answers stay hidden from staff. Execution evidence remains a short reference, not a resume or answer payload.

## Credential handling

Platform Fernet helpers already encrypt secrets. Destination credentials, if stored, use that helper, are scoped to one destination and one candidate, and are not returned by APIs. Mock execution does not read them. OTP is not stored. This phase does not collect candidate passwords or call a provider token endpoint.

## Capability model

The existing capability column stays. A destination also lists the operations it is approved to perform. The orchestrator rejects an operation that is not on that list. The mock adapter may validate, describe fields, and prepare. It returns evidence. The orchestrator remains the only writer of execution status. `submit_application` on a non-mock adapter is rejected.

## Execution and reconciliation

Real submission is not enabled. Mock success remains `submission_pending_confirmation` plus `simulated_confirmation`, never `submitted`. Missing confirmation remains `outcome_uncertain` and raises `REVIEW_REQUIRED` on retry. A provider receipt is not invented from page text.

## Security risks

Treating an operator note as provider permission, letting an adapter set `submitted`, retrying an uncertain result, or enabling a non-mock host would break the Phase 13 boundary. The implementation keeps those paths closed. `DESTINATION_INTEGRATIONS_ENABLED` defaults false and does not turn on live submission.

## Implementation sequence

1. Extend `application_destinations` and add a destination review table. Preserve existing rows.
2. Add the approval workflow and the adapter contract.
3. Require approved, enabled, unexpired local-mock permission before execution.
4. Extend the admin destination list and the candidate authorization summary.
5. Prove migration on disposable PostgreSQL and keep the Phase 8–13.1 suites passing.
