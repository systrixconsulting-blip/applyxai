"""Institute self-service domain go-live: TXT verify → DNS routing → TLS → activate → edge sync."""

from __future__ import annotations

import logging
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models import (
    DomainRoutingStatus,
    DomainSslStatus,
    DomainType,
    DomainVerificationStatus,
    Institute,
    User,
)
from backend.app.services import domain_service, edge_allowlist_service, edge_service
from backend.app.services.domain_dns import TxtResolver, get_txt_resolver
from backend.app.services.edge_dns import MATCHES_EDGE, DnsLookup, get_dns_lookup
from backend.app.services.edge_tls import CertificateObservation, covers

log = logging.getLogger("applyxai.domain_golive")


def edge_public_info() -> dict:
    """Safe values for institute DNS instructions (no secrets)."""
    return {
        "edge_ipv4": (settings.EDGE_IPV4 or "").strip(),
        "edge_ipv6": (settings.EDGE_IPV6 or "").strip(),
        "platform_zone": settings.PLATFORM_ZONE,
        "wildcard_edge_ready": bool(getattr(settings, "WILDCARD_EDGE_READY", False)),
        "cname_target": settings.PLATFORM_ZONE,
    }


def list_institute_domains(db: Session, institute: Institute) -> list[dict]:
    from backend.app.core.pagination import PageParams

    page = domain_service.list_domains(db, institute.id, PageParams(page=1, page_size=100))
    return page.get("items") or page.get("data") or []


def go_live(
    db: Session,
    user: User,
    institute: Institute,
    domain_id: uuid.UUID,
    *,
    resolver: TxtResolver | None = None,
    lookup: DnsLookup | None = None,
) -> dict:
    """Run verify → DNS → TLS → activate for one institute domain owned by this campus."""
    resolver = resolver or get_txt_resolver()
    lookup = lookup or get_dns_lookup()
    domain = domain_service._domain(db, institute.id, domain_id)  # noqa: SLF001 — shared lifecycle
    steps: list[dict] = []

    challenge_out: dict | None = None
    # 1) Ownership (custom domains only)
    if domain.domain_type != DomainType.PLATFORM_SUBDOMAIN:
        if domain.verification_status != DomainVerificationStatus.VERIFIED:
            # Issue a challenge only when none is pending. Rotating on every Go live
            # would invalidate the TXT the institute already published.
            pending = domain_service._pending(db, domain.id)  # noqa: SLF001
            now = datetime.now(timezone.utc)
            has_live = any(row.expires_at > now for row in pending)
            if not has_live:
                challenge_out = domain_service.create_challenge(db, user, institute.id, domain.id)
            try:
                domain_service.verify_domain(db, user, institute.id, domain.id, resolver)
                steps.append({"step": "verify", "ok": True, "detail": "TXT ownership verified"})
                challenge_out = None
            except AppError as exc:
                if exc.code in {"CHALLENGE_EXPIRED", "CHALLENGE_REVOKED", "CHALLENGE_CONSUMED", "CHALLENGE_NOT_FOUND"}:
                    challenge_out = domain_service.create_challenge(db, user, institute.id, domain.id)
                elif challenge_out is None and not has_live:
                    challenge_out = domain_service.create_challenge(db, user, institute.id, domain.id)
                steps.append({
                    "step": "verify",
                    "ok": False,
                    "detail": exc.message,
                    "code": exc.code,
                    "challenge": challenge_out,
                })
                return _result(domain_service.public_domain(domain), steps, live=False, challenge=challenge_out)
        else:
            steps.append({"step": "verify", "ok": True, "detail": "Already verified"})
    else:
        steps.append({"step": "verify", "ok": True, "detail": "Platform subdomain — TXT not required"})

    # 2) DNS routing
    if domain.domain_type == DomainType.PLATFORM_SUBDOMAIN and getattr(settings, "WILDCARD_EDGE_READY", False):
        domain.routing_status = DomainRoutingStatus.READY
        db.flush()
        steps.append({"step": "dns", "ok": True, "detail": "Platform wildcard edge ready"})
    else:
        try:
            dns_body = edge_service.observe_dns(db, user, institute.id, domain.id, lookup, settings)
            ok_dns = bool(dns_body.get("points_at_edge")) or dns_body.get("outcome") == MATCHES_EDGE
            steps.append({
                "step": "dns",
                "ok": ok_dns,
                "detail": dns_body.get("message") or dns_body.get("outcome") or "",
                "outcome": dns_body.get("outcome"),
            })
            if not ok_dns:
                return _result(domain_service.public_domain(domain), steps, live=False)
        except AppError as exc:
            steps.append({"step": "dns", "ok": False, "detail": exc.message, "code": exc.code})
            return _result(domain_service.public_domain(domain), steps, live=False)

    db.refresh(domain)

    # 3) TLS
    try:
        tls = _ensure_tls(db, user, institute, domain)
        steps.append(tls)
        if not tls.get("ok"):
            return _result(domain_service.public_domain(domain), steps, live=False)
    except AppError as exc:
        steps.append({"step": "tls", "ok": False, "detail": exc.message, "code": exc.code})
        return _result(domain_service.public_domain(domain), steps, live=False)

    db.refresh(domain)

    # 4) Activate
    if not domain.is_active:
        try:
            domain_service.activate_domain(db, user, institute.id, domain.id)
            steps.append({"step": "activate", "ok": True, "detail": "Domain is serving"})
        except AppError as exc:
            steps.append({"step": "activate", "ok": False, "detail": exc.message, "code": exc.code})
            return _result(domain_service.public_domain(domain), steps, live=False)
    else:
        steps.append({"step": "activate", "ok": True, "detail": "Already active"})

    # 5) Edge sync (must reload nginx or the host keeps failing closed at the edge)
    try:
        sync = edge_allowlist_service.sync_edge(db, reload=True)
        sync_ok = bool(sync.get("ok", True))
        steps.append({
            "step": "edge_sync",
            "ok": sync_ok,
            "detail": "Allowlist updated" if sync_ok else "Allowlist write/reload failed",
            "sync": sync,
        })
    except Exception as exc:
        log.exception("edge_sync_failed")
        steps.append({"step": "edge_sync", "ok": False, "detail": str(exc)})

    db.refresh(domain)
    return _result(domain_service.public_domain(domain), steps, live=bool(domain.is_active))


def ensure_challenge(db: Session, user: User, institute: Institute, domain_id: uuid.UUID) -> dict:
    """Issue (or re-issue) the ownership TXT challenge for a custom domain."""
    return domain_service.create_challenge(db, user, institute.id, domain_id)


def _ensure_tls(db: Session, user: User, institute: Institute, domain) -> dict:
    if domain.ssl_status == DomainSslStatus.ACTIVE:
        return {"step": "tls", "ok": True, "detail": "TLS already active"}

    if domain.domain_type == DomainType.PLATFORM_SUBDOMAIN and getattr(settings, "WILDCARD_EDGE_READY", False):
        domain.ssl_status = DomainSslStatus.ACTIVE
        db.flush()
        return {"step": "tls", "ok": True, "detail": "Wildcard certificate covers platform subdomain"}

    if settings.APP_ENV != "production" and domain.domain_type == DomainType.PLATFORM_SUBDOMAIN:
        domain.ssl_status = DomainSslStatus.NOT_REQUIRED
        db.flush()
        return {"step": "tls", "ok": True, "detail": "Non-production platform subdomain"}

    # Custom domain: try certbot HTTP-01 when enabled
    if getattr(settings, "EDGE_CERTBOT_ENABLED", False):
        issued = _run_certbot_http01(domain.hostname)
        if issued.get("ok"):
            observation = _observe_letsencrypt(domain.hostname)
            if observation is not None:
                edge_service.record_certificate(db, user, institute.id, domain.id, observation)
                db.refresh(domain)
                if domain.ssl_status == DomainSslStatus.ACTIVE:
                    return {"step": "tls", "ok": True, "detail": "Certificate issued and observed"}
            return {"step": "tls", "ok": False, "detail": issued.get("detail") or "Certificate issued but not observed"}
        return {"step": "tls", "ok": False, "detail": issued.get("detail") or "certbot failed", "code": "CERTBOT_FAILED"}

    # Observe existing LE files if present (ops may have issued manually)
    observation = _observe_letsencrypt(domain.hostname)
    if observation is not None and covers(domain.hostname, observation.hostnames):
        edge_service.record_certificate(db, user, institute.id, domain.id, observation)
        db.refresh(domain)
        if domain.ssl_status == DomainSslStatus.ACTIVE:
            return {"step": "tls", "ok": True, "detail": "Existing certificate observed"}

    return {
        "step": "tls",
        "ok": False,
        "detail": "TLS is not ready. Enable EDGE_CERTBOT_ENABLED or install a certificate for this hostname.",
        "code": "SSL_NOT_READY",
    }


def _run_certbot_http01(hostname: str) -> dict:
    bin_path = (settings.EDGE_CERTBOT_BIN or "certbot").strip()
    email = (getattr(settings, "CERTBOT_EMAIL", None) or settings.SMTP_FROM or "ops@applyxai.com")
    if isinstance(email, str) is False:
        email = "ops@applyxai.com"
    # Custom vhosts are normally written only after activate. Bootstrap an HTTP
    # ACME server first so webroot HTTP-01 can succeed during go-live.
    try:
        boot = edge_allowlist_service.ensure_acme_http_vhost(hostname)
        if not boot.get("ok"):
            log.warning("acme_http_bootstrap_failed", extra={"hostname": hostname, "detail": boot})
    except Exception:
        log.exception("acme_http_bootstrap_exception", extra={"hostname": hostname})
    Path("/var/www/certbot").mkdir(parents=True, exist_ok=True)
    cmd = [
        bin_path, "certonly", "--non-interactive", "--agree-tos",
        "--webroot", "-w", "/var/www/certbot",
        "-d", hostname,
        "--email", str(email),
        "--keep-until-expiring",
    ]
    try:
        completed = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=180)
    except Exception as exc:
        return {"ok": False, "detail": str(exc)}
    out = ((completed.stdout or "") + "\n" + (completed.stderr or "")).strip()[:800]
    return {"ok": completed.returncode == 0, "detail": out or ("ok" if completed.returncode == 0 else "certbot failed")}


def _observe_letsencrypt(hostname: str) -> CertificateObservation | None:
    live = Path("/etc/letsencrypt/live") / hostname / "fullchain.pem"
    if not live.is_file():
        # Platform wildcard path
        if hostname.endswith(f".{settings.PLATFORM_ZONE}"):
            live = Path("/etc/letsencrypt/live/applyxai.com-wildcard/fullchain.pem")
        if not live.is_file():
            return None
    try:
        from cryptography import x509
        from cryptography.hazmat.backends import default_backend
        cert = x509.load_pem_x509_certificate(live.read_bytes(), default_backend())
        names: list[str] = []
        try:
            ext = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName)
            names.extend(ext.value.get_values_for_type(x509.DNSName))
        except Exception:
            pass
        cn = cert.subject.get_attributes_for_oid(x509.oid.NameOID.COMMON_NAME)
        if cn:
            names.append(cn[0].value)
        issuer = cert.issuer.rfc4514_string()[:64]
        return CertificateObservation(
            hostnames=tuple(dict.fromkeys(names)),
            issuer=issuer or "unknown",
            not_before=cert.not_valid_before_utc if hasattr(cert, "not_valid_before_utc") else cert.not_valid_before.replace(tzinfo=timezone.utc),
            not_after=cert.not_valid_after_utc if hasattr(cert, "not_valid_after_utc") else cert.not_valid_after.replace(tzinfo=timezone.utc),
            chain_valid=True,
            installed=True,
        )
    except Exception:
        log.exception("observe_letsencrypt_failed", extra={"hostname": hostname})
        return None


def _result(domain: dict, steps: list[dict], *, live: bool, challenge: dict | None = None) -> dict:
    body = {
        "live": live,
        "domain": domain,
        "steps": steps,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    if challenge:
        body["challenge"] = challenge
    return body
