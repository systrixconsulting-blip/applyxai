"""Platform AI: admin-configured provider, models, and API key (never sent to clients)."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
from typing import Any
import httpx
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.core.platform_defaults import DEFAULT_AI
from backend.app.services.ai_url_safety import assert_ai_base_url_safe
from backend.app.services.platform_settings_service import EffectiveAi, get_effective_ai

logger = logging.getLogger("applyxai.ai")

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
    if resp.status_code in (401, 403):
        raise AppError(
            "AI_AUTH_FAILED",
            "The platform AI API key was rejected. An admin should set a valid key under Admin → Settings → AI and run Test AI.",
            502,
        )
    if resp.status_code == 429:
        raise AppError("AI_RATE_LIMIT", "The AI provider rate limit was hit. Try again in a moment.", 502)
    raise AppError("AI_ERROR", f"The AI provider returned an error ({resp.status_code}).", 502)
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
        AiTask.MOCK_INTERVIEW,
        AiTask.TEST,
    }
    return cfg.models["fast"] if task in fast else cfg.models["strong"]


def ai_available(db: Session | None, *, feature: str) -> bool:
    cfg = get_effective_ai(db)
    return cfg.feature_on(feature)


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
    cfg = get_effective_ai(db)
    if not cfg.feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    model = _model_for_task(cfg, task)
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
    if cfg.provider == "gemini":
        return _gemini_messages(cfg, model, messages, temperature, max_tokens)
    return _openai_messages(cfg, model, messages, temperature, max_tokens)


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
    """Yield the reply in pieces as the provider writes it. Gemini returns it in one piece."""
    cfg = get_effective_ai(db)
    if not cfg.feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    model = _model_for_task(cfg, task)
    if cfg.provider == "gemini":
        yield _gemini_messages(cfg, model, messages, temperature, max_tokens)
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


def _message_has_vision(messages: list[dict[str, Any]]) -> bool:
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    return True
    return False


def complete_messages(
    db: Session | None,
    task: AiTask,
    *,
    messages: list[dict[str, Any]],
    feature: str = "applications",
    temperature: float | None = 0.2,
    max_tokens: int = 1500,
) -> str:
    cfg = get_effective_ai(db)
    if not cfg.feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    model = _model_for_task(cfg, task)
    if cfg.provider == "gemini":
        if _message_has_vision(messages):
            raise AppError(
                "AI_UNSUPPORTED",
                "Camera presentation analysis requires an OpenAI-compatible vision model.",
                503,
            )
        return _gemini_messages(cfg, model, messages, temperature, max_tokens)
    return _openai_messages(cfg, model, messages, temperature, max_tokens)


def transcribe_audio(
    db: Session | None,
    *,
    audio_bytes: bytes,
    filename: str,
    feature: str = "mock_interview",
    language: str | None = None,
    prompt: str | None = None,
) -> str:
    cfg = get_effective_ai(db)
    if not cfg.feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    if cfg.provider == "gemini":
        raise AppError("AI_UNSUPPORTED", "Audio transcription requires an OpenAI-compatible provider.", 503)
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    url = f"{cfg.base_url}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {cfg.api_key}"}
    resp = None
    for model in _TRANSCRIBE_MODELS:
        data = {"model": model, "temperature": "0"}
        if language:
            data["language"] = language
        if prompt:
            data["prompt"] = prompt[:800]
        resp = _http.post(url, headers=headers, files={"file": (filename, audio_bytes)}, data=data, timeout=_AUDIO_TIMEOUT)
        if resp.status_code not in (400, 403, 404):
            break
    if resp.status_code >= 400:
        _raise_for_provider_response(resp, context="transcription")
    try:
        return (resp.json().get("text") or "").strip()
    except (TypeError, ValueError) as exc:
        raise AppError("AI_ERROR", "Unexpected transcription response.", 502) from exc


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
    cfg = get_effective_ai(db)
    if not cfg.feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    if cfg.provider == "gemini":
        raise AppError("AI_UNSUPPORTED", "Speech synthesis requires an OpenAI-compatible provider.", 503)
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    snippet = (text or "").strip()[:4096]
    if not snippet:
        return b""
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


def embed(db: Session | None, texts: list[str], *, feature: str = "resume") -> list[list[float]]:
    cfg = get_effective_ai(db)
    if not cfg.feature_on(feature):
        raise AppError("AI_DISABLED", "Platform AI is not enabled or configured for this feature.", 503)
    if cfg.provider == "gemini":
        raise AppError(
            "AI_UNSUPPORTED",
            "Embeddings require an OpenAI-compatible provider (Gemini embeddings are not wired).",
            503,
        )
    if not texts:
        return []
    assert_ai_base_url_safe(cfg.base_url, provider=cfg.provider)
    model = cfg.models.get("embedding") or "text-embedding-3-small"
    url = f"{cfg.base_url}/embeddings"
    headers = {"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"}
    body = {"model": model, "input": texts}
    resp = _http.post(url, headers=headers, json=body, timeout=_EMBED_TIMEOUT)
    if resp.status_code >= 400:
        logger.warning("Embedding API error %s: %s", resp.status_code, resp.text[:500])
        raise AppError("AI_ERROR", "The AI provider rejected the embedding request.", 502)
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


def _gemini_messages(
    cfg: EffectiveAi, model: str, messages: list[dict[str, str]], temperature: float | None, max_tokens: int
) -> str:
    system = "\n\n".join(m["content"] for m in messages if m.get("role") == "system")
    contents: list[dict] = []
    for msg in messages:
        if msg.get("role") == "user":
            contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
        elif msg.get("role") == "assistant":
            contents.append({"role": "model", "parts": [{"text": msg["content"]}]})
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Begin."}]}]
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
) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    params = {"key": cfg.api_key}
    gen: dict[str, Any] = {"maxOutputTokens": max_tokens}
    if temperature is not None:
        gen["temperature"] = temperature
    if contents is None:
        contents = [{"role": "user", "parts": [{"text": f"{system}\n\n{user}"}]}]
    body: dict[str, Any] = {"contents": contents, "generationConfig": gen}
    if system.strip():
        body["systemInstruction"] = {"parts": [{"text": system}]}
    resp = _http.post(url, params=params, json=body)
    if resp.status_code >= 400:
        _raise_for_provider_response(resp, context="Gemini")
    data = resp.json()
    usage = data.get("usageMetadata") if isinstance(data, dict) else None
    prompt_tokens = usage.get("promptTokenCount") if isinstance(usage, dict) else None
    completion_tokens = usage.get("candidatesTokenCount") if isinstance(usage, dict) else None
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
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
