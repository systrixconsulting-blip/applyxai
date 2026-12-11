"""Platform AI: admin-configured provider, models, and API key (never sent to clients)."""

from __future__ import annotations

import base64
import json
import logging
import mimetypes
import struct
import time
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
from typing import Any, TypeVar
import httpx
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.services.ai_url_safety import assert_ai_base_url_safe
from backend.app.services.platform_settings_service import (
    EffectiveAi,
    get_ai_registry,
    get_effective_ai,
    resolve_providers_for_call,
)

logger = logging.getLogger("applyxai.ai")

_T = TypeVar("_T")
# Busy / auth / quota → try next enabled provider. Do not failover validation (400) errors.
_FAILOVER_CODES = frozenset(
    {
        "AI_RATE_LIMIT",
        "AI_UNAVAILABLE",
        "AI_TIMEOUT",
        "AI_QUOTA_EXHAUSTED",
        "AI_AUTH_FAILED",
    }
)
_GEMINI_API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
_GEMINI_TTS_MODEL = "gemini-2.5-flash-preview-tts"
_GEMINI_TTS_VOICE = "Kore"

_CHAT_TIMEOUT = 90.0
_CHAT_ATTEMPTS = 3
_RETRY_STATUS = {429, 502, 503}

# Approximate USD per 1M tokens (OpenAI list prices as of late 2025; used for ledger estimates).
_PRICE_PER_MTOK: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gpt-4o-mini-transcribe": (1.25, 0.0),
    "whisper-1": (0.006 * 1000, 0.0),  # ~$0.006 / min approximated as prompt-side
    "text-embedding-3-small": (0.02, 0.0),
    "text-embedding-3-large": (0.13, 0.0),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.00),
}
_DEFAULT_CHAT_PRICE = (0.50, 1.50)


@dataclass(frozen=True)
class AiCallRecord:
    attempts: int
    prompt_tokens: int | None
    completion_tokens: int | None
    cost_usd: float | None
    cost_recorded: bool
    error_code: str | None
    model: str | None = None
    provider: str | None = None


_last_call: ContextVar[AiCallRecord | None] = ContextVar("applyxai_ai_call", default=None)


def last_call() -> AiCallRecord | None:
    return _last_call.get()


def estimate_cost_usd(
    model: str | None,
    prompt_tokens: int | None,
    completion_tokens: int | None,
) -> float | None:
    """Estimate USD cost from token usage. Returns None when tokens are missing."""
    if prompt_tokens is None and completion_tokens is None:
        return None
    pin = int(prompt_tokens or 0)
    cout = int(completion_tokens or 0)
    if pin < 0 or cout < 0:
        return None
    key = (model or "").strip().lower()
    rates = _PRICE_PER_MTOK.get(key)
    if rates is None:
        for name, pair in _PRICE_PER_MTOK.items():
            if name in key:
                rates = pair
                break
    if rates is None:
        rates = _DEFAULT_CHAT_PRICE
    cost = (pin * rates[0] + cout * rates[1]) / 1_000_000.0
    return round(cost, 8)


def _retry_pause(attempt: int) -> None:
    time.sleep(0.2 * attempt)


def _record_call(
    *,
    attempts: int,
    prompt_tokens: int | None,
    completion_tokens: int | None,
    error_code: str | None,
    model: str | None = None,
    provider: str | None = None,
) -> AiCallRecord:
    cost = None if error_code else estimate_cost_usd(model, prompt_tokens, completion_tokens)
    record = AiCallRecord(
        attempts=attempts,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost,
        cost_recorded=cost is not None,
        error_code=error_code,
        model=model,
        provider=provider,
    )
    _last_call.set(record)
    return record


def _raise_for_provider_response(resp: httpx.Response, *, context: str = "API") -> None:
    """Map HTTP failures from OpenAI-compatible or Gemini calls to AppError."""
    if resp.status_code < 400:
        return
    logger.warning("AI %s error %s: %s", context, resp.status_code, resp.text[:500])
    text_l = (resp.text or "").lower()
    if resp.status_code in (401, 403):
        raise AppError(
            "AI_AUTH_FAILED",
            "The platform AI API key was rejected. An admin should set a valid key under Admin → Settings → AI and run Test AI.",
            502,
        )
    if (
        "insufficient_quota" in text_l
        or "credit_balance_exhausted" in text_l
        or "no credits remaining" in text_l
        or "prepayment credits are depleted" in text_l
        or "resource_exhausted" in text_l
    ):
        raise AppError(
            "AI_QUOTA_EXHAUSTED",
            "The AI provider account has no credits remaining for this API key/project.",
            502,
        )
    if resp.status_code == 402:
        raise AppError(
            "AI_QUOTA_EXHAUSTED",
            "The AI provider requires billing credits (HTTP 402). Top up the provider project and retry.",
            502,
        )
    if resp.status_code == 429:
        raise AppError("AI_RATE_LIMIT", "The AI provider rate limit was hit. Try again in a moment.", 502)
    if resp.status_code in (502, 503):
        raise AppError("AI_UNAVAILABLE", "The AI provider is unavailable.", 503)
    raise AppError("AI_ERROR", f"The AI provider returned an error ({resp.status_code}).", 502)


def _is_failover_error(exc: BaseException) -> bool:
    if isinstance(exc, AppError):
        return exc.code in _FAILOVER_CODES
    if isinstance(exc, httpx.TimeoutException):
        return True
    return False


def _with_provider_failover(db: Session | None, operation: str, fn: Callable[[EffectiveAi], _T]) -> _T:
    """Run fn(cfg) against ordered enabled providers; failover on busy/auth/quota."""
    providers = resolve_providers_for_call(db)
    if not providers:
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    last_exc: AppError | None = None
    for idx, cfg in enumerate(providers):
        try:
            return fn(cfg)
        except Exception as exc:
            if not _is_failover_error(exc):
                raise
            last_exc = exc if isinstance(exc, AppError) else AppError("AI_UNAVAILABLE", str(exc), 503)
            remaining = len(providers) - idx - 1
            logger.warning(
                "AI %s provider=%s failed (%s); %s failover target(s) left",
                operation,
                cfg.provider,
                getattr(last_exc, "code", type(exc).__name__),
                remaining,
            )
            if remaining <= 0:
                break
            continue
    assert last_exc is not None
    raise last_exc


_EMBED_TIMEOUT = 60.0
_AUDIO_TIMEOUT = 90.0
# The fastest OpenAI transcription model; whisper-1 is the fallback for keys or proxies without it.
_TRANSCRIBE_MODELS = ("gpt-4o-mini-transcribe", "whisper-1")
# Sample Indian-English interview speech so Whisper biases toward that accent and vocabulary.
INDIAN_ENGLISH_STT_PROMPT = (
    "My notice period is two months and my current CTC is twelve lakhs. "
    "I prefer hybrid or WFH roles in Bangalore, Hyderabad, Chennai, Mumbai, Pune, or Noida. "
    "I completed BTech and an internship as a fresher."
)

# One pooled client keeps TLS connections to the provider open between calls (saves ~0.5 s per request).
_http = httpx.Client(
    timeout=_CHAT_TIMEOUT,
    limits=httpx.Limits(max_connections=40, max_keepalive_connections=20, keepalive_expiry=120.0),
)


class AiTask(str, Enum):
    APP_ANSWER = "app_answer"
    APP_ANSWER_SELECT = "app_answer_select"
    RESUME_MATCH = "resume_match"
    RESUME_TAILOR = "resume_tailor"
    RESUME_SCORE = "resume_score"
    RESUME_INTAKE = "resume_intake"
    JD_EXTRACT = "jd_extract"
    COMPANY_REVIEW = "company_review"
    COMPANY_PROFILE = "company_profile"
    MOCK_INTERVIEW = "mock_interview"
    MOCK_INTERVIEW_FEEDBACK = "mock_interview_feedback"
    TEST = "test"


def _model_for_task(cfg: "EffectiveAi", task: AiTask) -> str:
    fast = {
        AiTask.APP_ANSWER,
        AiTask.APP_ANSWER_SELECT,
        AiTask.RESUME_MATCH,
        AiTask.RESUME_SCORE,
        AiTask.RESUME_INTAKE,
        AiTask.JD_EXTRACT,
        AiTask.COMPANY_PROFILE,
        AiTask.MOCK_INTERVIEW,
        AiTask.TEST,
    }
    return cfg.models["fast"] if task in fast else cfg.models["strong"]


def ai_available(db: Session | None, *, feature: str) -> bool:
    return get_ai_registry(db).feature_on(feature)


def complete(
    db: Session | None,
    task: AiTask,
    *,
    system: str,
    user: str,
    feature: str = "applications",
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
) -> str:
    if not get_ai_registry(db).feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    return complete_messages(db, task, messages=messages, feature=feature, temperature=temperature, max_tokens=max_tokens)


def complete_with_config(
    cfg: "EffectiveAi",
    task: AiTask,
    *,
    system: str,
    user: str,
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
) -> str:
    """Same as complete() for a config already read from the database, so it can run on a worker thread."""
    model = _model_for_task(cfg, task)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    return _messages_for_provider(cfg, model, messages, temperature, max_tokens)


def stream_complete(
    db: Session | None,
    task: AiTask,
    *,
    system: str,
    user: str,
    feature: str = "applications",
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
) -> Iterator[str]:
    """Yield the reply in pieces as the provider writes it."""
    if not get_ai_registry(db).feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def _run(cfg: EffectiveAi) -> list[str]:
        model = _model_for_task(cfg, task)
        return list(_stream_for_provider(cfg, model, messages, temperature, max_tokens))

    chunks = _with_provider_failover(db, "stream", _run)
    yield from chunks


def _message_has_vision(messages: list[dict[str, Any]]) -> bool:
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    return True
    return False


def _messages_for_provider(
    cfg: EffectiveAi,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None,
    max_tokens: int,
) -> str:
    if cfg.provider == "gemini":
        return _gemini_messages(cfg, model, messages, temperature, max_tokens)
    return _openai_messages(cfg, model, messages, temperature, max_tokens)


def complete_messages(
    db: Session | None,
    task: AiTask,
    *,
    messages: list[dict[str, Any]],
    feature: str = "applications",
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
) -> str:
    if not get_ai_registry(db).feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)

    def _run(cfg: EffectiveAi) -> str:
        model = _model_for_task(cfg, task)
        return _messages_for_provider(cfg, model, messages, temperature, max_tokens)

    return _with_provider_failover(db, "chat", _run)


def transcribe_audio(
    db: Session | None,
    *,
    audio_bytes: bytes,
    filename: str,
    feature: str = "mock_interview",
    language: str | None = None,
    prompt: str | None = None,
) -> str:
    if not get_ai_registry(db).feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)

    def _run(cfg: EffectiveAi) -> str:
        if cfg.provider == "gemini":
            return _gemini_transcribe(cfg, audio_bytes, filename, language=language, prompt=prompt)
        return _openai_transcribe(cfg, audio_bytes, filename, language=language, prompt=prompt)

    return _with_provider_failover(db, "stt", _run)


def synthesize_speech(
    db: Session | None,
    text: str,
    *,
    feature: str = "mock_interview",
    voice: str = "nova",
    model: str = "tts-1",
    instructions: str | None = None,
    speed: float | None = None,
) -> bytes:
    if not get_ai_registry(db).feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    snippet = (text or "").strip()[:4096]
    if not snippet:
        return b""

    def _run(cfg: EffectiveAi) -> bytes:
        if cfg.provider == "gemini":
            return _gemini_synthesize(cfg, snippet, voice=voice)
        return _openai_synthesize(
            cfg, snippet, voice=voice, model=model, instructions=instructions, speed=speed
        )

    return _with_provider_failover(db, "tts", _run)


def embed(db: Session | None, texts: list[str], *, feature: str = "resume") -> list[list[float]]:
    if not get_ai_registry(db).feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    if not texts:
        return []

    def _run(cfg: EffectiveAi) -> list[list[float]]:
        if cfg.provider == "gemini":
            return _gemini_embed(cfg, texts)
        return _openai_embed(cfg, texts)

    return _with_provider_failover(db, "embed", _run)


def _openai_transcribe(
    cfg: EffectiveAi,
    audio_bytes: bytes,
    filename: str,
    *,
    language: str | None = None,
    prompt: str | None = None,
) -> str:
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    url = f"{cfg.base_url}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {cfg.api_key}"}
    resp = None
    for model in _TRANSCRIBE_MODELS:
        data: dict[str, str] = {"model": model, "temperature": "0"}
        if language:
            data["language"] = language
        if prompt:
            data["prompt"] = prompt[:800]
        resp = _http.post(
            url, headers=headers, files={"file": (filename, audio_bytes)}, data=data, timeout=_AUDIO_TIMEOUT
        )
        if resp.status_code not in (400, 403, 404):
            break
    assert resp is not None
    if resp.status_code >= 400:
        _raise_for_provider_response(resp, context="transcription")
    try:
        return (resp.json().get("text") or "").strip()
    except (TypeError, ValueError) as exc:
        raise AppError("AI_ERROR", "Unexpected transcription response.", 502) from exc


def _openai_synthesize(
    cfg: EffectiveAi,
    snippet: str,
    *,
    voice: str,
    model: str,
    instructions: str | None,
    speed: float | None,
) -> bytes:
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    url = f"{cfg.base_url}/audio/speech"
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    body: dict[str, Any] = {"model": model, "input": snippet, "voice": voice, "response_format": "mp3"}
    if instructions:
        body["instructions"] = instructions.strip()[:4096]
    if speed is not None:
        body["speed"] = max(0.25, min(4.0, float(speed)))
    resp = _http.post(url, headers=headers, json=body, timeout=_AUDIO_TIMEOUT)
    if resp.status_code >= 400:
        _raise_for_provider_response(resp, context="speech")
    return resp.content


def _openai_embed(cfg: EffectiveAi, texts: list[str]) -> list[list[float]]:
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    model = cfg.models.get("embedding") or "text-embedding-3-small"
    url = f"{cfg.base_url}/embeddings"
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    body = {"model": model, "input": texts}
    resp = _http.post(url, headers=headers, json=body, timeout=_EMBED_TIMEOUT)
    if resp.status_code >= 400:
        logger.warning("Embedding API error %s: %s", resp.status_code, resp.text[:500])
        _raise_for_provider_response(resp, context="embedding")
    data = resp.json()
    usage = data.get("usage") if isinstance(data, dict) else None
    prompt_tokens = usage.get("prompt_tokens") or usage.get("total_tokens") if isinstance(usage, dict) else None
    _record_call(
        attempts=1,
        prompt_tokens=int(prompt_tokens) if prompt_tokens is not None else None,
        completion_tokens=0,
        error_code=None,
        model=model,
        provider=cfg.provider,
    )
    items = sorted(data.get("data", []), key=lambda x: x.get("index", 0))
    return [item["embedding"] for item in items]


def _openai_messages(
    cfg: EffectiveAi, model: str, messages: list[dict[str, Any]], temperature: float | None, max_tokens: int
) -> str:
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    url = f"{cfg.base_url}/chat/completions"
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    body: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": max_tokens}
    if temperature is not None:
        body["temperature"] = temperature
    last_error = "AI_UNAVAILABLE"
    for attempt in range(1, _CHAT_ATTEMPTS + 1):
        try:
            resp = _http.post(url, headers=headers, json=body, timeout=_CHAT_TIMEOUT)
        except httpx.TimeoutException:
            last_error = "AI_TIMEOUT"
            if attempt < _CHAT_ATTEMPTS:
                _retry_pause(attempt)
                continue
            _record_call(
                attempts=attempt,
                prompt_tokens=None,
                completion_tokens=None,
                error_code=last_error,
                model=model,
                provider=cfg.provider,
            )
            raise AppError("AI_TIMEOUT", "The AI provider timed out.", 503)
        if resp.status_code in _RETRY_STATUS:
            text_l = (resp.text or "").lower()
            if resp.status_code == 429 and (
                "insufficient_quota" in text_l
                or "credit_balance_exhausted" in text_l
                or "no credits remaining" in text_l
            ):
                _record_call(
                    attempts=attempt,
                    prompt_tokens=None,
                    completion_tokens=None,
                    error_code="AI_QUOTA_EXHAUSTED",
                    model=model,
                    provider=cfg.provider,
                )
                raise AppError(
                    "AI_QUOTA_EXHAUSTED",
                    "The OpenAI account has no credits remaining for this API key/organization.",
                    502,
                )
            last_error = "AI_UNAVAILABLE"
            if attempt < _CHAT_ATTEMPTS:
                _retry_pause(attempt)
                continue
            _record_call(
                attempts=attempt,
                prompt_tokens=None,
                completion_tokens=None,
                error_code=last_error,
                model=model,
                provider=cfg.provider,
            )
            raise AppError("AI_UNAVAILABLE", "The AI provider is unavailable.", 503)
        if resp.status_code >= 400:
            _raise_for_provider_response(resp, context="chat")
        data = resp.json()
        usage = data.get("usage") if isinstance(data, dict) else None
        prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
        try:
            text = (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, TypeError) as exc:
            _record_call(
                attempts=attempt,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                error_code="AI_ERROR",
                model=model,
                provider=cfg.provider,
            )
            raise AppError("AI_ERROR", "Unexpected response from the AI provider.", 502) from exc
        _record_call(
            attempts=attempt,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            error_code=None,
            model=model,
            provider=cfg.provider,
        )
        return text
    _record_call(
        attempts=_CHAT_ATTEMPTS,
        prompt_tokens=None,
        completion_tokens=None,
        error_code=last_error,
        model=model,
        provider=cfg.provider,
    )
    raise AppError(last_error, "The AI provider is unavailable.", 503)


def _openai_chat(cfg: EffectiveAi, model: str, system: str, user: str, temperature: float | None, max_tokens: int) -> str:
    return _openai_messages(
        cfg, model, [{"role": "system", "content": system}, {"role": "user", "content": user}], temperature, max_tokens
    )


def _parse_json_object(text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                raise AppError(
                    "PROVIDER_INVALID_RESPONSE",
                    "Provider returned non-JSON content for a structured workforce request.",
                    502,
                ) from exc
        else:
            raise AppError(
                "PROVIDER_INVALID_RESPONSE",
                "Provider returned non-JSON content for a structured workforce request.",
                502,
            ) from exc
    if not isinstance(parsed, dict):
        raise AppError(
            "PROVIDER_INVALID_RESPONSE",
            "Provider JSON must be an object for workforce structured requests.",
            502,
        )
    return parsed


def complete_json_messages(
    cfg: EffectiveAi,
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """JSON object completion for workforce structured contracts (OpenAI or Gemini)."""
    if not cfg.configured:
        raise AppError("AI_DISABLED", "Platform AI API key is not configured.", 503)
    if not cfg.enabled:
        raise AppError("AI_DISABLED", "Platform AI is disabled in administrator settings.", 503)
    if cfg.provider == "gemini":
        return _gemini_json_messages(cfg, model, messages, temperature, max_tokens)
    return _openai_json_messages(
        cfg, model=model, messages=messages, temperature=temperature, max_tokens=max_tokens, timeout_seconds=timeout_seconds
    )


def _coerce_model_for_provider(cfg: EffectiveAi, requested: str | None) -> str:
    """Drop cross-provider model names when failing over (gpt-* on Gemini, etc.)."""
    req = (requested or "").strip()
    lower = req.lower()
    if cfg.provider == "gemini":
        if req and "gpt" not in lower and "text-embedding-3" not in lower and "whisper" not in lower:
            return req
        return cfg.models.get("fast") or "gemini-2.0-flash"
    if req and not lower.startswith("gemini") and "embedding-004" not in lower:
        return req
    return cfg.models.get("fast") or "gpt-4o-mini"


def complete_json_messages_failover(
    db: Session | None,
    *,
    model: str | None = None,
    messages: list[dict[str, Any]],
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Workforce JSON with multi-provider busy failover."""

    def _run(cfg: EffectiveAi) -> dict[str, Any]:
        use_model = _coerce_model_for_provider(cfg, model)
        return complete_json_messages(
            cfg,
            model=use_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )

    return _with_provider_failover(db, "workforce-json", _run)


def _openai_json_messages(
    cfg: EffectiveAi,
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    url = f"{cfg.base_url}/chat/completions"
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    augmented = list(messages)
    if augmented and augmented[0].get("role") == "system":
        sys = str(augmented[0].get("content") or "")
        if "json" not in sys.lower():
            augmented[0] = {
                **augmented[0],
                "content": sys + "\nRespond with a single JSON object only. No markdown.",
            }
    else:
        augmented = [
            {"role": "system", "content": "Respond with a single JSON object only. No markdown."},
            *augmented,
        ]
    body: dict[str, Any] = {
        "model": model,
        "messages": augmented,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    if temperature is not None:
        body["temperature"] = temperature
    timeout = float(timeout_seconds or _CHAT_TIMEOUT)
    last_error = "AI_UNAVAILABLE"
    for attempt in range(1, _CHAT_ATTEMPTS + 1):
        try:
            resp = _http.post(url, headers=headers, json=body, timeout=timeout)
        except httpx.TimeoutException:
            last_error = "AI_TIMEOUT"
            if attempt < _CHAT_ATTEMPTS:
                _retry_pause(attempt)
                continue
            _record_call(
                attempts=attempt,
                prompt_tokens=None,
                completion_tokens=None,
                error_code=last_error,
                model=model,
                provider=cfg.provider,
            )
            raise AppError("AI_TIMEOUT", "The AI provider timed out.", 503)
        if resp.status_code in _RETRY_STATUS:
            text_l = (resp.text or "").lower()
            if resp.status_code == 429 and (
                "insufficient_quota" in text_l
                or "credit_balance_exhausted" in text_l
                or "no credits remaining" in text_l
            ):
                _record_call(
                    attempts=attempt,
                    prompt_tokens=None,
                    completion_tokens=None,
                    error_code="AI_QUOTA_EXHAUSTED",
                    model=model,
                    provider=cfg.provider,
                )
                raise AppError(
                    "AI_QUOTA_EXHAUSTED",
                    "The OpenAI account has no credits remaining for this API key/organization.",
                    502,
                )
            last_error = "AI_RATE_LIMIT" if resp.status_code == 429 else "AI_UNAVAILABLE"
            if attempt < _CHAT_ATTEMPTS:
                _retry_pause(attempt)
                continue
            _record_call(
                attempts=attempt,
                prompt_tokens=None,
                completion_tokens=None,
                error_code=last_error,
                model=model,
                provider=cfg.provider,
            )
            code = "AI_RATE_LIMIT" if resp.status_code == 429 else "AI_UNAVAILABLE"
            raise AppError(code, "The AI provider is unavailable or rate limited.", 503)
        if resp.status_code >= 400:
            text_l = (resp.text or "").lower()
            if resp.status_code in (401, 403):
                _record_call(
                    attempts=attempt,
                    prompt_tokens=None,
                    completion_tokens=None,
                    error_code="AI_AUTH_FAILED",
                    model=model,
                    provider=cfg.provider,
                )
                raise AppError(
                    "AI_AUTH_FAILED",
                    "The platform AI API key was rejected. An admin should update Admin → Settings → AI.",
                    502,
                )
            if (
                "insufficient_quota" in text_l
                or "credit_balance_exhausted" in text_l
                or "no credits remaining" in text_l
            ):
                _record_call(
                    attempts=attempt,
                    prompt_tokens=None,
                    completion_tokens=None,
                    error_code="AI_QUOTA_EXHAUSTED",
                    model=model,
                    provider=cfg.provider,
                )
                raise AppError("AI_QUOTA_EXHAUSTED", "The AI provider quota is exhausted.", 502)
            _raise_for_provider_response(resp, context="workforce-json")
        data = resp.json()
        usage = data.get("usage") if isinstance(data, dict) else None
        prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
        try:
            text = (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, TypeError) as exc:
            _record_call(
                attempts=attempt,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                error_code="AI_ERROR",
                model=model,
                provider=cfg.provider,
            )
            raise AppError("AI_ERROR", "Unexpected response from the AI provider.", 502) from exc
        _record_call(
            attempts=attempt,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            error_code=None,
            model=model,
            provider=cfg.provider,
        )
        return _parse_json_object(text)
    _record_call(
        attempts=_CHAT_ATTEMPTS,
        prompt_tokens=None,
        completion_tokens=None,
        error_code=last_error,
        model=model,
        provider=cfg.provider,
    )
    raise AppError(last_error, "The AI provider is unavailable.", 503)


def known_chat_model_names() -> set[str]:
    """Models with explicit pricing entries (soft allowlist seed)."""
    return set(_PRICE_PER_MTOK.keys())


def _stream_for_provider(
    cfg: EffectiveAi,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None,
    max_tokens: int,
) -> Iterator[str]:
    if cfg.provider == "gemini":
        yield from _gemini_stream(cfg, model, messages, temperature, max_tokens)
        return
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    body: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": max_tokens, "stream": True}
    if temperature is not None:
        body["temperature"] = temperature
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    with _http.stream("POST", f"{cfg.base_url}/chat/completions", headers=headers, json=body) as resp:
        if resp.status_code >= 400:
            resp.read()
            _raise_for_provider_response(resp, context="chat")
        for line in resp.iter_lines():
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            try:
                delta = json.loads(line[6:])["choices"][0]["delta"].get("content")
            except (ValueError, KeyError, IndexError, TypeError):
                continue
            if delta:
                yield delta


def _openai_content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        bits: list[str] = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                bits.append(str(part.get("text") or ""))
        return "\n".join(bits)
    return str(content or "")


def _gemini_parts_from_content(content: Any) -> list[dict[str, Any]]:
    """Convert OpenAI-style content (string or multimodal parts) to Gemini parts."""
    if isinstance(content, str):
        return [{"text": content}] if content else [{"text": ""}]
    if not isinstance(content, list):
        return [{"text": str(content or "")}]
    parts: list[dict[str, Any]] = []
    for part in content:
        if not isinstance(part, dict):
            continue
        if part.get("type") == "text":
            parts.append({"text": str(part.get("text") or "")})
        elif part.get("type") == "image_url":
            image = part.get("image_url") or {}
            url = str(image.get("url") or "")
            if url.startswith("data:") and ";base64," in url:
                header, b64 = url.split(";base64,", 1)
                mime = header[5:] if header.startswith("data:") else "image/jpeg"
                parts.append({"inline_data": {"mime_type": mime, "data": b64}})
            elif url:
                parts.append({"text": f"[image:{url}]"})
    return parts or [{"text": ""}]


def _gemini_messages(
    cfg: EffectiveAi, model: str, messages: list[dict[str, Any]], temperature: float | None, max_tokens: int
) -> str:
    system_bits: list[str] = []
    contents: list[dict] = []
    for msg in messages:
        role = msg.get("role")
        if role == "system":
            system_bits.append(_openai_content_to_text(msg.get("content")))
        elif role == "user":
            contents.append({"role": "user", "parts": _gemini_parts_from_content(msg.get("content"))})
        elif role == "assistant":
            contents.append({"role": "model", "parts": _gemini_parts_from_content(msg.get("content"))})
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Begin."}]}]
    system = "\n\n".join(b for b in system_bits if b.strip())
    return _gemini_complete(cfg, model, system, "", temperature, max_tokens, contents=contents)


def _gemini_complete(
    cfg: EffectiveAi,
    model: str,
    system: str,
    user: str,
    temperature: float | None,
    max_tokens: int,
    *,
    contents: list[dict] | None = None,
    response_mime_type: str | None = None,
) -> str:
    url = f"{_GEMINI_API_ROOT}/models/{model}:generateContent"
    params = {"key": cfg.api_key}
    gen: dict[str, Any] = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        gen["temperature"] = temperature
    if response_mime_type:
        gen["responseMimeType"] = response_mime_type
    if contents is None:
        contents = [{"role": "user", "parts": [{"text": f"{system}\n\n{user}"}]}]
    body: dict[str, Any] = {"contents": contents, "generationConfig": gen}
    if system.strip():
        body["systemInstruction"] = {"parts": [{"text": system}]}
    try:
        resp = _http.post(url, params=params, json=body, timeout=_CHAT_TIMEOUT)
    except httpx.TimeoutException as exc:
        raise AppError("AI_TIMEOUT", "The AI provider timed out.", 503) from exc
    if resp.status_code >= 400:
        _raise_for_provider_response(resp, context="Gemini")
    data = resp.json()
    usage = data.get("usageMetadata") if isinstance(data, dict) else None
    prompt_tokens = usage.get("promptTokenCount") if isinstance(usage, dict) else None
    completion_tokens = usage.get("candidatesTokenCount") if isinstance(usage, dict) else None
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    except (KeyError, IndexError, TypeError) as exc:
        _record_call(
            attempts=1,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            error_code="AI_ERROR",
            model=model,
            provider="gemini",
        )
        raise AppError("AI_ERROR", "Unexpected response from Gemini.", 502) from exc
    _record_call(
        attempts=1,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        error_code=None,
        model=model,
        provider="gemini",
    )
    return text


def _gemini_stream(
    cfg: EffectiveAi,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None,
    max_tokens: int,
) -> Iterator[str]:
    system_bits: list[str] = []
    contents: list[dict] = []
    for msg in messages:
        role = msg.get("role")
        if role == "system":
            system_bits.append(_openai_content_to_text(msg.get("content")))
        elif role == "user":
            contents.append({"role": "user", "parts": _gemini_parts_from_content(msg.get("content"))})
        elif role == "assistant":
            contents.append({"role": "model", "parts": _gemini_parts_from_content(msg.get("content"))})
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Begin."}]}]
    system = "\n\n".join(b for b in system_bits if b.strip())
    url = f"{_GEMINI_API_ROOT}/models/{model}:streamGenerateContent"
    params = {"key": cfg.api_key, "alt": "sse"}
    gen: dict[str, Any] = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        gen["temperature"] = temperature
    body: dict[str, Any] = {"contents": contents, "generationConfig": gen}
    if system.strip():
        body["systemInstruction"] = {"parts": [{"text": system}]}
    try:
        with _http.stream("POST", url, params=params, json=body, timeout=_CHAT_TIMEOUT) as resp:
            if resp.status_code >= 400:
                resp.read()
                _raise_for_provider_response(resp, context="Gemini-stream")
            for line in resp.iter_lines():
                if not line.startswith("data: "):
                    continue
                payload = line[6:].strip()
                if not payload or payload == "[DONE]":
                    continue
                try:
                    data = json.loads(payload)
                    parts = data["candidates"][0]["content"]["parts"]
                    for part in parts:
                        text = part.get("text") if isinstance(part, dict) else None
                        if text:
                            yield text
                except (ValueError, KeyError, IndexError, TypeError):
                    continue
    except httpx.TimeoutException as exc:
        raise AppError("AI_TIMEOUT", "The AI provider timed out.", 503) from exc


def _gemini_json_messages(
    cfg: EffectiveAi,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float | None,
    max_tokens: int,
) -> dict[str, Any]:
    augmented = list(messages)
    if augmented and augmented[0].get("role") == "system":
        sys = str(_openai_content_to_text(augmented[0].get("content")))
        if "json" not in sys.lower():
            augmented[0] = {
                **augmented[0],
                "content": sys + "\nRespond with a single JSON object only. No markdown.",
            }
    else:
        augmented = [
            {"role": "system", "content": "Respond with a single JSON object only. No markdown."},
            *augmented,
        ]
    system_bits: list[str] = []
    contents: list[dict] = []
    for msg in augmented:
        role = msg.get("role")
        if role == "system":
            system_bits.append(_openai_content_to_text(msg.get("content")))
        elif role == "user":
            contents.append({"role": "user", "parts": _gemini_parts_from_content(msg.get("content"))})
        elif role == "assistant":
            contents.append({"role": "model", "parts": _gemini_parts_from_content(msg.get("content"))})
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "{}"}]}]
    system = "\n\n".join(b for b in system_bits if b.strip())
    text = _gemini_complete(
        cfg,
        model,
        system,
        "",
        temperature,
        max_tokens,
        contents=contents,
        response_mime_type="application/json",
    )
    return _parse_json_object(text)


def _guess_audio_mime(filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename or "")
    if mime and mime.startswith("audio/"):
        return mime
    lower = (filename or "").lower()
    if lower.endswith(".wav"):
        return "audio/wav"
    if lower.endswith(".mp3"):
        return "audio/mpeg"
    if lower.endswith(".webm"):
        return "audio/webm"
    if lower.endswith(".ogg"):
        return "audio/ogg"
    if lower.endswith(".m4a"):
        return "audio/mp4"
    return "audio/webm"


def _gemini_transcribe(
    cfg: EffectiveAi,
    audio_bytes: bytes,
    filename: str,
    *,
    language: str | None = None,
    prompt: str | None = None,
) -> str:
    model = cfg.models.get("fast") or "gemini-2.0-flash"
    instruction = (prompt or "Transcribe the audio exactly. Return only the transcript text.").strip()
    if language:
        instruction += f" Language hint: {language}."
    contents = [
        {
            "role": "user",
            "parts": [
                {"text": instruction},
                {
                    "inline_data": {
                        "mime_type": _guess_audio_mime(filename),
                        "data": base64.b64encode(audio_bytes).decode("ascii"),
                    }
                },
            ],
        }
    ]
    return _gemini_complete(cfg, model, "", "", 0.0, 2048, contents=contents).strip()


def _pcm16_to_wav(pcm: bytes, *, sample_rate: int = 24000, channels: int = 1) -> bytes:
    """Wrap raw PCM s16le as a WAV container (Gemini TTS often returns raw PCM)."""
    byte_rate = sample_rate * channels * 2
    block_align = channels * 2
    data_size = len(pcm)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        byte_rate,
        block_align,
        16,
        b"data",
        data_size,
    )
    return header + pcm


def _gemini_synthesize(cfg: EffectiveAi, text: str, *, voice: str = "nova") -> bytes:
    model = cfg.models.get("tts") or _GEMINI_TTS_MODEL
    # Map common OpenAI voice names onto Gemini prebuilt voices when possible.
    voice_map = {
        "nova": "Kore",
        "shimmer": "Aoede",
        "alloy": "Puck",
        "echo": "Charon",
        "fable": "Fenrir",
        "onyx": "Orus",
    }
    voice_name = voice_map.get((voice or "").lower(), voice if voice and voice[0].isupper() else _GEMINI_TTS_VOICE)
    url = f"{_GEMINI_API_ROOT}/models/{model}:generateContent"
    params = {"key": cfg.api_key}
    body = {
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}},
        },
    }
    try:
        resp = _http.post(url, params=params, json=body, timeout=_AUDIO_TIMEOUT)
    except httpx.TimeoutException as exc:
        raise AppError("AI_TIMEOUT", "The AI provider timed out.", 503) from exc
    if resp.status_code >= 400:
        _raise_for_provider_response(resp, context="Gemini-tts")
    data = resp.json()
    try:
        parts = data["candidates"][0]["content"]["parts"]
        inline = next(p.get("inlineData") or p.get("inline_data") for p in parts if isinstance(p, dict))
        b64 = inline.get("data")
        mime = str(inline.get("mimeType") or inline.get("mime_type") or "")
        raw = base64.b64decode(b64)
    except (KeyError, IndexError, TypeError, StopIteration, ValueError) as exc:
        raise AppError("AI_ERROR", "Unexpected speech response from Gemini.", 502) from exc
    _record_call(
        attempts=1,
        prompt_tokens=None,
        completion_tokens=None,
        error_code=None,
        model=model,
        provider="gemini",
    )
    if "wav" in mime or raw[:4] == b"RIFF":
        return raw
    if "mpeg" in mime or "mp3" in mime:
        return raw
    # Default Gemini TTS audio is PCM s16le @ 24kHz.
    return _pcm16_to_wav(raw)


def _gemini_embed(cfg: EffectiveAi, texts: list[str]) -> list[list[float]]:
    model = cfg.models.get("embedding") or "text-embedding-004"
    vectors: list[list[float]] = []
    prompt_tokens_total = 0
    for text in texts:
        url = f"{_GEMINI_API_ROOT}/models/{model}:embedContent"
        params = {"key": cfg.api_key}
        body = {"content": {"parts": [{"text": text}]}}
        try:
            resp = _http.post(url, params=params, json=body, timeout=_EMBED_TIMEOUT)
        except httpx.TimeoutException as exc:
            raise AppError("AI_TIMEOUT", "The AI provider timed out.", 503) from exc
        if resp.status_code >= 400:
            _raise_for_provider_response(resp, context="Gemini-embed")
        data = resp.json()
        try:
            values = data["embedding"]["values"]
            vectors.append([float(v) for v in values])
        except (KeyError, TypeError, ValueError) as exc:
            raise AppError("AI_ERROR", "Unexpected embedding response from Gemini.", 502) from exc
        meta = data.get("usageMetadata") if isinstance(data, dict) else None
        if isinstance(meta, dict) and meta.get("promptTokenCount") is not None:
            prompt_tokens_total += int(meta["promptTokenCount"])
    _record_call(
        attempts=1,
        prompt_tokens=prompt_tokens_total or None,
        completion_tokens=0,
        error_code=None,
        model=model,
        provider="gemini",
    )
    return vectors
