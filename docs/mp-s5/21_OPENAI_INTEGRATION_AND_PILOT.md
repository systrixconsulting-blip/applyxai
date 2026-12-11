# MP-S5 — OpenAI workforce integration & controlled pilot readiness

**Date:** 2026-12-08  
**VERSION file:** `1.2.27` (not bumped)  
**Billable OpenAI calls executed this session:** **none**

## Integration status

| Item | Status |
| --- | --- |
| Shared credential reuse (`platform_settings.api_key_encrypted` → `get_effective_ai`) | **IMPLEMENTED** |
| Workforce gateway LIVE adapter (`ai_workforce_provider._complete_live`) | **IMPLEMENTED** |
| Uses `ai_service.complete_json_messages` (timeouts, retries, SSRF, usage) | **YES** |
| Silent mock fallback on LIVE failure | **FORBIDDEN** (errors raised) |
| Default live budgets | **0** (fail closed) |
| Live external actions unlocked by LIVE AI | **NO** |

LIVE remains blocked unless **all** of:

1. `ENABLE_AI_WORKFORCE=true`
2. `AI_WORKFORCE_LIVE_PROVIDER_ENABLED=true`
3. `AI_WORKFORCE_BUDGET_USD_MONTHLY > 0`
4. Candidate mode HYBRID/WORKFORCE + consent granted + candidate budget > 0
5. Platform AI enabled + encrypted OpenAI/compatible key decryptable
6. Workforce not emergency-suspended

## Proposed controlled live AI pilot (NOT EXECUTED)

| Setting | Proposed value |
| --- | --- |
| Global workforce monthly budget | **USD 5** |
| Candidate monthly budget | **USD 5** |
| Candidates | **1** synthetic WORKFORCE identity |
| Recurring schedules | **OFF** |
| Live portal registration | **OFF** |
| Real application submission | **OFF** |
| Live browser automation | **OFF** |
| Mailbox access | **OFF** |
| Outbound email | **OFF** |
| Monetization | **OFF** |
| Provider | Existing administrator-managed encrypted OpenAI key |

**Owner authorization required** before enabling flags or spending credits.

## Automated non-billable certification

`backend/tests/test_mp5_openai_provider_integration.py` — HTTP `MockTransport` fixtures only.
