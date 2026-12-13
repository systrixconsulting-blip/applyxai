"""Rebuild nginx host allowlist (+ optional custom vhosts) from active institute domains.

Activation never reloads nginx by itself in tests. Production calls ``sync_edge`` after
go-live; failures are logged and returned to the caller without rolling back DB state.

Writes are atomic and file-locked so concurrent workers cannot leave a partial allowlist
or skip reload after a successful write (the failure mode that surfaces as browser
ERR_HTTP2_PROTOCOL_ERROR when nginx still returns 444 for a host that is already in DB).
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models import DomainType, InstituteDomain
from backend.app.services.edge_proxy import allowlist as render_allowlist

log = logging.getLogger("applyxai.edge_allowlist")

# Prefer a world-writable lock path: /etc/nginx/snippets is often root-owned while the
# allowlist file itself is app-writable, so creating a sibling lock file can fail.
_LOCK_PATH = Path("/tmp/applyxai-host-allowlist.lock")


def active_hostnames(db: Session) -> list[str]:
    rows = db.scalars(
        select(InstituteDomain.hostname).where(
            InstituteDomain.is_active.is_(True),
            InstituteDomain.removed_at.is_(None),
            InstituteDomain.suspended_at.is_(None),
            InstituteDomain.released_at.is_(None),
        ).order_by(InstituteDomain.hostname.asc())
    ).all()
    return list(rows)


def render_allowlist_file(hostnames: list[str]) -> str:
    body = render_allowlist(hostnames)
    # ASCII-only comment: nginx map includes can mis-parse UTF-8 punctuation and
    # drop later host entries (manifested as HTTP 444 / browser error -337).
    return "# Managed by ApplyXAI - do not edit by hand\n" + (body or "")


def custom_vhost_block(hostname: str) -> str:
    """HTTP-01 + HTTPS server for one custom hostname (Let's Encrypt files)."""
    live = f"/etc/letsencrypt/live/{hostname}"
    return f"""# Managed by ApplyXAI for {hostname}
server {{
    listen 80;
    listen [::]:80;
    server_name {hostname};

    location /.well-known/acme-challenge/ {{
        root /var/www/certbot;
    }}

    location / {{
        return 301 https://$host$request_uri;
    }}
}}

server {{
    listen 443 ssl;
    listen [::]:443 ssl;
    http2 on;
    server_name {hostname};

    ssl_certificate {live}/fullchain.pem;
    ssl_certificate_key {live}/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;

    location /api/ {{
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
    }}

    location / {{
        root /home/ubuntu/applyxai/frontend/dist;
        try_files $uri $uri/ /index.html;
    }}
}}
"""


def write_allowlist(hostnames: list[str], path: str | None = None) -> str:
    target = Path(path or settings.EDGE_ALLOWLIST_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = render_allowlist_file(hostnames)
    _atomic_write(target, text)
    missing = [h for h in hostnames if h not in text]
    if missing:
        raise OSError(f"allowlist write missing hosts: {', '.join(missing)}")
    return str(target)


def acme_http_vhost_block(hostname: str) -> str:
    """HTTP-only server so certbot webroot can answer ACME before the domain is active."""
    return f"""# Managed by ApplyXAI ACME bootstrap for {hostname}
server {{
    listen 80;
    listen [::]:80;
    server_name {hostname};

    location /.well-known/acme-challenge/ {{
        root /var/www/certbot;
    }}

    location / {{
        return 301 https://$host$request_uri;
    }}
}}
"""


def ensure_acme_http_vhost(hostname: str) -> dict:
    """Install a temporary HTTP vhost for HTTP-01 and reload nginx."""
    host = (hostname or "").strip().lower().rstrip(".")
    if not host:
        return {"ok": False, "message": "empty hostname"}
    root = Path(settings.EDGE_CUSTOM_VHOST_DIR)
    try:
        root.mkdir(parents=True, exist_ok=True)
        path = root / f"{host}.conf"
        # Prefer full HTTPS block when LE files already exist; otherwise HTTP ACME only.
        live = Path("/etc/letsencrypt/live") / host / "fullchain.pem"
        text = custom_vhost_block(host) if live.is_file() else acme_http_vhost_block(host)
        _atomic_write(path, text)
    except OSError as exc:
        log.warning("acme_vhost_write_failed", extra={"hostname": host, "error": str(exc)})
        return {"ok": False, "message": str(exc)}
    reload = reload_nginx()
    return {"ok": bool(reload.get("reloaded")), "path": str(path), "reload": reload}


def write_custom_vhosts(db: Session, directory: str | None = None) -> list[str]:
    """Write one nginx file per active custom domain. Platform hosts use the wildcard server."""
    root = Path(directory or settings.EDGE_CUSTOM_VHOST_DIR)
    root.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    rows = db.scalars(
        select(InstituteDomain).where(
            InstituteDomain.is_active.is_(True),
            InstituteDomain.removed_at.is_(None),
            InstituteDomain.suspended_at.is_(None),
            InstituteDomain.released_at.is_(None),
            InstituteDomain.domain_type.in_((DomainType.CUSTOM_APEX, DomainType.CUSTOM_SUBDOMAIN)),
        )
    ).all()
    wanted = {row.hostname for row in rows}
    for path in root.glob("*.conf"):
        if path.stem not in wanted:
            try:
                path.unlink()
            except OSError:
                pass
    for row in rows:
        path = root / f"{row.hostname}.conf"
        _atomic_write(path, custom_vhost_block(row.hostname))
        written.append(str(path))
    return written


def reload_nginx() -> dict:
    cmd = (settings.EDGE_NGINX_RELOAD_CMD or "").strip()
    if not cmd:
        return {"reloaded": False, "message": "EDGE_NGINX_RELOAD_CMD is empty."}
    last: dict = {"reloaded": False, "message": "nginx reload failed"}
    for attempt in range(2):
        try:
            completed = subprocess.run(
                cmd, shell=True, check=False, capture_output=True, text=True, timeout=60,
            )
        except Exception as exc:
            log.exception("nginx_reload_failed", extra={"attempt": attempt + 1})
            last = {"reloaded": False, "message": str(exc)}
            time.sleep(0.4)
            continue
        ok = completed.returncode == 0
        message = (completed.stdout or completed.stderr or "").strip()[:500]
        last = {
            "reloaded": ok,
            "message": message or ("ok" if ok else "nginx reload failed"),
            "code": completed.returncode,
            "attempt": attempt + 1,
        }
        if ok:
            return last
        log.error(
            "nginx_reload_nonzero",
            extra={"code": completed.returncode, "out": message, "attempt": attempt + 1},
        )
        time.sleep(0.4)
    return last


def sync_edge(db: Session, *, reload: bool = True) -> dict:
    """Rewrite allowlist (+ custom vhosts when directory is writable) and optionally reload nginx."""
    hosts = active_hostnames(db)
    with _file_lock(_LOCK_PATH):
        allow_path = write_allowlist(hosts)
        custom: list[str] = []
        try:
            custom = write_custom_vhosts(db)
        except OSError as exc:
            log.warning("custom_vhost_write_skipped", extra={"error": str(exc)})
        result: dict = {
            "ok": True,
            "hosts": hosts,
            "allowlist_path": allow_path,
            "custom_vhosts": custom,
            "reload": {"reloaded": False, "message": "skipped"},
        }
        should_reload = (
            reload
            and os.environ.get("APPLYXAI_SKIP_NGINX_RELOAD", "").strip() not in {"1", "true", "yes"}
        )
        if should_reload:
            result["reload"] = reload_nginx()
            if not result["reload"].get("reloaded"):
                result["ok"] = False
                log.error(
                    "edge_sync_reload_failed",
                    extra={
                        "host_count": len(hosts),
                        "reload_detail": result["reload"].get("message"),
                    },
                )
        return result


def sync_edge_best_effort(db: Session, *, reason: str = "") -> dict:
    """Sync allowlist without raising. Used after registration/activate so DB commits still succeed."""
    try:
        result = sync_edge(db, reload=True)
        if not result.get("ok"):
            log.error("edge_sync_not_ok", extra={"reason": reason, "reload": result.get("reload")})
        return result
    except Exception as exc:
        log.exception("edge_sync_best_effort_failed", extra={"reason": reason})
        return {"ok": False, "hosts": [], "error": str(exc)}


def _atomic_write(target: Path, text: str) -> None:
    """Write ``text`` to ``target``. Prefer same-dir replace; fall back if the parent is not writable."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent),
        )
    except OSError:
        # Root-owned nginx snippet dirs: app can overwrite the file but cannot create siblings.
        target.write_text(text, encoding="utf-8", newline="\n")
        return
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _file_lock(lock_path: Path):
    """Exclusive lock across uvicorn workers. No-op lock on platforms without fcntl."""
    try:
        import fcntl
    except ImportError:
        return _NullLock()

    class _FcntlLock:
        def __enter__(self):
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = open(lock_path, "a+", encoding="utf-8")
            fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX)
            return self

        def __exit__(self, *exc):
            try:
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
            finally:
                self._fh.close()

    return _FcntlLock()


class _NullLock:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False
