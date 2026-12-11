# Final pending inventory — ApplyX AI `1.2.27`

**Date:** 2026-12-08 (updated — non–third-party completion wave)  
**VERSION:** `1.2.27` (unchanged)  
**Authority:** Owner business scope correction + engineering verification  
**Rule:** No new business requirements without owner approval. Do not delete existing functionality or database records.

---

## Scope corrections (closed — not pending)

| ID | Module | Status |
|----|--------|--------|
| MP-MON-12 | Employer Contract Management | **CLOSED — OUT OF SCOPE** |
| MP-MON-03 | Discounts and Promotions | **CLOSED — OUT OF SCOPE** |

---

## Closed in code (non–third-party)

| Item | Notes |
|------|-------|
| Candidate account nav discoverability | Vault, Job logins, Billing, Services |
| Partner marketing honesty | Per-student copy + referral link |
| Institute seat/subscription husks | Deprecated API hints; endpoints retained |
| Workforce MOCK UX honesty | Simulation labels, portal matrix |
| Vitest Vault / Onboarding / Settings / shell | Added |
| **OD-18 shared email+WhatsApp suppression** | `institute_outreach_suppressions` + send/chat/automation gates + admin UI |
| **OD-18 CRM identity map scaffolding** | `crm_entity_links` propose/confirm/rollback — **no blind merge**, no silo rewrites |
| **OD-17 transactional outbox** | `domain_outbox` + `order.fulfil` from `mark_paid` |
| Catalogue order webhook → `mark_paid` | Wired in `billing_service.handle_webhook` |
| Live-interview fulfilment handler bridge | Entitlement grant path (no external call) |

---

## 1. Internal development pending

*None remaining that are code-completable without owner policy text or inventing new products.*

OD-18 **survivorship field rules** (which field wins on confirm) remain owner-text only; staged map scaffolding already refuses blind merge and does not rewrite silos.

---

## 2. Third-party API integration pending

| Item | Notes |
|------|-------|
| Live AI provider credits | LIVE blocked when prepaid credits exhausted; MOCK available |
| Payment provider production keys / hosted checkout (OD-01) | Code paths exist; live enable gated |
| RazorpayX automatic payouts | Manual/ledger path exists |
| Inbound email IMAP for Outreach | Outbound built; inbound needs mail host |
| ACME live TLS certificate issuance | Domains UI truthful until live ACME |
| Live destination apply / signup | Adapters present; flag + evidence gated |
| Production Postgres + Redis + secrets | Ops/runtime |

---

## 3. Testing and certification pending

| Item | Notes |
|------|-------|
| Live PostgreSQL migration matrix (W0-05) | Docker/host PG certification |
| Production regression / security re-cert after Form E | Owner-gated |
| External destination live evidence packs | Before production apply flags |

---

## 4. Human approval pending

| Item | Notes |
|------|-------|
| Forms A–F owner sign-off | [`OWNER_SIGN_OFF_PACKET.md`](./OWNER_SIGN_OFF_PACKET.md) |
| Form F — enable checkout / monetization flags | Code ready, flags OFF |
| OD-01…05, OD-12…15, OD-18 policy text, OD-19…23 | Policy / legal / finance |
| Form E release commit authorization | Owner |
| Production deploy authorization | Conditional GO until Forms signed |

---

## 5. Out-of-scope requirements

| ID / topic | Status |
|------------|--------|
| **MP-MON-12** Employer Contract Management | **CLOSED — OUT OF SCOPE** |
| **MP-MON-03** Discounts and Promotions | **CLOSED — OUT OF SCOPE** |
| Employer portal as customer-facing product | OD-08 |
| Public marketing of live multi-agent AI workforce in 1.2.27 | Release-scoped out |

---

## Cross-links

- [`../BACKLOG.md`](../BACKLOG.md)
- [`../monetization/OPEN_DECISIONS.md`](../monetization/OPEN_DECISIONS.md)
- [`../monetization/OD_17_TRANSACTIONAL_OUTBOX.md`](../monetization/OD_17_TRANSACTIONAL_OUTBOX.md)
- [`RELEASE_SCOPE_1_2_27.md`](./RELEASE_SCOPE_1_2_27.md)
