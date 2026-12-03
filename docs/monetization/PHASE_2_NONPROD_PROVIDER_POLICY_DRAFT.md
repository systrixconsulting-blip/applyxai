# Non-production payment provider policy (draft)

**Status:** **DRAFT — NOT APPROVED**  
**Date:** 2026-11-07  
**Owners:** Finance + Engineering (**UNASSIGNED**)

---

## 1. CI / automated tests

| Rule | Detail |
|------|--------|
| Provider | **Null/mock** adapter only |
| Real money | **Prohibited** |
| Keys | **No** live or sandbox secrets in CI logs or repo |

## 2. Staging

| Rule | Detail |
|------|--------|
| Provider | Razorpay and/or Stripe **sandbox** — **one or both TBD** (OD-01) |
| Approval | Finance + Engineering sign Form D before credentials |
| Webhooks | Sandbox signing secrets; verify signatures on all test webhooks |
| Instruments | Test cards/instruments only per provider docs |

## 3. Production

**Out of scope** for Phase 2 implementation GO. Separate OD-01 decision.

## 4. Controls

| Topic | Requirement |
|-------|----------------|
| Credential storage | Server-side platform settings / secrets manager — **no** docs with values |
| Rotation | **TBD** owner |
| Environment separation | Distinct sandbox vs prod accounts |
| Monitoring | Reconcile sandbox `Payment` / `BillingEvent` — **TBD** dashboard |
| Disable | Engineering can disable provider via settings + flag OFF |

## 5. Prohibitions (Phase 2 authorized scope)

- Live provider keys in automated tests  
- Real customer money, payouts, production captures  
- Enabling checkout V2 flag without this policy approved  

## 6. Approval (Form D)

| Role | Signature | Date | Reference |
|------|-----------|------|-----------|
| Finance | **UNASSIGNED** | **TBD** | **TBD** |
| Engineering | **UNASSIGNED** | **TBD** | **TBD** |
