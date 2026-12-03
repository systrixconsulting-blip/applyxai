"""Log-only hostname observation. The response, session, and route stay unchanged.

Trusted host: ``request.url.hostname`` is the host the ASGI server already accepted.
When the process is run under Uvicorn with ``--proxy-headers``, that value is rewritten
from ``X-Forwarded-Host`` only for a peer in ``--forwarded-allow-ips``. This middleware
does not read ``X-Forwarded-Host`` itself. Nginx is not changed here.
"""

from __future__ import annotations

import logging
import re
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.services.hostname_resolver import database_failure, resolve_hostname

logger = logging.getLogger("applyxai.hostname")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class HostnameObservationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        started = time.perf_counter()
        resolution = _observe(request)
        request.state.hostname_resolution = resolution
        _log(request, resolution, (time.perf_counter() - started) * 1000)
        return await call_next(request)


def _observe(request: Request):
    session = None
    try:
        session = _session(request)
        return resolve_hostname(session, request.url.hostname or "", settings)
    except Exception:
        return database_failure()
    finally:
        if session is not None:
            session.close()


def _session(request: Request):
    factory = getattr(request.app.state, "session_factory", None)
    if factory is None:
        return SessionLocal()
    return factory()


def _log(request: Request, resolution, duration_ms: float) -> None:
    fields = resolution.log_fields()
    fields.update({
        "method": request.method,
        "path": request.url.path,
        "duration_ms": round(duration_ms, 3),
        "request_id": _request_id(request),
        "forwarded_host_ignored": _forwarded_host_present(request),
    })
    logger.info("tenant_hostname_resolution", extra=fields)


def _request_id(request: Request) -> str | None:
    value = request.headers.get("x-request-id", "")
    if _REQUEST_ID.fullmatch(value):
        return value
    return None


def _forwarded_host_present(request: Request) -> bool:
    """True when a client sent the header. The value is not logged and is not used."""
    return "x-forwarded-host" in request.headers
