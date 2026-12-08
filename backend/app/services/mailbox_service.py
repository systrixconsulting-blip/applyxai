"""Read-only view of a candidate's dedicated Gmail (IMAP), for the agent's mailbox screen.

The app password is decrypted only inside this module, used for one short IMAP session and never returned.
Messages are opened with BODY.PEEK so reading never marks them as read in the candidate's account.
"""

from __future__ import annotations

import html
import imaplib
import re
import uuid
from email import message_from_bytes, policy
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime

from backend.app.core.errors import AppError
from backend.app.services import gmail_vault_service

IMAP_HOST = "imap.gmail.com"
PAGE_SIZE = 25
MAX_BODY_CHARS = 60000
# Folder key -> (IMAP special-use flag, fallback names).
FOLDERS: dict[str, tuple[str, tuple[str, ...]]] = {
    "inbox": ("", ("INBOX",)),
    "sent": ("\\Sent", ("[Gmail]/Sent Mail", "[Google Mail]/Sent Mail")),
    "spam": ("\\Junk", ("[Gmail]/Spam", "[Google Mail]/Spam")),
}
_LIST_LINE = re.compile(r'\((?P<flags>[^)]*)\)\s+(?:"(?P<delim>[^"]*)"|NIL)\s+(?P<name>.+)$')


def _connect(address: str, password: str) -> imaplib.IMAP4_SSL:
    """Open an authenticated IMAP session. Tests replace this."""
    client = imaplib.IMAP4_SSL(IMAP_HOST, 993, timeout=20)
    client.login(address, password)
    return client


def _decode(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value))).strip()
    except Exception:  # noqa: BLE001 - a malformed header must not break the list
        return str(value).strip()


def _address(value: str | None) -> dict:
    name, addr = parseaddr(_decode(value))
    return {"name": name, "email": addr}


def _date(value: str | None) -> str | None:
    try:
        return parsedate_to_datetime(value).isoformat() if value else None
    except (TypeError, ValueError):
        return None


def _strip_html(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", markup)
    text = html.unescape(re.sub(r"<[^>]+>", " ", markup))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n\s*\n+", "\n\n", text).strip()


def _session(db, candidate_id: uuid.UUID):
    status = gmail_vault_service.status(db, candidate_id)
    if not status["configured"]:
        raise AppError("MAILBOX_NOT_CONFIGURED", "This candidate has no dedicated Gmail yet.", 409)
    password = gmail_vault_service.app_password_for_worker(db, candidate_id)
    if password.startswith("revoked"):
        raise AppError("MAILBOX_REVOKED", "This Gmail was handed over to the candidate, so it can no longer be read here.", 409)
    try:
        return _connect(status["address"], password), status["address"]
    except imaplib.IMAP4.error as exc:
        raise AppError("MAILBOX_AUTH_FAILED", "Gmail rejected the stored app password. Store a new one to reconnect.", 502) from exc
    except OSError as exc:
        raise AppError("MAILBOX_UNAVAILABLE", "Could not reach Gmail right now. Try again in a moment.", 502) from exc
    finally:
        password = ""  # noqa: F841


def _resolve_folder(client, key: str) -> str:
    if key not in FOLDERS:
        raise AppError("VALIDATION_ERROR", "Unknown folder.", 422)
    flag, fallbacks = FOLDERS[key]
    if not flag:
        return fallbacks[0]
    typ, lines = client.list()
    names: list[str] = []
    for raw in lines or []:
        line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
        match = _LIST_LINE.match(line)
        if not match:
            continue
        name = match.group("name").strip().strip('"')
        names.append(name)
        if flag.lower() in match.group("flags").lower().split():
            return name
    return next((name for name in fallbacks if name in names), fallbacks[0])


def _select(client, folder_name: str) -> int:
    typ, data = client.select(f'"{folder_name}"', readonly=True)
    if typ != "OK":
        raise AppError("MAILBOX_UNAVAILABLE", "That folder is not available in this Gmail account.", 502)
    try:
        return int(data[0])
    except (TypeError, ValueError, IndexError):
        return 0


def _safe_query(q: str) -> str:
    return re.sub(r'["\\\r\n]', " ", q or "").strip()[:100]


def _meta(blob: bytes) -> tuple[str, bool]:
    text = blob.decode("utf-8", "replace")
    uid = re.search(r"UID (\d+)", text)
    flags = re.search(r"FLAGS \(([^)]*)\)", text)
    return (uid.group(1) if uid else ""), ("\\Seen" not in (flags.group(1) if flags else ""))


def list_messages(db, candidate_id: uuid.UUID, *, folder: str = "inbox", q: str = "", page: int = 1) -> dict:
    client, address = _session(db, candidate_id)
    try:
        name = _resolve_folder(client, folder)
        total_in_folder = _select(client, name)
        query = _safe_query(q)
        if query:
            typ, data = client.uid("SEARCH", "X-GM-RAW", f'"{query}"')
        else:
            typ, data = client.uid("SEARCH", None, "ALL")
        uids = [u for u in (data[0] or b"").split() if u.isdigit()] if typ == "OK" and data else []
        uids.sort(key=int, reverse=True)
        page = max(1, page)
        window = uids[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
        items: list[dict] = []
        if window:
            typ, data = client.uid(
                "FETCH", b",".join(window).decode(), "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])",
            )
            by_uid: dict[str, dict] = {}
            for part in data or []:
                if not isinstance(part, tuple):
                    continue
                uid, unread = _meta(part[0])
                headers = message_from_bytes(part[1], policy=policy.compat32)
                by_uid[uid] = {
                    "uid": uid, "unread": unread, "subject": _decode(headers.get("Subject")) or "(no subject)",
                    "from": _address(headers.get("From")), "to": _decode(headers.get("To")),
                    "date": _date(headers.get("Date")),
                }
            items = [by_uid[u.decode()] for u in window if u.decode() in by_uid]
        return {
            "account": address, "folder": folder, "q": query, "page": page, "page_size": PAGE_SIZE,
            "total": len(uids), "folder_total": total_in_folder, "items": items,
        }
    except imaplib.IMAP4.error as exc:
        raise AppError("MAILBOX_UNAVAILABLE", f"Gmail could not list this folder: {str(exc)[:120]}", 502) from exc
    finally:
        try:
            client.logout()
        except Exception:  # noqa: BLE001
            pass


def get_message(db, candidate_id: uuid.UUID, uid: str, *, folder: str = "inbox") -> dict:
    if not uid.isdigit():
        raise AppError("VALIDATION_ERROR", "Invalid message id.", 422)
    client, address = _session(db, candidate_id)
    try:
        _select(client, _resolve_folder(client, folder))
        typ, data = client.uid("FETCH", uid, "(FLAGS BODY.PEEK[])")
        parts = [p for p in (data or []) if isinstance(p, tuple)]
        if typ != "OK" or not parts:
            raise AppError("NOT_FOUND", "That message no longer exists.", 404)
        _, unread = _meta(parts[0][0])
        msg = message_from_bytes(parts[0][1], policy=policy.default)
        body = msg.get_body(preferencelist=("plain", "html"))
        text = ""
        if body is not None:
            content = body.get_content()
            text = _strip_html(content) if body.get_content_type() == "text/html" else content
        attachments = [
            {"name": part.get_filename() or "attachment", "type": part.get_content_type(), "size": len(part.get_payload(decode=True) or b"")}
            for part in msg.iter_attachments()
        ]
        return {
            "uid": uid, "account": address, "folder": folder, "unread": unread,
            "subject": _decode(msg.get("Subject")) or "(no subject)",
            "from": _address(msg.get("From")), "to": _decode(msg.get("To")), "cc": _decode(msg.get("Cc")),
            "date": _date(msg.get("Date")), "body": text[:MAX_BODY_CHARS], "truncated": len(text) > MAX_BODY_CHARS,
            "attachments": attachments,
        }
    except imaplib.IMAP4.error as exc:
        raise AppError("MAILBOX_UNAVAILABLE", f"Gmail could not open this message: {str(exc)[:120]}", 502) from exc
    finally:
        try:
            client.logout()
        except Exception:  # noqa: BLE001
            pass
