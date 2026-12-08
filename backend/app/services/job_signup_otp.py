"""Extract email OTPs / verify links from mailbox messages. Codes are never persisted."""

from __future__ import annotations

import re
from typing import Iterable

_CODE = re.compile(
    r"(?:(?:otp|code|passcode|verification|verify)[^\d]{0,24}|^|\s)(\d{4,8})(?:\s|$|[^\d])",
    re.I | re.M,
)
_LINK = re.compile(
    r"https?://[^\s\"'<>]+(?:verify|confirm|activate|token|otp)[^\s\"'<>]*",
    re.I,
)

# Rough sender/subject hints per board (matched case-insensitively).
SITE_MAIL_HINTS: dict[str, tuple[str, ...]] = {
    "naukri": ("naukri", "infoedge", "otp"),
    "indeed-india": ("indeed",),
    "foundit": ("foundit", "monster"),
    "shine": ("shine.com", "shine"),
    "timesjobs": ("timesjobs", "times jobs"),
    "internshala": ("internshala",),
    "unstop": ("unstop",),
    "instahyre": ("instahyre",),
    "cutshort": ("cutshort",),
    "wellfound": ("wellfound", "angelist", "angellist"),
    "linkedin": ("linkedin",),
}


def hints_for(site_key: str) -> tuple[str, ...]:
    return SITE_MAIL_HINTS.get(site_key, (site_key.replace("-", " "),))


def message_matches_site(*, site_key: str, subject: str, from_email: str, from_name: str, body: str) -> bool:
    blob = f"{subject} {from_email} {from_name} {body[:800]}".lower()
    return any(h.lower() in blob for h in hints_for(site_key))


def extract_otp(text: str) -> str:
    """Return the most likely OTP code from email text, or empty string."""
    if not text:
        return ""
    # Prefer lines that mention OTP/verification near the digits.
    preferred = re.findall(
        r"(?:otp|one[- ]time|verification|security|passcode)[^\d]{0,40}(\d{4,8})",
        text,
        flags=re.I,
    )
    if preferred:
        return preferred[-1]
    matches = _CODE.findall(text)
    if not matches:
        return ""
    # Prefer 6-digit codes (most common for boards).
    six = [m for m in matches if len(m) == 6]
    return (six[-1] if six else matches[-1])


def extract_verify_link(text: str) -> str:
    if not text:
        return ""
    found = _LINK.findall(text)
    return found[0][:1024] if found else ""


def pick_otp_from_messages(site_key: str, messages: Iterable[dict]) -> str:
    """Scan newest-first mailbox summaries/details; return first matching OTP (never store)."""
    for msg in messages:
        subject = str(msg.get("subject") or "")
        body = str(msg.get("body_text") or msg.get("body") or msg.get("snippet") or "")
        from_info = msg.get("from") or {}
        if isinstance(from_info, dict):
            from_email = str(from_info.get("email") or "")
            from_name = str(from_info.get("name") or "")
        else:
            from_email, from_name = "", ""
        if not message_matches_site(
            site_key=site_key, subject=subject, from_email=from_email, from_name=from_name, body=body,
        ):
            continue
        code = extract_otp(f"{subject}\n{body}")
        if code:
            return code
    return ""
