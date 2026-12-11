# Final production readiness

**Production deploy decision: CONDITIONAL GO — pending owner Form signatures**

Engineering package for scoped 1.2.27 release is **LOCKED** (`docs/governance/RELEASE_1_2_27_ENGINEERING_LOCK.md`, Alembic `0081`, `requirements.lock`). Wet-ink Forms A–F cannot be fabricated by engineering.

## Cleared by engineering

- Backend / frontend regression certification
- Candidate isolation + fail-closed external actions
- Resume quotas
- AI workforce removed from public marketing (out of scope for 1.2.27)
- Monetization / live apply remain flag-off
- `.env.production.example` + release scope + owner sign-off packet

## Owner must complete (blocks Full GO / deploy authorization)

1. Sign `docs/governance/OWNER_SIGN_OFF_PACKET.md` (Forms A–E; Form F = DEFER unless enabling paid checkout)
2. Authorize Form E release commits for Alembic 0053–0074 + product tree
3. Provision production Postgres + Redis + secrets from `.env.production.example`
4. Only then: deploy with monetization OFF

## Explicitly disabled in this release

- Live multi-agent AI workforce
- Checkout v2 / live PSP
- Live LinkedIn/Naukri/ATS submit and signup automation

## Out of scope (not a blocker)

- **MP-MON-12 Employer Contract Management** — **CLOSED — OUT OF SCOPE** (2026-12-08). No employer-contract / placement-fee / RPO billing. See `docs/monetization/OD_MP_MON_12_EMPLOYER_CONTRACTS_OUT_OF_SCOPE.md`.
- **MP-MON-03 Discounts / Promotions** — **CLOSED — OUT OF SCOPE** (2026-12-08). No coupons, promo campaigns, or discount engines. Fixed catalogue pricing preserved. See `docs/monetization/OD_MP_MON_03_DISCOUNTS_PROMOTIONS_OUT_OF_SCOPE.md`.

See: `docs/governance/RELEASE_SCOPE_1_2_27.md`, `docs/governance/FINAL_PENDING_INVENTORY_1_2_27.md`, `docs/audit/production_remediation_20261207/CONDITIONAL_GO_DECISION.md`
