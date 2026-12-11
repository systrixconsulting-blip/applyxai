"""Public-web company profiler: website crawl + Google SERP + public LinkedIn/Facebook.

No Firecrawl and no official search/social APIs. Google/social stages are best-effort;
website crawl is the source of truth.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse, urlunparse

import httpx

from automation.company_contacts import extract_published_contacts
from backend.app.services.outreach.url_safety import assert_url_safe_for_fetch, is_url_safe_for_fetch

logger = logging.getLogger("applyxai.company_web_profiler")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

_MAX_SITE_PAGES = 15
_MAX_GOOGLE_QUERIES = 4
_MAX_EXTERNAL_FETCHES = 10
_HTTP_TIMEOUT = 12.0
_BROWSER_TIMEOUT_MS = 15_000
_POLITE_DELAY_SEC = 0.35

_PATH_HINTS = re.compile(
    r"/(about|company|who-we-are|our-story|careers?|jobs?|join-us|work-with-us|"
    r"contact|contacts|team|people|life|culture|locations?)(/|$|\?)",
    re.I,
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_LOGIN_HINT = re.compile(r"\b(sign in|log in|login|create account|join linkedin|checkpoint)\b", re.I)
_CAPTCHA_HINT = re.compile(r"\b(captcha|unusual traffic|detected unusual|not a robot)\b", re.I)
_CAREER_HINT = re.compile(r"\b(career|jobs?|hiring|join us|openings|vacancies)\b", re.I)


@dataclass
class PageDoc:
    url: str
    title: str = ""
    text: str = ""
    kind: str = "website"  # website | google | linkedin | facebook | other
    links: list[str] = field(default_factory=list)


@dataclass
class ProfilerResult:
    pages: list[PageDoc] = field(default_factory=list)
    contacts: list[dict] = field(default_factory=list)
    source_pages: list[dict] = field(default_factory=list)
    job_links: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    website: str = ""
    about: str = ""
    location: str = ""
    industry: str = ""
    social: dict[str, str] = field(default_factory=dict)
    logo_url: str = ""


_LOGO_META = {"og:image", "og:image:url", "twitter:image", "twitter:image:src", "msapplication-tileimage"}
_LOGO_LINK_REL = re.compile(r"(apple-touch-icon|icon|shortcut\s*icon|mask-icon)", re.I)
_LOGO_IMG_HINT = re.compile(r"\b(logo|brand|site[-_]?logo|navbar[-_]?brand|header[-_]?logo)\b", re.I)
_BAD_LOGO_HINT = re.compile(
    r"(sprite|placeholder|blank|pixel|1x1|tracking|analytics|avatar|gravatar|data:image/svg|"
    r"facebook\.com|twitter\.com|linkedin\.com|instagram\.com|youtube\.com)",
    re.I,
)


class _LinkParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self.links: list[str] = []
        self.title_parts: list[str] = []
        self._in_title = False
        self.meta_description = ""
        self.logo_candidates: list[tuple[int, str]] = []

    def _add_logo(self, score: int, raw: str) -> None:
        href = str(raw or "").strip()
        if not href or href.startswith("data:"):
            return
        absolute = urljoin(self.base_url, href)
        clean = _normalize_url(absolute) or absolute
        if not clean.lower().startswith(("http://", "https://")):
            return
        if _BAD_LOGO_HINT.search(clean):
            return
        self.logo_candidates.append((score, clean[:1024]))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        if tag == "a" and ad.get("href"):
            self.links.append(urljoin(self.base_url, ad["href"]))
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            name = (ad.get("name") or ad.get("property") or ad.get("itemprop") or "").lower()
            if name in {"description", "og:description"} and ad.get("content"):
                self.meta_description = ad["content"]
            if name in _LOGO_META and ad.get("content"):
                # Prefer Open Graph / Twitter images — usually the brand mark.
                score = 90 if name.startswith("og:") else 80
                self._add_logo(score, ad["content"])
        if tag == "link":
            rel = (ad.get("rel") or "").lower()
            href = ad.get("href") or ""
            if href and _LOGO_LINK_REL.search(rel):
                sizes = (ad.get("sizes") or "").lower()
                score = 55
                if "apple-touch-icon" in rel:
                    score = 70
                if "180" in sizes or "192" in sizes or "512" in sizes:
                    score += 10
                elif "32" in sizes or "16" in sizes:
                    score -= 15
                # Tiny .ico favicons are last-resort only.
                if href.lower().endswith(".ico"):
                    score -= 20
                self._add_logo(score, href)
        if tag == "img":
            src = ad.get("src") or ad.get("data-src") or ad.get("data-lazy-src") or ""
            blob = " ".join(
                [
                    ad.get("class") or "",
                    ad.get("id") or "",
                    ad.get("alt") or "",
                    ad.get("title") or "",
                    src,
                ]
            )
            if src and _LOGO_IMG_HINT.search(blob):
                self._add_logo(75, src)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)

    def best_logo(self) -> str:
        if not self.logo_candidates:
            return ""
        # Highest score first; stable by first-seen order for ties.
        ranked = sorted(
            enumerate(self.logo_candidates),
            key=lambda item: (-item[1][0], item[0]),
        )
        return ranked[0][1][1]


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def _normalize_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    # Drop fragment; keep path/query lightly cleaned.
    clean = parsed._replace(fragment="")
    return urlunparse(clean)


def _same_site(a: str, b: str) -> bool:
    ha, hb = _host(a), _host(b)
    return bool(ha and hb and (ha == hb or ha.endswith("." + hb) or hb.endswith("." + ha)))


def _html_to_text(html: str) -> str:
    text = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", html or "")
    text = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", text)
    text = _TAG_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


def _parse_html(url: str, html: str) -> tuple[str, str, list[str], str, str]:
    parser = _LinkParser(url)
    try:
        parser.feed(html or "")
    except Exception:
        pass
    title = _WS_RE.sub(" ", "".join(parser.title_parts)).strip()[:300]
    text = _html_to_text(html)
    if parser.meta_description and len(parser.meta_description) > 40:
        text = f"{parser.meta_description}\n{text}"
    links = []
    seen = set()
    for link in parser.links:
        n = _normalize_url(link)
        if n and n not in seen:
            seen.add(n)
            links.append(n)
    return title, text[:50_000], links, parser.meta_description, parser.best_logo()


def extract_logo_url(base_url: str, html: str) -> str:
    """Pick the best brand logo URL from homepage HTML (og:image / icons / logo imgs)."""
    if not html:
        return ""
    _title, _text, _links, _meta, logo = _parse_html(base_url, html)
    return logo


def _http_get(url: str) -> str:
    assert_url_safe_for_fetch(url)
    with httpx.Client(
        follow_redirects=True,
        timeout=_HTTP_TIMEOUT,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        },
    ) as client:
        resp = client.get(url)
        if resp.status_code >= 400:
            return ""
        return resp.text or ""


def _open_browser():
    try:
        from backend.app.services import playwright_runtime

        playwright_runtime.configure_browsers_path()
        from playwright.sync_api import sync_playwright

        manager = sync_playwright()
        pw = manager.start()
        browser = pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        return manager, pw, browser
    except Exception as exc:
        logger.info("Playwright unavailable for company profiler: %s", exc)
        return None


def _browser_get(browser, url: str) -> str:
    context = browser.new_context(
        user_agent=USER_AGENT,
        locale="en-IN",
        viewport={"width": 1365, "height": 900},
    )
    try:
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=_BROWSER_TIMEOUT_MS)
        time.sleep(0.4)
        return page.content() or ""
    finally:
        try:
            context.close()
        except Exception:
            pass


def _fetch_page(url: str, browser=None) -> str:
    html = ""
    try:
        html = _http_get(url)
    except Exception as exc:
        logger.debug("HTTP fetch failed for %s: %s", url[:80], exc)
    if len(_html_to_text(html)) >= 280:
        return html
    if browser is not None:
        try:
            html = _browser_get(browser, url) or html
        except Exception as exc:
            logger.debug("Browser fetch failed for %s: %s", url[:80], exc)
    return html


def _path_score(url: str) -> int:
    path = urlparse(url).path or "/"
    if _PATH_HINTS.search(path):
        return 0
    if path in {"", "/"}:
        return 1
    return 5


def _google_queries(company: str, website: str) -> list[str]:
    quoted = company.strip()
    domain = _host(website)
    queries = [
        f'"{quoted}" official website',
        f'"{quoted}" careers OR jobs OR "join us"',
        f'"{quoted}" (site:linkedin.com/company OR site:facebook.com OR site:x.com OR site:instagram.com)',
        f'"{quoted}" HR OR recruiter OR "talent acquisition" contact',
    ]
    if domain:
        queries.insert(1, f'"{quoted}" site:{domain} about OR contact OR careers')
    out: list[str] = []
    seen: set[str] = set()
    for q in queries:
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
        if len(out) >= _MAX_GOOGLE_QUERIES:
            break
    return out


def _google_search_url(query: str) -> str:
    return f"https://www.google.com/search?q={quote_plus(query)}&hl=en&num=10"


def _extract_google_result_urls(html: str) -> list[str]:
    """Best-effort parse of public Google SERP anchors."""
    urls: list[str] = []
    seen: set[str] = set()
    for match in re.finditer(r'href="(https?://[^"]+)"', html or ""):
        href = match.group(1)
        if "google." in _host(href) or "webcache." in href:
            # /url?q= destination
            if "/url?" in href:
                qs = parse_qs(urlparse(href).query)
                cand = (qs.get("q") or qs.get("url") or [""])[0]
                href = cand
            else:
                continue
        href = _normalize_url(href)
        if not href or href in seen:
            continue
        if not is_url_safe_for_fetch(href, resolve_dns=False):
            continue
        seen.add(href)
        urls.append(href)
        if len(urls) >= 15:
            break
    # Also catch /url?q= encoded forms in text
    for match in re.finditer(r"/url\?q=(https?[^&\"']+)", html or ""):
        from urllib.parse import unquote

        href = _normalize_url(unquote(match.group(1)))
        if href and href not in seen and is_url_safe_for_fetch(href, resolve_dns=False):
            seen.add(href)
            urls.append(href)
    return urls[:15]


def _is_linkedin_company(url: str) -> bool:
    host = _host(url)
    path = (urlparse(url).path or "").lower()
    return host.endswith("linkedin.com") and "/company/" in path


def _is_facebook_page(url: str) -> bool:
    host = _host(url)
    path = (urlparse(url).path or "").lower()
    if not (host.endswith("facebook.com") or host.endswith("fb.com") or host.endswith("fb.me")):
        return False
    if any(x in path for x in ("/login", "/share", "/story", "/reel", "/watch")):
        return False
    return len(path.strip("/")) > 0


def _social_kind(url: str) -> str:
    """Return social platform key for a public profile/page URL, else \"\"."""
    href = _normalize_url(url)
    if not href:
        return ""
    host = _host(href)
    path = (urlparse(href).path or "").lower()
    if host.endswith("linkedin.com") and "/company/" in path:
        return "linkedin"
    if host.endswith("facebook.com") or host.endswith("fb.com") or host.endswith("fb.me"):
        if any(x in path for x in ("/login", "/share", "/story", "/reel", "/watch")):
            return ""
        if path.strip("/"):
            return "facebook"
        return ""
    if host in {"twitter.com", "x.com", "mobile.twitter.com"} and path.strip("/") and "intent" not in path:
        return "twitter"
    if host.endswith("instagram.com") and path.strip("/") and "login" not in path:
        return "instagram"
    if host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        if "/channel/" in path or "/@" in path or "/c/" in path or "/user/" in path:
            return "youtube"
        return ""
    if host.endswith("github.com") and path.strip("/") and path.count("/") <= 2:
        return "github"
    return ""


def _clean_social_url(kind: str, url: str) -> str:
    href = _normalize_url(url)
    if not href:
        return ""
    parsed = urlparse(href)
    path = parsed.path or ""
    if kind == "linkedin":
        # Prefer the public company page, not /admin or locale variants.
        match = re.search(r"(/company/[^/]+)", path, re.I)
        if match:
            path = match.group(1).rstrip("/")
            href = urlunparse(parsed._replace(path=path, query="", fragment=""))
    return href[:1024]


def _collect_social(urls: list[str], bucket: dict[str, str]) -> None:
    for raw in urls:
        kind = _social_kind(raw)
        if not kind:
            continue
        href = _clean_social_url(kind, raw)
        if href and not bucket.get(kind):
            bucket[kind] = href


def _looks_like_login_wall(html: str, text: str) -> bool:
    blob = f"{html[:2000]}\n{text[:2000]}"
    return bool(_LOGIN_HINT.search(blob) or _CAPTCHA_HINT.search(blob))


def _contacts_from_doc(doc: PageDoc) -> list[dict]:
    rows = extract_published_contacts(doc.text)
    out = []
    for row in rows:
        enriched = {
            **row,
            "sources": [{"url": doc.url[:1024], "title": (doc.title or "")[:300]}],
        }
        out.append(enriched)
    return out


def _merge_contacts(groups: list[list[dict]]) -> list[dict]:
    from automation.company_contacts import contact_key

    merged: dict[str, dict] = {}
    order: list[str] = []
    for group in groups:
        for raw in group or []:
            if not isinstance(raw, dict):
                continue
            base = {k: str(raw.get(k) or "")[:500] for k in ("name", "email", "phone", "role", "link")}
            key = contact_key(base)
            if not key:
                continue
            sources = raw.get("sources") if isinstance(raw.get("sources"), list) else []
            current = merged.get(key)
            if current is None:
                merged[key] = {**base, "sources": list(sources)}
                order.append(key)
                continue
            for field in ("name", "email", "phone", "role", "link"):
                if not current[field] and base[field]:
                    current[field] = base[field]
            for src in sources:
                if isinstance(src, dict) and src.get("url") and src not in current["sources"]:
                    current["sources"].append(src)
    return [merged[k] for k in order]


def crawl_website(website: str, *, browser=None, warnings: list[str] | None = None) -> list[PageDoc]:
    seed = _normalize_url(website)
    if not seed:
        raise ValueError("Invalid website URL")
    assert_url_safe_for_fetch(seed)
    pages: list[PageDoc] = []
    queue: list[str] = [seed]
    seen: set[str] = {seed}
    # Prefetch common paths
    for path in ("/about", "/about-us", "/company", "/careers", "/jobs", "/contact", "/contact-us", "/team"):
        cand = _normalize_url(urljoin(seed.rstrip("/") + "/", path.lstrip("/")))
        if cand and cand not in seen and _same_site(seed, cand):
            seen.add(cand)
            queue.append(cand)

    while queue and len(pages) < _MAX_SITE_PAGES:
        url = queue.pop(0)
        try:
            html = _fetch_page(url, browser=browser)
        except Exception as exc:
            if warnings is not None:
                warnings.append(f"Website fetch failed for {url[:80]}: {exc}")
            continue
        if not html:
            continue
        title, text, links, meta, _logo = _parse_html(url, html)
        if len(text) < 40:
            continue
        pages.append(PageDoc(url=url, title=title, text=text, kind="website", links=links))
        time.sleep(_POLITE_DELAY_SEC)
        ranked = sorted(
            [u for u in links if _same_site(seed, u) and u not in seen],
            key=_path_score,
        )
        for link in ranked:
            if len(seen) >= _MAX_SITE_PAGES * 3:
                break
            if _path_score(link) > 5 and len(pages) > 3:
                continue
            seen.add(link)
            if _path_score(link) <= 5:
                queue.append(link)
        if meta and not any(p.url == seed for p in pages):
            pass
    return pages


def discover_google_urls(company: str, website: str, *, browser, warnings: list[str]) -> list[str]:
    if browser is None:
        warnings.append("Google discovery skipped — Playwright browser unavailable.")
        return []
    found: list[str] = []
    seen: set[str] = set()
    for query in _google_queries(company, website):
        search_url = _google_search_url(query)
        try:
            html = _browser_get(browser, search_url)
        except Exception as exc:
            warnings.append(f"Google search failed ({query[:40]}…): {exc}")
            continue
        text = _html_to_text(html)
        if _CAPTCHA_HINT.search(html) or _CAPTCHA_HINT.search(text) or "unusual traffic" in text.lower():
            warnings.append("Google blocked or challenged the search; continuing with website pages.")
            break
        for url in _extract_google_result_urls(html):
            if url in seen:
                continue
            seen.add(url)
            found.append(url)
        time.sleep(_POLITE_DELAY_SEC)
    return found


def fetch_external_pages(
    urls: list[str],
    *,
    website: str,
    browser=None,
    warnings: list[str],
) -> list[PageDoc]:
    pages: list[PageDoc] = []
    site_host = _host(website)
    picked: list[str] = []
    for url in urls:
        if len(picked) >= _MAX_EXTERNAL_FETCHES:
            break
        if _same_site(website, url):
            continue  # already covered by site crawl preference
        if _is_linkedin_company(url) or _is_facebook_page(url) or site_host and site_host in url:
            picked.append(url)
        elif _CAREER_HINT.search(url) or "/about" in url.lower() or "/contact" in url.lower():
            picked.append(url)

    # Prefer social first
    picked.sort(key=lambda u: (0 if _is_linkedin_company(u) or _is_facebook_page(u) else 1, u))

    for url in picked[:_MAX_EXTERNAL_FETCHES]:
        try:
            if not is_url_safe_for_fetch(url):
                continue
            html = _fetch_page(url, browser=browser)
        except Exception as exc:
            warnings.append(f"External fetch failed for {url[:80]}: {exc}")
            continue
        if not html:
            continue
        title, text, links, _meta, _logo = _parse_html(url, html)
        if _looks_like_login_wall(html, text) and len(text) < 600:
            warnings.append(f"Skipped login-walled page: {url[:80]}")
            continue
        if len(text) < 60:
            continue
        kind = "other"
        if _is_linkedin_company(url):
            kind = "linkedin"
        elif _is_facebook_page(url):
            kind = "facebook"
        elif "google." in _host(url):
            kind = "google"
        pages.append(PageDoc(url=url, title=title, text=text, kind=kind, links=links))
        # Pull social links discovered on non-social pages
        for link in links:
            if _social_kind(link) and link not in picked:
                if len(picked) < _MAX_EXTERNAL_FETCHES:
                    picked.append(link)
        time.sleep(_POLITE_DELAY_SEC)
    return pages


def _guess_about(pages: list[PageDoc]) -> str:
    # Prefer meta-style first sentences over nav-heavy page blobs.
    for page in pages:
        text = (page.text or "").strip()
        if len(text) < 80:
            continue
        # Meta description is prepended by _parse_html when present.
        first = text.split(". ")
        candidate = first[0].strip()
        if 60 <= len(candidate) <= 280 and not re.search(r"home\s+about\s+overview", candidate, re.I):
            return (candidate + ("." if not candidate.endswith(".") else ""))[:600]
        if re.search(r"about|company|who we are", page.url + " " + page.title, re.I):
            cleaned = re.sub(r"\s+", " ", text)
            cleaned = re.sub(r"(Home|About Us|Overview|Products|Careers)\s*", " ", cleaned, flags=re.I)
            return cleaned.strip()[:600]
    for page in pages:
        if page.kind == "website" and len(page.text) > 120:
            return re.sub(r"\s+", " ", page.text).strip()[:600]
    return ""


def _guess_location(text: str) -> str:
    patterns = (
        r"\b(?:headquartered in|based in|located in|head office(?:\s+in)?|corporate office(?:\s+in)?)\s+([A-Z][\w\s,.-]{2,80})",
        r"\b(?:registered office|corporate office|head office)\s*[:\-]\s*([A-Z][\w\s,.-]{2,120})",
    )
    for pattern in patterns:
        match = re.search(pattern, text or "", re.I)
        if match:
            return match.group(1).strip(" .,;|")[:255]
    city = re.search(
        r"\b(Bengaluru|Bangalore|Mumbai|Pune|Hyderabad|Chennai|Delhi|New Delhi|Gurgaon|Gurugram|"
        r"Noida|Ahmedabad|Kolkata|Jaipur|Chandigarh|Kochi|Coimbatore|Dhaka|Chittagong)\b",
        text or "",
        re.I,
    )
    country = re.search(
        r"\b(India|Bangladesh|United States|USA|UK|United Kingdom|Singapore|UAE|Canada)\b",
        text or "",
        re.I,
    )
    parts = []
    if city:
        parts.append(city.group(1))
    if country:
        parts.append(country.group(1))
    return ", ".join(parts)[:255]


def _guess_industry(text: str) -> str:
    match = re.search(
        r"\b(?:industry|sector|vertical)\s*[:\-]\s*([A-Za-z][\w\s/&-]{2,80})",
        text or "",
        re.I,
    )
    if match:
        return match.group(1).strip(" .,;|")[:255]
    # More specific labels first so "pharmaceutical" wins over generic IT keywords.
    for label, pattern in (
        ("Pharmaceuticals", r"\b(pharma|pharmaceutical|medicine production|drug manufacturing)\b"),
        ("Healthcare", r"\b(healthcare|hospital|biotech|clinical research)\b"),
        ("Staffing / Recruiting", r"\b(staffing|recruiting|workforce solutions|talent acquisition)\b"),
        ("Financial Services", r"\b(banking|fintech|financial services|insurance|NBFC)\b"),
        ("Education", r"\b(edtech|education|e-learning|university|training institute)\b"),
        ("Retail / E-commerce", r"\b(e-?commerce|retail|marketplace)\b"),
        ("Logistics", r"\b(logistics|supply chain|warehousing|freight)\b"),
        ("Manufacturing", r"\b(manufacturing|industrial|automotive|engineering products)\b"),
        ("Information Technology", r"\b(saas|information technology|IT services|cybersecurity|software company)\b"),
    ):
        if re.search(pattern, text or "", re.I):
            return label
    return ""


def _signals_from_homepage(website: str, *, browser=None) -> tuple[dict[str, str], str]:
    """Homepage pass: social links + best brand logo (og:image / icons / logo imgs)."""
    social: dict[str, str] = {}
    seed = _normalize_url(website)
    if not seed:
        return social, ""
    try:
        html = _fetch_page(seed, browser=browser)
    except Exception:
        return social, ""
    if not html:
        return social, ""
    _title, text, links, _meta, logo = _parse_html(seed, html)
    _collect_social(links, social)
    for match in re.finditer(r"https?://[^\s\"'<>]+", text):
        u = _normalize_url(match.group(0))
        if u and _social_kind(u):
            _collect_social([u], social)
    return social, logo


def run(company: str, website: str) -> ProfilerResult:
    """Crawl website + public Google/social discovery for one company."""
    result = ProfilerResult(website=_normalize_url(website) or website.strip())
    if not result.website.lower().startswith(("http://", "https://")):
        result.warnings.append("Website must start with http:// or https://")
        return result

    browser_bundle = _open_browser()
    browser = browser_bundle[2] if browser_bundle else None
    try:
        # Homepage social icons + logo first — independent of deeper crawl success.
        social, logo = _signals_from_homepage(result.website, browser=browser)
        result.logo_url = logo
        try:
            site_pages = crawl_website(result.website, browser=browser, warnings=result.warnings)
        except Exception as exc:
            result.warnings.append(f"Website crawl failed: {exc}")
            site_pages = []

        # Collect social + discovery URLs from site pages (anchors and plain text)
        discovered: list[str] = []
        for page in site_pages:
            _collect_social(page.links, social)
            for match in re.finditer(r"https?://[^\s\"'<>]+", page.text):
                u = _normalize_url(match.group(0))
                if not u:
                    continue
                if _social_kind(u):
                    discovered.append(u)
                    _collect_social([u], social)

        google_urls = discover_google_urls(company, result.website, browser=browser, warnings=result.warnings)
        discovered.extend(google_urls)
        _collect_social(google_urls, social)

        external_pages = fetch_external_pages(
            discovered,
            website=result.website,
            browser=browser,
            warnings=result.warnings,
        )
        for page in external_pages:
            _collect_social([page.url, *page.links], social)

        # Dedupe pages by URL
        by_url: dict[str, PageDoc] = {}
        for page in site_pages + external_pages:
            by_url[page.url] = page
        result.pages = list(by_url.values())

        contact_groups = [_contacts_from_doc(p) for p in result.pages]
        result.contacts = _merge_contacts(contact_groups)
        result.source_pages = [
            {"url": p.url[:1024], "title": (p.title or "")[:300]} for p in result.pages
        ][:30]

        # Career bookmarks only (not catalogue jobs)
        job_links: dict[str, dict] = {}
        for page in result.pages:
            if _CAREER_HINT.search(page.url) or _CAREER_HINT.search(page.title):
                job_links[page.url] = {
                    "url": page.url[:1024],
                    "title": (page.title or "Careers")[:300],
                    "source_url": page.url[:1024],
                }
        result.job_links = list(job_links.values())[:50]
        result.about = _guess_about(result.pages)
        blob = "\n".join(p.text[:3000] for p in result.pages[:8])
        result.location = _guess_location(blob)
        result.industry = _guess_industry(blob)
        result.social = social
    finally:
        if browser_bundle:
            manager, pw, browser = browser_bundle
            try:
                browser.close()
            except Exception:
                pass
            try:
                pw.stop()
            except Exception:
                pass
            try:
                manager.__exit__(None, None, None)
            except Exception:
                pass

    return result
