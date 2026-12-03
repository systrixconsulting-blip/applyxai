# 09 — AI provider audit

**Core:** `backend/app/services/ai_service.py`, `platform_settings_service.py`, `mock_interview_*`, specialised `*_ai_service.py` modules.

---

## Providers supported

| Provider | Usage | Gating |
|----------|-------|--------|
| OpenAI-compatible HTTP | Chat, JSON tasks, vision (some) | Admin-configured base URL + API key |
| Google Gemini | Chat path `_gemini_messages` | Admin provider selector |
| ElevenLabs | Mock interview TTS | `elevenlabs_client.py`; falls back to OpenAI TTS |
| Platform defaults | Seed models | `backend/app/core/platform_defaults.py` |

**Security:** API keys stored server-side; never returned to clients (`ai_service.py` module docstring).

---

## Feature flags (per feature)

`ai_available()` / `cfg.feature_on(feature)` — disabled features return `AppError AI_DISABLED` (503).

Tasks include: application answers, resume tailor/score, mock interview, screening AI, etc. (see `AiTask` enum).

---

## Prompt / output controls

- Temperature defaults (~0.2) on `complete()`
- JSON extraction in domain services (e.g. `professional_ai_service.py`)
- Tests assert **no invented employment** in several AI fill tests (some failures in ad-hoc full pytest — run under CI `APP_ENV=test`)

---

## Token / cost tracking

| Item | Status |
|------|--------|
| Per-request token logging | **Partial** — httpx client, limited structured cost metrics |
| Master plan budgets | **Not implemented** (MP worker cost monitoring) |

---

## Issues

### AUDIT-DEEP-028 — AI misconfiguration surfaces in admin-only recovery

| Field | Value |
|-------|--------|
| **Severity** | MEDIUM |
| **Evidence** | `AI_AUTH_FAILED` user message points to Admin → Settings |
| **Impact** | Candidate features down when key invalid |
| **Resolution** | Health check for AI + alerts |

### AUDIT-DEEP-029 — Gemini lacks audio transcription

| Field | Value |
|-------|--------|
| **Severity** | LOW |
| **Evidence** | `ai_service.py` L184–185 |
| **Impact** | Mock interview audio path needs OpenAI-compatible provider |
| **Resolution** | Document provider matrix |

---

## Safe connectivity

**No live API keys invoked** during this audit (read-only code review). CI tests mock HTTP where possible.

---

## Verdict

AI layer is **mature for SaaS features** with admin-managed keys. **Enterprise GO** requires cost monitoring, penetration review of prompt injection on application-fill, and production key rotation runbooks.