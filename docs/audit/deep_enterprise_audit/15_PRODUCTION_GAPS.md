# 15 — Production gaps (consolidated)

All items traced to evidence in this audit pack.

| ID | Severity | Gap | Owner |
|----|----------|-----|-------|
| AUDIT-DEEP-001 | CRITICAL | `APP_ENV=development` on EC2 | Platform / DevOps |
| AUDIT-DEEP-002 | CRITICAL | `PAYMENT_PROVIDER=null` | Finance + Engineering |
| AUDIT-DEEP-003 | HIGH | Public `/api/docs` | Engineering |
| AUDIT-DEEP-004 | HIGH | Alembic **0040** vs code **0041** | Engineering + DBA |
| AUDIT-DEEP-005 | HIGH | Phase 1 acceptance / Phase 2 NO-GO | Sponsor + Product |
| AUDIT-DEEP-006 | HIGH | No Android app | Product |
| AUDIT-DEEP-007 | MEDIUM | ClamAV off | Security |
| AUDIT-DEEP-008 | MEDIUM | Backup schedule / restore proof | DevOps |
| AUDIT-DEEP-009 | MEDIUM | Celery beat mock abandon signal | Engineering |
| AUDIT-DEEP-014 | MEDIUM | Staff UI governance | Product |
| AUDIT-DEEP-030 | MEDIUM | No load tests | Engineering |

---

## Configuration vs policy

`backend/app/core/config.py` `_production_requirements` would **reject** current `.env` **if** `APP_ENV=production`. Running as `development` **sidesteps** that guard — systemic misconfiguration, not absent rules.

---

## Documentation / process gaps

| Gap | Evidence |
|-----|----------|
| Historical `APPLYX_AI_COMPLETE_AUDIT.md` missing | Git search |
| Dirty / untracked monetization docs | `PHASE_2_GATE_CLOSURE_REVIEW.md` |
| `TEST_POSTGRES_URL` not on audit machine | Gate doc |

---

## Monitoring gaps

- No demonstrated on-host backup cron
- No APM dashboard review
- Mock interview abandon log WARN

---

## Public site vs enterprise

[`SITE_AUDIT_COMPARE.md`](../../SITE_AUDIT_COMPARE.md) showed **HTTP parity** — that does **not** clear items in this table.

---

## Verdict

**15 open production/enterprise gaps**, **4 CRITICAL/HIGH blocking**. Remediation order in `16_FINAL_IMPLEMENTATION_ROADMAP.md`.