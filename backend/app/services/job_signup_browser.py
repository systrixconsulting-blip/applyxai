"""Playwright helpers for job-board signup forms.

Returns outcomes only — never logs passwords or OTPs.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from backend.app.services import board_scraper_service
from backend.app.services.job_signup_playbooks import SignupPlaybook

logger = logging.getLogger("applyxai.job_signup_browser")

_CHALLENGE = re.compile(
    r"(captcha|verify (that )?you('| a)re (a )?human|security check|unusual activity)",
    re.I,
)
_OTP = re.compile(
    r"(one[- ]time (password|code)|\botp\b|verification code|enter (the )?code|we (have )?sent (you )?(a )?(code|otp)|"
    r"mobile (otp|verification)|sms (code|otp)|email (otp|code))",
    re.I,
)
_SMS_HINT = re.compile(r"(sms|text message|mobile (number|otp)|phone (number|otp)|sent to \+?\d)", re.I)
_EMAIL_HINT = re.compile(r"(email (otp|code|verification)|sent (it )?to your email|check your (e-?mail|inbox))", re.I)
_SUCCESS = re.compile(
    r"(account (has been |was )?(created|registered)|registration successful|welcome to|verify your (email|mobile))",
    re.I,
)
_EXISTS = re.compile(
    r"(already (registered|exists|have an account)|account already|email (is )?already)",
    re.I,
)


@dataclass
class SignupBrowserResult:
    outcome: str  # filled | needs_email_otp | needs_sms_otp | captcha | exists | failed | blocked
    detail: str = ""


def _fill_first(page, selectors: tuple[str, ...], value: str) -> bool:
    if not value:
        return False
    for sel in selectors:
        box = page.locator(sel).first
        try:
            if box.count():
                box.fill(value)
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _click_submit(page, labels: tuple[str, ...]) -> bool:
    for label in labels:
        btn = page.get_by_role("button", name=re.compile(rf"^\s*{re.escape(label)}\s*$", re.I)).first
        try:
            if btn.count():
                btn.click(timeout=4000)
                return True
        except Exception:  # noqa: BLE001
            continue
    # Fallback: submit inputs
    submit = page.locator('button[type="submit"]:visible, input[type="submit"]:visible').first
    try:
        if submit.count():
            submit.click(timeout=4000)
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def _body(page) -> str:
    try:
        return page.inner_text("body", timeout=3000)[:8000]
    except Exception:  # noqa: BLE001
        return ""


def _classify_after_submit(body: str) -> SignupBrowserResult:
    if _CHALLENGE.search(body) and not _OTP.search(body):
        return SignupBrowserResult("captcha", "The site asked for a captcha.")
    if _EXISTS.search(body):
        return SignupBrowserResult("exists", "An account with this email may already exist.")
    if _OTP.search(body):
        if _SMS_HINT.search(body) and not _EMAIL_HINT.search(body):
            return SignupBrowserResult("needs_sms_otp", "The site asked for an SMS OTP.")
        if _EMAIL_HINT.search(body) and not _SMS_HINT.search(body):
            return SignupBrowserResult("needs_email_otp", "The site asked for an email OTP.")
        # Ambiguous OTP prompt — prefer SMS if phone language present else email.
        if _SMS_HINT.search(body):
            return SignupBrowserResult("needs_sms_otp", "The site asked for an OTP (likely SMS).")
        return SignupBrowserResult("needs_email_otp", "The site asked for an OTP (likely email).")
    if _SUCCESS.search(body):
        return SignupBrowserResult("filled", "Registration appears complete.")
    # Still showing password fields often means more steps / OTP.
    return SignupBrowserResult("filled", "Signup form submitted; verify may still be required.")


def enter_otp_on_page(page, code: str) -> bool:
    """Type a one-time code into a visible OTP-like field. Code is not logged."""
    if not code:
        return False
    selectors = (
        'input[autocomplete="one-time-code"]:visible',
        'input[name*="otp" i]:visible',
        'input[id*="otp" i]:visible',
        'input[placeholder*="otp" i]:visible',
        'input[placeholder*="code" i]:visible',
        'input[type="tel"]:visible',
        'input[type="text"]:visible',
        'input[type="number"]:visible',
    )
    for sel in selectors:
        box = page.locator(sel).first
        try:
            if box.count():
                box.fill(code)
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def sign_up(
    playbook: SignupPlaybook,
    *,
    full_name: str,
    email: str,
    phone: str,
    password: str,
    timeout_ms: int = 35000,
) -> SignupBrowserResult:
    """Open the board signup page, fill fields, submit. Does not persist credentials."""
    if not playbook.signup_url.startswith("https://"):
        return SignupBrowserResult("blocked", "No HTTPS signup URL configured.")
    if playbook.assisted_only:
        return SignupBrowserResult("blocked", "This board requires assisted (manual) signup.")

    bundle = board_scraper_service._open_playwright_browser()
    if bundle is None:
        return SignupBrowserResult("blocked", "The signup browser is not available on this server.")
    manager, pw, browser = bundle
    context = None
    try:
        context = browser.new_context(
            user_agent=board_scraper_service.USER_AGENT,
            locale="en-IN",
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.set_default_timeout(timeout_ms)
        page.goto(playbook.signup_url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(1800)
        body = _body(page)
        if _CHALLENGE.search(body):
            return SignupBrowserResult("captcha", "Captcha on the signup page.")

        filled_any = False
        # Prefer first/last split when two name fields exist.
        first = (full_name or "").strip().split(" ", 1)[0]
        last = (full_name or "").strip().split(" ", 1)[1] if " " in (full_name or "").strip() else ""
        if _fill_first(page, playbook.name_selectors, full_name or first):
            filled_any = True
        if last:
            last_box = page.locator(
                'input[name*="last" i]:visible, input[id*="last" i]:visible, input[placeholder*="last" i]:visible'
            ).first
            try:
                if last_box.count():
                    last_box.fill(last)
            except Exception:  # noqa: BLE001
                pass
        if _fill_first(page, playbook.email_selectors, email):
            filled_any = True
        if _fill_first(page, playbook.phone_selectors, phone):
            filled_any = True
        # Password fields: fill all visible (password + confirm).
        pw_boxes = page.locator('input[type="password"]:visible')
        try:
            count = pw_boxes.count()
            for i in range(min(count, 3)):
                pw_boxes.nth(i).fill(password)
                filled_any = True
        except Exception:  # noqa: BLE001
            if _fill_first(page, playbook.password_selectors, password):
                filled_any = True

        if not filled_any:
            return SignupBrowserResult("failed", "No signup fields were found on the page.")

        if not _click_submit(page, playbook.submit_labels):
            # Try Enter on password
            try:
                page.locator('input[type="password"]:visible').first.press("Enter")
            except Exception:  # noqa: BLE001
                return SignupBrowserResult("failed", "Could not submit the signup form.")

        page.wait_for_timeout(4500)
        return _classify_after_submit(_body(page))
    except Exception as exc:  # noqa: BLE001
        logger.info("Signup browser could not finish for %s: %s", playbook.site_key, type(exc).__name__)
        return SignupBrowserResult("blocked", "The signup page did not respond in time.")
    finally:
        try:
            if context is not None:
                context.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            browser.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            pw.stop()
        except Exception:  # noqa: BLE001
            pass
        if manager is not None:
            try:
                manager.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass


def submit_otp_on_signup_page(
    playbook: SignupPlaybook,
    *,
    code: str,
    timeout_ms: int = 30000,
) -> SignupBrowserResult:
    """Re-open signup URL and enter OTP — best-effort when boards keep OTP on same flow.

    Many boards keep OTP on a short-lived session; if the page no longer shows OTP, return needs_agent.
    """
    if not code or not playbook.signup_url.startswith("https://"):
        return SignupBrowserResult("failed", "Missing OTP or signup URL.")
    bundle = board_scraper_service._open_playwright_browser()
    if bundle is None:
        return SignupBrowserResult("blocked", "The signup browser is not available on this server.")
    manager, pw, browser = bundle
    context = None
    try:
        context = browser.new_context(
            user_agent=board_scraper_service.USER_AGENT,
            locale="en-IN",
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.set_default_timeout(timeout_ms)
        page.goto(playbook.signup_url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(1500)
        if not enter_otp_on_page(page, code):
            return SignupBrowserResult(
                "blocked",
                "OTP field not found after reopen — Internal Agent should finish verification in the open browser.",
            )
        _click_submit(page, ("Verify", "Submit", "Continue", "Confirm", "Next") + playbook.submit_labels)
        page.wait_for_timeout(4000)
        body = _body(page)
        if _OTP.search(body) and _CHALLENGE.search(body):
            return SignupBrowserResult("captcha", "Captcha after OTP.")
        if _OTP.search(body):
            return SignupBrowserResult("failed", "OTP was not accepted.")
        return SignupBrowserResult("filled", "OTP submitted.")
    except Exception as exc:  # noqa: BLE001
        logger.info("OTP submit failed for %s: %s", playbook.site_key, type(exc).__name__)
        return SignupBrowserResult("blocked", "Could not complete OTP entry automatically.")
    finally:
        try:
            if context is not None:
                context.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            browser.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            pw.stop()
        except Exception:  # noqa: BLE001
            pass
        if manager is not None:
            try:
                manager.__exit__(None, None, None)
            except Exception:  # noqa: BLE001
                pass
