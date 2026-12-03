"""Per-execution browser state. Nothing here is shared across executions.

This is not a Playwright site driver. A real browser, when one is added later,
must call ``open_context`` and ``close_context`` rather than reuse a profile.
"""

from __future__ import annotations

import uuid


class BrowserContext:
    def __init__(self, execution_id: str):
        self.execution_id = execution_id
        self.cookies: dict[str, str] = {}
        self.local_storage: dict[str, str] = {}
        self.session_storage: dict[str, str] = {}
        self.closed = False


_CONTEXTS: dict[str, BrowserContext] = {}


def open_context(execution_id: uuid.UUID | str) -> BrowserContext:
    key = str(execution_id)
    if key in _CONTEXTS and not _CONTEXTS[key].closed:
        raise RuntimeError("execution already has an open browser context")
    context = BrowserContext(key)
    _CONTEXTS[key] = context
    return context


def context_for(execution_id: uuid.UUID | str) -> BrowserContext | None:
    context = _CONTEXTS.get(str(execution_id))
    if context is None or context.closed:
        return None
    return context


def close_context(execution_id: uuid.UUID | str) -> None:
    context = _CONTEXTS.get(str(execution_id))
    if context is None:
        return
    context.cookies.clear()
    context.local_storage.clear()
    context.session_storage.clear()
    context.closed = True
    _CONTEXTS.pop(str(execution_id), None)


def reset_for_tests() -> None:
    _CONTEXTS.clear()
