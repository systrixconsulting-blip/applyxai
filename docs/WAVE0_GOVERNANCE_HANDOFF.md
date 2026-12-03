# Wave 0 — governance handoff

**Date:** 2026-11-07  
**Scope:** Documentation and process only — **no** Phase 2 code in this wave.

---

## Repository snapshot

| Item | Value |
|------|--------|
| Branch | `socialapp` |
| Commit | `d2f6d08c10c18213483b24e3ab7d46775bfbffc0` |
| Dirty paths | **105** (docs ~46, backend ~27, frontend ~13, other ~19) |
| `docs/monetization/` | Was untracked; now part of `docs/` deliverables — **owner must `git add`** |
| New docs | `MASTER_PROJECT_PLAN.md`, `MASTER_PLAN_TRACEABILITY.md`, `BACKLOG.md`, etc. |

---

## Recommended source-control strategy (owner decision)

1. **Inventory** — Run `git status` and tag paths: `monetization-phase1`, `unrelated`, `docs-only`, `deletions-review`.
2. **Commit slice A** — `docs/` master plan + traceability + monetization gate docs (no secrets).
3. **Commit slice B** — Backend/frontend Phase 1 monetization (0041, catalogue, staff, UI).
4. **Defer** — Unrelated deletes/edits until owner confirms per path.
5. **Do not** `reset --hard`, `clean -fd`, or mass `checkout` without owner OK.

---

## Test scheduling (Wave 0)

| Item | Command | Last result | Action |
|------|---------|-------------|--------|
| Monetization bundle | See evidence index | 70 pass | Re-run before each release |
| Vitest full | `npm test -- --run` | 147 pass, 1 fail | Fix `LoginScreen` label/`htmlFor` or exception Form E |
| PG migrations | `TEST_POSTGRES_URL=... pytest test_migrations` | NOT RUN | Provision disposable Postgres |
| SQLite full chain | `test_migrations[sqlite]` | Fail @ 0040 | Document only; prod uses Postgres |

---

## Approvals not in Wave 0

Forms A–F remain blank: [`monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md`](./monetization/PHASE_2_HUMAN_APPROVAL_PACKET.md).

---

## Exit criteria for Wave 0 (engineering checklist)

- [ ] Master plan and traceability in repo (**done**)
- [ ] Owner picks git commit strategy
- [ ] `docs/monetization` tracked
- [ ] PG migration test scheduled or waived with written exception
- [x] LoginPage failure fixed (`LoginScreen` a11y + test button matcher)
- [x] Staff suspend/revoke tests added (11 monetization tests pass)

When exit criteria met → start **Wave 1** human sign-offs.
