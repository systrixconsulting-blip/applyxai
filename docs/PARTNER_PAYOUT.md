# Partner payout workflow (admin)

ApplyXAI accrues partner commissions when a **referred institute completes a placement student's final (balance) fee**. Advance payments and training-only students do **not** accrue. Commission is **admin % of the placement fee excluding GST**. Payouts are **requested by the partner** and **approved by an admin**.

## Accrual rules

1. Institute must have `partner_id` (referral or partner enroll).
2. Student must be on the **placement** track.
3. Placement **advance** may unlock the seat — **no** commission.
4. When the institute pays the **final/balance** fee → commission = `fee_rupees × commission_bps / 10000` (stored in paise).
5. Partner must be **approved/active** with KYC **verified** or **not required**.

Campus SaaS subscription payments and seat-activation no longer accrue partner commission.

## Prerequisites (payout)

1. Partner **KYC verified** (or marked not required) and status **approved** or **active**.
2. Partner has saved **payout account** and **IFSC** on their tax profile.
3. For **Pay now**: `RAZORPAYX_ACCOUNT_NUMBER` in `.env` (optional `RAZORPAYX_KEY_ID` / `RAZORPAYX_KEY_SECRET`; otherwise Razorpay payment keys are reused).

## Admin steps

1. Open **Admin → Partners → [partner] → Payouts**.
2. Review open payout requests; confirm accrued commission balance.
3. Set status to **Approved** only when KYC is complete (API enforces `KYC_REQUIRED` otherwise).
4. **Pay now** (RazorpayX) records `provider_transfer_id` and marks the payout **Paid**.
5. If RazorpayX is not configured, execute a bank transfer, put the transfer id in the payout **note**, then **Mark paid**. Auto-mark paid only happens after a confirmed transfer id from Pay now.

## Automation (#33)

**Shipped:** KYC gates, request/approve/paid workflow, RazorpayX **Pay now**, manual bank-transfer fallback.

Candidate-to-candidate referral codes (`C…` on `/r/{code}`) do **not** accrue partner commissions.
