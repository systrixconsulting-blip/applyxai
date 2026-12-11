"""Provider-independent TXT lookup for institute domain ownership challenges.

Production uses system DNS (dnspython). Tests inject MapTxtResolver via FastAPI overrides.
"""

from __future__ import annotations

import logging
from typing import Protocol

log = logging.getLogger("applyxai.domain_dns")


class TxtResolver(Protocol):
    def lookup_txt(self, name: str) -> list[str]:
        """Return TXT values for one name. Values are exact, not tokenized."""


class EmptyTxtResolver:
    """Fail closed. Used only when live DNS must not be queried."""

    def lookup_txt(self, name: str) -> list[str]:
        return []


class MapTxtResolver:
    """Deterministic answers for tests. Keys are the TXT hostnames."""

    def __init__(self, records: dict[str, list[str]] | None = None):
        self.records = records or {}

    def lookup_txt(self, name: str) -> list[str]:
        return list(self.records.get(name, []))


class SystemTxtResolver:
    """Live TXT lookup via the OS resolver (dnspython)."""

    def lookup_txt(self, name: str) -> list[str]:
        try:
            import dns.resolver
        except ImportError:
            log.warning("dnspython_missing", extra={"hostname": name})
            return []
        try:
            answers = dns.resolver.resolve(name, "TXT")
        except Exception:
            return []
        values: list[str] = []
        for rdata in answers:
            # TXT rdata can be multiple character-strings; join without quotes.
            parts = getattr(rdata, "strings", None)
            if parts is None:
                values.append(str(rdata).strip('"'))
                continue
            decoded = []
            for part in parts:
                if isinstance(part, bytes):
                    decoded.append(part.decode("utf-8", errors="replace"))
                else:
                    decoded.append(str(part))
            values.append("".join(decoded))
        return values


def get_txt_resolver() -> TxtResolver:
    """Default production resolver: live system DNS."""
    return SystemTxtResolver()
