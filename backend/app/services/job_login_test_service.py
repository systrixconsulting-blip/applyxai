"""Test a job-site login by signing in once in a headless browser.

The site's own sign-in page is opened (never a URL typed by a user), the saved user name and password are entered,
and the page is read to see whether the site accepted them. Nothing is applied for, and the password stays in
memory only for the duration of the test and is never logged.
"""

from __future__ import annotations

import logging
import re

from backend.app.services import board_scraper_service, playwright_runtime

logger = logging.getLogger("applyxai.job_login_test")

CONNECTED, FAILED, BLOCKED = "connected", "failed", "blocked"

# Sign-in pages for the boards that have a stable one. Other sources open their home page and look for a sign-in link.
LOGIN_URLS = {
    "naukri": "https://www.naukri.com/nlogin/login",
    "linkedin": "https://www.linkedin.com/login",
    "indeed-india": "https://secure.indeed.com/auth?hl=en_IN",
    "foundit": "https://www.foundit.in/seeker/login",
    "shine": "https://www.shine.com/myshine/login/",
    "timesjobs": "https://www.timesjobs.com/candidate/login.html",
    "internshala": "https://internshala.com/login/user",
    "unstop": "https://unstop.com/auth/login",
    "instahyre": "https://www.instahyre.com/login/",
    "cutshort": "https://cutshort.io/login",
    "wellfound": "https://wellfound.com/login",
    "facebook-jobs": "https://www.facebook.com/login/",
}

_CHALLENGE = re.compile(
    r"(captcha|verify (that )?you('| a)re (a )?human|one[- ]time (password|code)|\botp\b|verification code|"
    r"security check|unusual (activity|sign)|two[- ]step|2-step|we sent (you )?a (code|link))", re.I,
)
_REJECTED = re.compile(
    r"(invalid (email|username|user|password|credentials|login)|incorrect (email|username|password)|wrong (email|password)|"
    r"(email|username|password)[^.]{0,40}(is |are )?(incorrect|invalid|wrong)|does(n't| not) match|not registered|"
    r"no account found|couldn't find your|authentication failed|login failed|sign[- ]in failed)", re.I,
)

_USER_FIELD = (
    'input[type="email"]:visible, input[name*="email" i]:visible, input[id*="email" i]:visible, '
    'input[name*="user" i]:visible, input[id*="user" i]:visible, input[name*="login" i]:visible, '
    'input[type="text"]:visible, input[type="tel"]:visible'
)


def login_url_for(site_key: str, home_url: str = "") -> str:
    return LOGIN_URLS.get(site_key) or home_url


def _open_sign_in_form(page) -> bool:
    try:
        page.wait_for_selector('input[type="password"]', state="visible", timeout=7000)
    except Exception:  # noqa: BLE001 - the form may sit behind a Log in link
        pass
    if page.locator('input[type="password"]:visible').count():
        return True
    for label in ("Log in", "Login", "Sign in", "Sign In"):
        link = page.get_by_role("link", name=re.compile(rf"^\s*{label}\s*$", re.I)).first
        try:
            if link.count():
                link.click(timeout=4000)
                page.wait_for_timeout(1800)
                if page.locator('input[type="password"]:visible').count():
                    return True
        except Exception:  # noqa: BLE001 - try the next label
            continue
    return False


def sign_in(url: str, username: str, password: str, *, timeout_ms: int = 25000) -> tuple[str, str]:
    """Return (status, message): connected, failed, or blocked when the test could not decide."""
    if not url.startswith("https://"):
        return BLOCKED, "This site has no sign-in page to test."
    bundle = board_scraper_service._open_playwright_browser()
    if bundle is None:
        return BLOCKED, "The test browser is not available on this server."
    manager, pw, browser = bundle
    context = None
    try:
        context = browser.new_context(
            user_agent=board_scraper_service.USER_AGENT, locale="en-IN", viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.set_default_timeout(timeout_ms)
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(1500)
        if not _open_sign_in_form(page):
            return BLOCKED, "No sign-in form was found on the site."
        password_box = page.locator('input[type="password"]:visible').first
        user_box = page.locator(_USER_FIELD).first
        if user_box.count() == 0:
            return BLOCKED, "No user name field was found on the sign-in form."
        before = page.url
        user_box.fill(username)
        password_box.fill(password)
        password_box.press("Enter")
        page.wait_for_timeout(5500)
        body = ""
        try:
            body = page.inner_text("body", timeout=3000)[:6000]
        except Exception:  # noqa: BLE001
            body = ""
        still_form = page.locator('input[type="password"]:visible').count() > 0
        if _CHALLENGE.search(body):
            return BLOCKED, "The site asked for a code or captcha. Sign in once by hand, then mark it connected."
        if _REJECTED.search(body) or (still_form and page.url == before):
            return FAILED, "The site did not accept this user name and password."
        if not still_form:
            return CONNECTED, "Signed in."
        return FAILED, "The site stayed on the sign-in page."
    except Exception as exc:  # noqa: BLE001 - the page shape is outside our control
        logger.info("Login test could not finish for %s: %s", url, type(exc).__name__)
        return BLOCKED, "The site did not respond in time."
    finally:
        try:
            if context is not None:
                context.close()
        except Exception:  # noqa: BLE001
            pass
        playwright_runtime._stop_driver(browser=browser, playwright=pw, manager=manager)
