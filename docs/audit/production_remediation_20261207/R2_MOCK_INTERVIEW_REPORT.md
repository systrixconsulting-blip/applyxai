# R2 mock interview report (DEF-011)

## Implementation

Existing mock interview API/service with AI provider settings, session turns, feedback, and per-job limits.

## Defect class

Entitlement: free plan `mock_interviews_per_month=0` blocked session creation. Tests already call `grant_metered_plan(..., mock_interviews=10)`.

## Result

`test_mock_interviews_api` green on focused and full-module retest. No fabricated live provider responses introduced.
