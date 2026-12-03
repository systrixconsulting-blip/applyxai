# 16 — Final implementation roadmap (post-audit)

**Purpose:** Ordered remediation — **no code implemented in audit**. Aligns with `docs/BACKLOG.md` waves where applicable.

---

## Wave 0 — Production safety (blockers)

| # | Action | Closes | Effort |
|---|--------|--------|--------|
| 1 | Snapshot + `pg_dump` before any change | AUDIT-DEEP-008 | S |
| 2 | Fix `.env`: `APP_ENV=production`, Razorpay keys, JWT/SECRET lengths | AUDIT-DEEP-001, -002, -011 | M |
| 3 | Run `alembic upgrade head` → **0041** on PostgreSQL | AUDIT-DEEP-004, -019 | M |
| 4 | Verify `/api/docs` **404** and `/api/health` `env: production` | AUDIT-DEEP-003 | S |
| 5 | Re-run `verify_production_ops.sh` + smoke | — | S |

**Exit:** All CRITICAL cleared + signed ops checklist.

---

## Wave 1 — Governance & monetization Phase 1

| # | Action | Closes |
|---|--------|--------|
| 6 | Complete Forms A–E (`PHASE_2_HUMAN_APPROVAL_PACKET.md`) | AUDIT-DEEP-005 |
| 7 | Commit/track `docs/monetization/` per `COMMIT_SLICES.md` | Gate 8 |
| 8 | Enable `ENABLE_MONETIZATION_CATALOGUE` in staging only; publish catalogue | AUDIT-DEEP-017 |
| 9 | `TEST_POSTGRES_URL` in CI secrets; migration matrix sign-off | Gate 3 |

**Exit:** Phase 1 formal **ACCEPT** recorded.

---

## Wave 2 — Security & operations

| # | Action | Closes |
|---|--------|--------|
| 10 | Schedule `backup_postgres.sh` + quarterly restore drill | AUDIT-DEEP-008 |
| 11 | ClamAV or documented risk acceptance | AUDIT-DEEP-007 |
| 12 | Celery beat verification for mock abandon | AUDIT-DEEP-009 |
| 13 | Penetration test (OWASP + API) | Master plan Stage 8 |
| 14 | Observability: metrics + alerts for API, Celery, Redis | AUDIT-DEEP-030 |

---

## Wave 3 — Automation reliability

| # | Action | Closes |
|---|--------|--------|
| 15 | Staging Naukri/LinkedIn smoke (no prod accounts) | AUDIT-DEEP-023, -024 |
| 16 | Align `agent/VERSION.txt` or deprecate | AUDIT-DEEP-010 |
| 17 | Playwright e2e in CI with secrets | §14 gap |

---

## Wave 4 — Product expansion (optional)

| # | Action | Closes |
|---|--------|--------|
| 18 | Phase 2 checkout (only after Form F + gates) | AUDIT-DEEP-005 |
| 19 | Android greenfield **or** descope | AUDIT-DEEP-006 |
| 20 | Ledger / refunds (master plan Phase 3+) | AUDIT-DEEP-020 |

---

## Decision tree

```mermaid
flowchart TD
  A[Current state] --> B{CRITICAL prod config fixed?}
  B -->|No| N[NO-GO enterprise]
  B -->|Yes| C{Phase 1 accepted + 0041 live?}
  C -->|No| N
  C -->|Yes| D{Pen test + backup restore OK?}
  D -->|No| G[CONDITIONAL GO beta]
  D -->|Yes| Y[GO enterprise GA]
```

---

## Final decision (repeated)

| Decision | Scope |
|----------|-------|
| **NO-GO** | Enterprise / GA production readiness **today** |
| **CONDITIONAL GO** | Web SaaS + desktop **private beta** after Wave 0 only, with written risk acceptance |
| **NO-GO** | Mobile Android, Phase 2 payments, unattended automation at scale **until later waves** |

Sign-off owners: Engineering, Security, Finance, Product, Sponsor (forms in monetization packet).