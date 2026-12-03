"""In-process operational alerts. External delivery runs only when a webhook is configured."""

from __future__ import annotations

import json
import logging
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.app.core.config import settings

logger = logging.getLogger("applyxai.alerts")

_DEDUPE_SECONDS = 60
_MAX_ATTEMPTS = 3
_events: list["AlertEvent"] = []
_last_sent: dict[str, datetime] = {}


@dataclass
class AlertEvent:
    code: str
    severity: str
    message: str
    correlation_id: str
    created_at: datetime
    attempts: list[dict] = field(default_factory=list)
    delivered: bool = False
    suppressed: bool = False


def recent_alerts() -> list[AlertEvent]:
    return list(_events)


def clear_alerts() -> None:
    _events.clear()
    _last_sent.clear()


def emit_alert(code: str, severity: str, message: str, correlation_id: str = "") -> AlertEvent:
    """Record one alert. A repeated code inside the dedupe window is stored and not delivered again."""
    now = datetime.now(timezone.utc)
    correlation_id = correlation_id or uuid.uuid4().hex
    event = AlertEvent(
        code=code,
        severity=severity,
        message=message[:300],
        correlation_id=correlation_id,
        created_at=now,
    )
    previous = _last_sent.get(code)
    if previous is not None and (now - previous).total_seconds() < _DEDUPE_SECONDS:
        event.suppressed = True
        _events.append(event)
        _persist(event)
        return event
    _last_sent[code] = now
    _deliver(event)
    _events.append(event)
    _persist(event)
    return event


def _deliver(event: AlertEvent) -> None:
    url = (settings.ALERT_WEBHOOK_URL or "").strip()
    if not url:
        event.attempts.append({"target": "local", "result": "external_delivery_not_configured"})
        return
    body = json.dumps({
        "code": event.code,
        "severity": event.severity,
        "message": event.message,
        "correlation_id": event.correlation_id,
        "created_at": event.created_at.isoformat(),
    }).encode()
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    for _attempt in range(_MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                event.attempts.append({"target": "webhook", "result": f"http_{response.status}"})
                if 200 <= response.status < 300:
                    event.delivered = True
                    return
        except Exception as exc:
            event.attempts.append({"target": "webhook", "result": type(exc).__name__})
            logger.warning("Alert delivery failed for %s", event.code)


def _persist(event: AlertEvent) -> None:
    """Append one record. A write failure must not raise into the caller."""
    try:
        directory = Path(settings.STORAGE_DIR)
        directory.mkdir(parents=True, exist_ok=True)
        record = {
            "code": event.code,
            "severity": event.severity,
            "message": event.message,
            "correlation_id": event.correlation_id,
            "created_at": event.created_at.isoformat(),
            "delivered": event.delivered,
            "suppressed": event.suppressed,
            "attempts": event.attempts,
        }
        with (directory / "operational-alerts.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
    except Exception:
        logger.warning("Alert record was not stored")
