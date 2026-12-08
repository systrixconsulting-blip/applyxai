# Remediation roadmap — PR-20261207

Ordered for production unlock. Do not deploy until P0 closed and re-audited.

## Wave R1 — Stop the bleeding (P0)

1. ~~Fix free/test plan resume quotas so tests and new candidates can upload (`DEF-001`).~~ **DONE**
2. ~~Restore/fix candidate isolation tests (`DEF-002`).~~ **DONE** — Focused PASS
3. ~~Set production env fail-closed: discovery/destination/Playwright false unless authorized (`DEF-003`).~~ **DONE** — Focused PASS
4. ~~Start Docker Desktop / enable isolated `TEST_POSTGRES_URL` + Redis; complete W0-05 (`DEF-005`).~~ **DONE**
5. Obtain Forms A–F / Form F before any checkout or live monetization (`DEF-004`) — **STILL BLOCKED (human)**

## Wave R2 — Stabilize suites (P1)

1. ~~Update settings/env.example tests for new defaults (`DEF-007`).~~ **DONE**
2. ~~Fix portal allowlist tests after LinkedIn unblock (`DEF-008`).~~ **DONE**
3. ~~Triage automation_api / agent_e2e / mock interview failures (`DEF-010`, `DEF-011`).~~ **DONE**
4. ~~Fix Vitest failures (`DEF-009`).~~ **DONE** — 244/244
5. ~~Re-run full backend + Vitest + Playwright smoke; attach new junit.~~ **DONE** — see `docs/audit/production_remediation_20261207/`

## Wave R3 — Product honesty & ops

1. ~~Remove or clearly label marketing “10 AI workers” until MP-S5 built (`DEF-012`).~~ **DONE** — Coming soon label (still NOT IMPLEMENTED)
2. Commit or explicitly stage Alembic `0053`–`0074` and dirty tree slices (`DEF-013`) — **OPEN**
3. Configure real PSP only after Form F; keep null provider out of prod (`DEF-014`) — **OPEN (expected)**
4. ~~Enable backup schedule evidence / OpenAPI disabled in production.~~ Backup/restore cert **PASS** on disposable PG; OpenAPI off when `APP_ENV=production`. ClamAV remains optional operator config.

## Wave R4 — Capacity & E2E

1. ~~Isolated load tests 10→100~~ **DONE WITH LIMITATIONS**; 250/500 deferred (`DEF-015`)
2. ~~Full browser candidate journey with mock destinations only.~~ **DONE** — 10/10
3. ~~Security retest: isolation, IDOR, CSRF, upload malware path.~~ **DONE** — 66/66 pack

## Certification snapshot

| Gate | Status |
|------|--------|
| Candidate isolation | Focused **PASS** |
| External action containment | Focused **PASS** |
| Full backend regression | **PASS** |
| Full frontend regression | **PASS** |
| Redis worker certification | **PASS** |
| Backup and restore | **PASS** |
| Browser E2E | **PASS** |
| AI workforce | **Not implemented** (labeled) |
| Security certification | **PASS** |
| Governance approval | **Blocked** |
| Performance certification | **PASS WITH LIMITATIONS** |

## Exit criteria for CONDITIONAL GO (minimum)

- P0 defects closed with green isolation + resume tests — **met except DEF-004**
- Production env overrides documented and verified on staging — **code defaults fail-closed**
- Postgres migration matrix green on disposable PG — **met**
- Forms signed for any monetization enablement — **NOT met**
- No live board submit without legal approval — **fail-closed**

## Exit criteria for GO

- All of CONDITIONAL GO plus: Vitest/backend full green, Playwright smoke green, staging load baseline accepted, PSP sandbox certified, OpenAPI off, backups proven.
- Current: engineering evidence largely met; **governance + PSP + AI workforce** keep production at **NO-GO**.
