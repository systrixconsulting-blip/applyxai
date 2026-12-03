"""Local alert capture. No external provider is called unless a webhook is set."""

from backend.app.core.config import settings
from backend.app.services.operational_alerts import clear_alerts, emit_alert, recent_alerts


def test_alerts_dedupe_and_hide_nothing_sensitive():
    clear_alerts()
    first = emit_alert("redis_unavailable", "critical", "Redis health check failed", "corr-1")
    second = emit_alert("redis_unavailable", "critical", "Redis health check failed", "corr-1")
    assert first.suppressed is False
    assert second.suppressed is True
    assert first.attempts[0]["result"] == "external_delivery_not_configured"
    blob = str(recent_alerts())
    assert settings.SECRET_KEY not in blob
    assert "password" not in blob.lower()
    clear_alerts()


def test_webhook_failure_does_not_raise(monkeypatch):
    clear_alerts()
    monkeypatch.setattr(settings, "ALERT_WEBHOOK_URL", "http://127.0.0.1:9/alerts")
    event = emit_alert("backup_failed", "warning", "Backup did not finish")
    assert event.delivered is False
    assert len(event.attempts) == 3
    clear_alerts()


def test_alert_record_is_appended_and_a_local_receiver_can_accept_it(monkeypatch, tmp_path):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            received.append(json.loads(self.rfile.read(length)))
            self.send_response(204)
            self.end_headers()

        def log_message(self, fmt, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address
    monkeypatch.setattr(settings, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(settings, "ALERT_WEBHOOK_URL", f"http://{host}:{port}/alerts")
    clear_alerts()
    event = emit_alert("storage_unavailable", "warning", "Disk check failed", "corr-local")
    server.shutdown()
    assert event.delivered is True
    assert received[0]["code"] == "storage_unavailable"
    assert "candidate" not in received[0]
    text = (tmp_path / "operational-alerts.jsonl").read_text(encoding="utf-8")
    assert "corr-local" in text
    assert settings.SECRET_KEY not in text
    clear_alerts()
