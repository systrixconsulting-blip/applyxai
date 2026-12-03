# OD-05 — Feature flag decision package (draft)

**Status:** **OPEN — PENDING ENGINEERING SIGN-OFF**  
**Version:** 0.1 draft · **Date:** 2026-11-07  
**Not DECIDED.** Implementation exists in `config.py`; approval does not.

---

## Proposed flags

| Flag | Phase | Default (all envs until approved) | Gates |
|------|-------|-----------------------------------|--------|
| `ENABLE_MONETIZATION_CATALOGUE` | 1 | **`false`** (prod must stay false until release record) | Admin catalogue APIs/UI; optional candidate **shell** data |
| `ENABLE_MONETIZATION_CHECKOUT_V2` | 2 | **`false`** | Order-first checkout routing only (not implemented) |

---

## What each flag may enable

| Flag | May enable | Must **not** enable |
|------|------------|---------------------|
| Catalogue | Read paths for published SKUs when ON; admin catalogue regardless of candidate visibility governance | Checkout, payment, approving/publishing prices without governance, live providers |
| Checkout V2 | New order-first checkout endpoints when Phase 2 exists and flag ON | Catalogue publish, price approval, provider production config, live charges by itself |

---

## Production rules (proposed)

1. Both flags **OFF** unless explicitly approved per environment.
2. Turning catalogue ON does **not** approve prices (OD-03) or legal entity/currency (OD-02).
3. Turning checkout V2 ON does **not** replace legacy checkout as default until rollout stage approvals.
4. Emergency rollback: set flags **OFF** via env/config; no code deploy required.

---

## Ownership and audit (proposed)

| Item | Owner |
|------|--------|
| Prod flag changes | **UNASSIGNED** — Engineering + Sponsor |
| Staging/dev experimentation | **UNASSIGNED** — Engineering |
| Audit | Existing platform settings / deployment change record — **TBD** |

---

## Environment matrix (proposed)

| Environment | Catalogue flag | Checkout V2 flag |
|-------------|----------------|------------------|
| Production | OFF until Product/Finance release | OFF until Phase 2 GO + rollout plan |
| Staging | Allowlist only after Eng. approval | OFF until Phase 2 pilot |
| Local dev | Engineer discretion | OFF unless Phase 2 dev |

---

## Engineering decision record (sign here)

| Field | Value |
|-------|--------|
| Decision | ☐ **APPROVE** proposed names and rules ☐ **REJECT** ☐ **DEFER** |
| Approver | **UNASSIGNED** |
| Date | **TBD** |
| Ticket | **TBD** |

Until signed, **OD-05 remains OPEN** in [`OPEN_DECISIONS.md`](./OPEN_DECISIONS.md).
