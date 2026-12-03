"""Loopback pages for the Playwright runtime. Nothing here contacts an employer."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_PAGES = {
    "/": "<html><body>Mock job landing</body></html>",
    "/landing": "<html><body>Mock job landing</body></html>",
    "/login": "<html><body>Synthetic login. No password is accepted.</body></html>",
    "/form": "<html><body>Candidate information form</body></html>",
    "/upload": "<html><body><a id='dl' href='/file' download='note.txt'>resume file</a></body></html>",
    "/questions": "<html><body>Required question: notice period</body></html>",
    "/review": "<html><body>Review screen</body></html>",
    "/confirm": "<html><body>SIMULATED-CONFIRMATION</body></html>",
    "/challenge": "<html><body>Synthetic challenge. Wait for a server resolution.</body></html>",
    "/otp": "<html><body>Synthetic verification. Codes are not collected.</body></html>",
    "/fail": "<html><body>PROVIDER-FAILURE</body></html>",
    "/slow": "<html><body>SLOW-RESPONSE</body></html>",
    "/unexpected": "<html><body>UNEXPECTED-PAGE</body></html>",
}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/file":
            body = b"synthetic-resume"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Disposition", "attachment; filename=note.txt")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = _PAGES.get(path, "<html><body>missing</body></html>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        return


def start() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def base_url(server: ThreadingHTTPServer) -> str:
    host, port = server.server_address[:2]
    return f"http://{host}:{port}"
