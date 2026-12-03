"""Outbound feed fetch that checks the destination address before connecting.

The connector receives an IP that already passed the public-address checks. It does not
resolve the hostname again.
"""

from __future__ import annotations

import ipaddress
import socket
import ssl
import time
from urllib.parse import urljoin, urlparse


class SourceFailure(Exception):
    def __init__(self, category: str, message: str = ""):
        super().__init__(message or category)
        self.category = category

ALLOWED_PORTS = frozenset({80, 443})
MAX_BYTES = 1_000_000
MAX_REDIRECTS = 2
CONNECT_TIMEOUT = 5.0
READ_TIMEOUT = 8.0
TOTAL_TIMEOUT = 15.0
USER_AGENT = "ApplyXAI-Discovery/1.0"
METADATA_HOSTS = frozenset({"metadata.google.internal", "localhost"})
EXTRA_NETWORKS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("2001:db8::/32"),
    ipaddress.ip_network("fd00:ec2::/32"),
)


def _failure(category: str, message: str) -> SourceFailure:
    return SourceFailure(category, message)


def address_forbidden(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if (
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
        or ip.is_reserved or ip.is_unspecified
    ):
        return True
    return any(ip in network for network in EXTRA_NETWORKS)


def inspect_url(url: str) -> tuple[str, str, int, str]:
    parsed = urlparse((url or "").strip())
    if parsed.username or parsed.password:
        raise _failure("invalid_response", "credentials in url are not allowed")
    if parsed.scheme not in {"http", "https"}:
        raise _failure("invalid_response", "only http and https are allowed")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or host in METADATA_HOSTS or host.endswith(".localhost"):
        raise _failure("unsupported", "destination host is not allowed")
    if host.replace(".", "").isdigit() and not _is_ip(host):
        raise _failure("unsupported", "numeric host is not allowed")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port not in ALLOWED_PORTS:
        raise _failure("unsupported", "destination port is not allowed")
    if _is_ip(host) and address_forbidden(host):
        raise _failure("unsupported", "destination address is not public")
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"
    return parsed.scheme, host, port, path


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def resolve_addresses(host: str, resolver=None) -> list[str]:
    if _is_ip(host):
        return [host]
    if resolver is not None:
        found = [str(item) for item in resolver(host)]
    else:
        try:
            infos = socket.getaddrinfo(host, None)
        except socket.gaierror as exc:
            raise _failure("source_unavailable", "destination did not resolve") from exc
        found = []
        for info in infos:
            address = info[4][0]
            if address not in found:
                found.append(address)
    if not found:
        raise _failure("source_unavailable", "destination did not resolve")
    for address in found:
        if address_forbidden(address) or not _is_ip(address):
            raise _failure("unsupported", "destination address is not public")
    return found


def _default_open(scheme: str, ip: str, port: int, host: str, path: str, timeout: float):
    sock = socket.create_connection((ip, port), timeout=min(CONNECT_TIMEOUT, timeout))
    try:
        sock.settimeout(min(READ_TIMEOUT, timeout))
        if scheme == "https":
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        import http.client
        conn = http.client.HTTPConnection(ip, port, timeout=timeout)
        conn.sock = sock
        conn.request("GET", path, headers={"Host": host, "User-Agent": USER_AGENT, "Accept": "application/xml, text/xml, */*"})
        response = conn.getresponse()
        status = response.status
        headers = {key.lower(): value for key, value in response.getheaders()}
        body = bytearray()
        while len(body) <= MAX_BYTES:
            block = response.read(65536)
            if not block:
                break
            body.extend(block)
        conn.close()
        return status, headers, bytes(body)
    except Exception:
        sock.close()
        raise


def fetch_text(url: str, *, resolver=None, opener=None, redirects: int = 0, started: float | None = None) -> str:
    """Fetch one URL. Redirects are followed only after the next destination is checked."""
    started = time.monotonic() if started is None else started
    if time.monotonic() - started > TOTAL_TIMEOUT:
        raise _failure("timeout", "source timed out")
    if redirects > MAX_REDIRECTS:
        raise _failure("invalid_response", "too many redirects")
    scheme, host, port, path = inspect_url(url)
    addresses = resolve_addresses(host, resolver)
    chosen = addresses[0]
    remaining = TOTAL_TIMEOUT - (time.monotonic() - started)
    if remaining <= 0:
        raise _failure("timeout", "source timed out")
    open_connection = opener or _default_open
    try:
        status, headers, body = open_connection(scheme, chosen, port, host, path, remaining)
    except SourceFailure:
        raise
    except TimeoutError as exc:
        raise _failure("timeout", "source timed out") from exc
    except Exception as exc:
        if "timed out" in str(exc).lower():
            raise _failure("timeout", "source timed out") from exc
        raise _failure("source_unavailable", "source unavailable") from exc
    if len(body) > MAX_BYTES:
        raise _failure("invalid_response", "response is too large")
    if status in {301, 302, 303, 307, 308}:
        location = headers.get("location") or ""
        if not location:
            raise _failure("invalid_response", "redirect is missing a location")
        return fetch_text(urljoin(url, location), resolver=resolver, opener=opener, redirects=redirects + 1, started=started)
    if status == 429:
        raise _failure("rate_limit", "source rate limited")
    if status in {401, 403}:
        raise _failure("authentication_failure", "source refused access")
    if status >= 500:
        raise _failure("source_unavailable", "source unavailable")
    if status != 200:
        raise _failure("invalid_response", "source returned an unexpected status")
    return body.decode("utf-8", errors="replace")
