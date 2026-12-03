"""Provider-independent TXT lookup.

Phase 3 does not query live DNS and does not name a DNS vendor. The default
resolver returns no records, so verification fails closed. Tests pass a
deterministic map of TXT answers.
"""

from __future__ import annotations

from typing import Protocol


class TxtResolver(Protocol):
    def lookup_txt(self, name: str) -> list[str]:
        """Return TXT values for one name. Values are exact, not tokenized."""


class EmptyTxtResolver:
    """Fail closed. This is not a live DNS implementation."""

    def lookup_txt(self, name: str) -> list[str]:
        return []


class MapTxtResolver:
    """Deterministic answers for tests. Keys are the TXT hostnames."""

    def __init__(self, records: dict[str, list[str]] | None = None):
        self.records = records or {}

    def lookup_txt(self, name: str) -> list[str]:
        return list(self.records.get(name, []))


def get_txt_resolver() -> TxtResolver:
    return EmptyTxtResolver()
