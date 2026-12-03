# Phase 15 — Staging validation

**Hosted staging: BLOCKED.** No separate staging host, domain, Redis instance, or object store was provided. Production personal data was not copied anywhere.

The disposable PostgreSQL database on port 5433 is not a staging environment. It was used for migration, backup, and a concurrency update, then stopped.

The synthetic workflow required for a real staging sign-off was not executed on a staging host:

1. Super Admin creates an institute.
2. Candidate and assigned agent.
3. Preparation, resume review, and two-step approval.
4. Explicit authorization for one job and the local mock destination.
5. Mock browser confirmation recorded as simulated.
6. Revocation, cancellation, and a worker crash with the correct state.
7. Admin monitor showing simulated confirmation separately from employer confirmation.

Pieces of that workflow are covered by the existing automated tests on SQLite and by the earlier Phase 13 and 14 audits. Those tests are not a staging deployment. No screenshot of a staging host was taken because the host does not exist.

No real employer site was contacted.
