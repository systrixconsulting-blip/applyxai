"""Capture the full job description (JD) from a job's own link and keep it on the job.

Listing pages only carry a title and a snippet. The link opens the real posting, so we read it there:
the posting's JSON-LD first, then its description block, then Firecrawl for pages that need a browser or a login
(Facebook posts, JavaScript-only boards). Nothing is submitted and no login is used.
"""

from __future__ import annotations

import html as html_lib
import json
import logging
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models import Job

logger = logging.getLogger("applyxai.jd_capture")

MIN_JD_CHARS = 200
MAX_JD_CHARS = 20_000
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_VOID = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "source", "track", "wbr"}
_SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "iframe", "button", "select"}
_BLOCK = {"p", "div", "li", "ul", "ol", "tr", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "br", "table"}
_JD_HINT = re.compile(r"(job[-_ ]?desc|jobdescription|job[-_ ]?details?|jd[-_]|description|posting|vacancy)", re.I)
_BLOCKED_PAGE = re.compile(
    r"(cf-browser-verification|just a moment\.\.\.|verify you are human|access denied|enable javascript|authwall|captcha)", re.I,
)


class _Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: dict[str, str], parent: "_Node | None") -> None:
        self.tag, self.attrs, self.children, self.parent = tag, attrs, [], parent


class _TreeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", {}, None)
        self._cur = self.root
        self.jsonld: list[str] = []
        self._in_jsonld = False

    def handle_starttag(self, tag, attrs):
        attr_map = {k: (v or "") for k, v in attrs}
        if tag == "script" and "ld+json" in attr_map.get("type", "").lower():
            self._in_jsonld = True
            self.jsonld.append("")
        if tag in _VOID:
            self._cur.children.append(_Node(tag, attr_map, self._cur))
            return
        node = _Node(tag, attr_map, self._cur)
        self._cur.children.append(node)
        self._cur = node

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_jsonld = False
        node = self._cur
        while node is not self.root and node.tag != tag:
            node = node.parent  # type: ignore[assignment]
        if node is not self.root and node.parent is not None:
            self._cur = node.parent

    def handle_data(self, data):
        if self._in_jsonld and self.jsonld:
            self.jsonld[-1] += data
        self._cur.children.append(data)  # type: ignore[arg-type]


def _node_text(node: _Node) -> str:
    out: list[str] = []

    def walk(item) -> None:
        if isinstance(item, str):
            out.append(item)
            return
        if item.tag in _SKIP:
            return
        if item.tag == "li":
            out.append("\n• ")
        elif item.tag in _BLOCK:
            out.append("\n")
        for child in item.children:
            walk(child)
        if item.tag in _BLOCK:
            out.append("\n")

    walk(node)
    return _tidy("".join(out))


def _tidy(text: str) -> str:
    text = html_lib.unescape(text).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    cleaned: list[str] = []
    for line in lines:
        if line or (cleaned and cleaned[-1]):
            cleaned.append(line)
    return "\n".join(cleaned).strip()


def _html_fragment_to_text(fragment: str) -> str:
    parser = _TreeParser()
    try:
        parser.feed(fragment)
        parser.close()
    except Exception:
        return _tidy(re.sub(r"<[^>]+>", " ", fragment))
    return _node_text(parser.root)


def _jsonld_description(parser: _TreeParser) -> str:
    best = ""
    stack: list = []
    for raw in parser.jsonld:
        try:
            stack.append(json.loads(raw.strip()))
        except Exception:
            continue
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, dict):
            kind = item.get("@type")
            kinds = kind if isinstance(kind, list) else [kind]
            if any(str(k).lower() == "jobposting" for k in kinds):
                text = _html_fragment_to_text(str(item.get("description") or ""))
                if len(text) > len(best):
                    best = text
            stack.extend(v for v in item.values() if isinstance(v, (list, dict)))
    return best


def _hinted_blocks(root: _Node) -> list[_Node]:
    found: list[_Node] = []

    def walk(node: _Node) -> None:
        for child in node.children:
            if isinstance(child, str):
                continue
            if child.tag in _SKIP:
                continue
            marker = f"{child.attrs.get('id', '')} {child.attrs.get('class', '')} {child.attrs.get('itemprop', '')}"
            if child.tag in {"div", "section", "article", "main", "span"} and _JD_HINT.search(marker):
                found.append(child)
            walk(child)

    walk(root)
    return found


def extract_jd_text(html: str) -> str:
    """The posting's description text from a job page, or "" when none can be found."""
    parser = _TreeParser()
    try:
        parser.feed(html or "")
        parser.close()
    except Exception:
        return ""
    structured = _jsonld_description(parser)
    if len(structured) >= MIN_JD_CHARS:
        return structured[:MAX_JD_CHARS]
    candidates = [_node_text(block) for block in _hinted_blocks(parser.root)]
    # Prefer a mid-sized block: the biggest hinted block is often the whole page wrapper.
    candidates = [c for c in candidates if MIN_JD_CHARS <= len(c) <= MAX_JD_CHARS]
    if candidates:
        substantial = [c for c in candidates if len(c) >= 400]
        return (min(substantial, key=len) if substantial else max(candidates, key=len))[:MAX_JD_CHARS]
    for tag in ("article", "main"):
        for block in _find_all(parser.root, tag):
            text = _node_text(block)
            if MIN_JD_CHARS <= len(text) <= MAX_JD_CHARS:
                return text
    return structured[:MAX_JD_CHARS]


def _find_all(root: _Node, tag: str) -> list[_Node]:
    found: list[_Node] = []
    stack = [root]
    while stack:
        node = stack.pop()
        for child in node.children:
            if isinstance(child, str):
                continue
            if child.tag == tag:
                found.append(child)
            stack.append(child)
    return found


def _is_facebook(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host == "facebook.com" or host.endswith(".facebook.com")


def _fetch_html(url: str, timeout_sec: float = 12.0) -> str:
    from backend.app.services.outreach.url_safety import assert_url_safe_for_fetch

    assert_url_safe_for_fetch(url)
    req = urllib.request.Request(
        url, headers={"User-Agent": _USER_AGENT, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-IN,en;q=0.9"},
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        return resp.read(2_000_000).decode("utf-8", errors="ignore")


def _firecrawl_text(db: Session, url: str) -> str:
    from backend.app.services import firecrawl_client

    outcome = firecrawl_client.scrape_url_with_outcome(url, db=db)
    if not outcome.ok:
        raise AppError(outcome.error_code or "FIRECRAWL_ERROR", outcome.error_message or "Page scrape failed.", 502)
    markdown = str((outcome.data or {}).get("markdown") or "")
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", markdown)          # drop images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)          # keep link text only
    text = re.sub(r"[*_#>`]+", "", text)
    return _tidy(text)[:MAX_JD_CHARS]


def capture(db: Session, job: Job, *, force: bool = False) -> dict:
    """Read the JD from the job's link and store it on the job. Never raises for a page that cannot be read."""
    url = (job.job_url or job.application_url or "").strip()
    if not url.startswith(("http://", "https://")):
        return _record(job, "failed", "", "This job has no link to read.")
    if not force and job.jd_status == "captured" and job.jd_captured_at is not None:
        return view(job)

    text, source, reason = "", "", ""
    if not _is_facebook(url):
        try:
            html = _fetch_html(url)
            if _BLOCKED_PAGE.search(html[:6000]) and len(extract_jd_text(html)) < MIN_JD_CHARS:
                reason = "The site blocked a direct read."
            else:
                text, source = extract_jd_text(html), "link"
        except AppError as exc:
            reason = exc.message
        except Exception as exc:
            reason = str(exc)[:160] or "The page could not be opened."
    if len(text) < MIN_JD_CHARS:
        try:
            text, source = _firecrawl_text(db, url), "firecrawl"
        except AppError as exc:
            reason = reason or exc.message
        except Exception as exc:
            reason = reason or str(exc)[:160]
    if len(text) < MIN_JD_CHARS:
        return _record(job, "failed", "", reason or "No job description could be found on that page.")
    # Keep the longer text: a listing snippet never replaces a fuller JD, and a captured JD never shrinks.
    if len(text) >= len(job.description or "") or job.jd_status != "captured":
        job.description = text
    return _record(job, "captured", source, "")


def _record(job: Job, status: str, source: str, error: str) -> dict:
    job.jd_status = status
    job.jd_source = source
    job.jd_error = error[:255]
    job.jd_captured_at = datetime.now(timezone.utc)
    return view(job)


def view(job: Job | None) -> dict:
    """What the review page shows: the stored description plus where it came from."""
    if job is None:
        return {"text": "", "url": "", "status": "", "source": "", "captured_at": None, "error": ""}
    status = job.jd_status or ("listing" if (job.description or "").strip() else "")
    return {
        "text": job.description or "",
        "url": job.job_url or "",
        "status": status,
        "source": job.jd_source or ("listing" if status == "listing" else ""),
        "captured_at": job.jd_captured_at,
        "error": job.jd_error or "",
    }
