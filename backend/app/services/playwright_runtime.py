"""Playwright browser contexts. This stays off unless PLAYWRIGHT_RUNTIME_ENABLED is true.

The process-local dictionary in browser_isolation is not used here. Each
execution gets a new browser context. Navigation is loopback only.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from backend.app.core.config import settings
from backend.app.core.errors import AppError

logger = logging.getLogger("applyxai.playwright")

_D_DRIVE_PLAYWRIGHT_CACHE = Path("D:/Playwright/applyxainew")


def _has_chromium_install(path_str: str) -> bool:
    if not path_str:
        return False
    p = Path(path_str)
    if not p.is_dir():
        return False
    return any(child.name.startswith(("chromium", "chromium_headless_shell")) for child in p.iterdir())


def configure_browsers_path() -> str:
    """Resolve dedicated D: browser cache on Windows when unset or pointing at an empty directory."""
    explicit = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "").strip()
    if explicit and _has_chromium_install(explicit):
        return explicit
    configured = (settings.PLAYWRIGHT_BROWSERS_PATH or "").strip()
    if configured and _has_chromium_install(configured):
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = configured
        return configured
    if _D_DRIVE_PLAYWRIGHT_CACHE.is_dir() and _has_chromium_install(str(_D_DRIVE_PLAYWRIGHT_CACHE)):
        resolved = str(_D_DRIVE_PLAYWRIGHT_CACHE)
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = resolved
        return resolved
    return explicit

_state: dict = {"manager": None, "playwright": None, "browser": None, "contexts": {}, "downloads": {}}


def enabled() -> bool:
    return bool(settings.PLAYWRIGHT_RUNTIME_ENABLED)


def _require() -> None:
    if not enabled():
        raise AppError("RUNTIME_DISABLED", "The Playwright runtime is disabled.", 409)


def _stop_driver(*, browser=None, playwright=None, manager=None) -> None:
    """Close browser and stop the Playwright driver subprocess/event loop safely."""
    try:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                logger.warning("Failed closing Playwright browser during cleanup", exc_info=True)
    finally:
        if playwright is not None:
            try:
                playwright.stop()
            except Exception:
                logger.warning("Failed stopping Playwright driver during cleanup", exc_info=True)
        elif manager is not None:
            try:
                manager.__exit__(None, None, None)
            except Exception:
                logger.warning("Failed exiting Playwright context manager during cleanup", exc_info=True)


def assert_loopback(url: str, *, portal=None) -> str:
    parts = urlsplit((url or "").strip())
    host = (parts.hostname or "").lower()
    # Mock loopback path (tests) stays, but central pool now allows approved hosts via allowlist.
    if host in {"127.0.0.1", "localhost"} and parts.scheme == "http" and not parts.username and not parts.password:
        return url.strip()
    # Central browser: allow only approved portal/destination hosts
    if host and host not in {"127.0.0.1", "localhost"}:
        try:
            from backend.app.services.browser_pool_service import allowlist_check
            return allowlist_check(url, portal=portal)
        except AppError:
            raise
    raise AppError("DESTINATION_BLOCKED", "Only the local mock destination can be opened.", 409)


def launch() -> dict:
    _require()
    if _state["browser"] is not None:
        return versions()
    configure_browsers_path()
    from playwright.sync_api import sync_playwright

    manager = None
    playwright = None
    browser = None
    try:
        manager = sync_playwright()
        playwright = manager.start()
        _state["manager"] = manager
        _state["playwright"] = playwright
        cdp = (getattr(settings, "BROWSER_CDP_ENDPOINT", "") or "").strip()
        if cdp:
            # Browserless: CDP ws returns 0.0.0.0 host; use playwright ws endpoint instead
            if "browser-pool" in cdp or ":3000" in cdp:
                ws = cdp.rstrip("/").replace("http://", "ws://").replace("https://", "wss://") + "/playwright/chromium"
                try:
                    browser = playwright.chromium.connect(ws)
                except Exception:
                    # fallback to old CDP path with host fix
                    import json, urllib.request
                    data = json.loads(urllib.request.urlopen(cdp.rstrip("/") + "/json/version", timeout=5).read())
                    wsurl = data.get("webSocketDebuggerUrl", "")
                    if wsurl:
                        # browserless reports 0.0.0.0 — rewrite to the CDP host
                        from urllib.parse import urlparse, urlunparse
                        parsed = urlparse(cdp)
                        fixed = wsurl.replace("0.0.0.0", parsed.hostname or "browser-pool")
                        browser = playwright.chromium.connect_over_cdp(fixed)
                    else:
                        browser = playwright.chromium.connect_over_cdp(cdp)
            else:
                browser = playwright.chromium.connect_over_cdp(cdp)
        else:
            browser = playwright.chromium.launch(headless=True)
        _state["browser"] = browser
        return versions()
    except BaseException:
        _state["browser"] = None
        _state["playwright"] = None
        _state["manager"] = None
        _stop_driver(browser=browser, playwright=playwright, manager=manager)
        raise


def versions() -> dict:
    browser = _state["browser"]
    package = ""
    try:
        from importlib.metadata import version
        package = version("playwright")
    except Exception:
        package = ""
    return {
        "engine": "chromium",
        "playwright": package,
        "browser": browser.version if browser is not None else "",
        "screenshots_enabled": bool(settings.PLAYWRIGHT_SCREENSHOTS_ENABLED),
    }


def open_context(execution_id: str):
    _require()
    if _state["browser"] is None:
        launch()
    key = str(execution_id)
    if key in _state["contexts"]:
        raise AppError("CONTEXT_EXISTS", "This execution already has a browser context.", 409)
    if len(_state["contexts"]) >= settings.PLAYWRIGHT_MAX_CONTEXTS_PER_WORKER:
        raise AppError("RESOURCE_LIMIT", "This worker is at its context limit.", 409)
    download_dir = Path(tempfile.mkdtemp(prefix="applyxai-pw-"))
    try:
        context = _state["browser"].new_context(accept_downloads=True)
    except BaseException:
        shutil.rmtree(download_dir, ignore_errors=True)
        raise
    _state["contexts"][key] = context
    _state["downloads"][key] = download_dir
    return context


def context_for(execution_id: str):
    return _state["contexts"].get(str(execution_id))


def close_context(execution_id: str) -> None:
    key = str(execution_id)
    context = _state["contexts"].pop(key, None)
    directory = _state["downloads"].pop(key, None)
    try:
        if context is not None:
            try:
                context.close()
            except Exception:
                logger.warning("Failed closing Playwright context %s", key, exc_info=True)
    finally:
        if directory is not None:
            shutil.rmtree(directory, ignore_errors=True)


def shutdown() -> None:
    browser = _state.get("browser")
    playwright = _state.get("playwright")
    manager = _state.get("manager")
    try:
        for key in list(_state["contexts"]):
            close_context(key)
        for key in list(_state["downloads"]):
            directory = _state["downloads"].pop(key, None)
            if directory is not None:
                shutil.rmtree(directory, ignore_errors=True)
    finally:
        _state["contexts"].clear()
        _state["downloads"].clear()
        _state["browser"] = None
        _state["playwright"] = None
        _state["manager"] = None
        _stop_driver(browser=browser, playwright=playwright, manager=manager)


def open_marked_page(context, origin: str, marker: str):
    """Session storage belongs to the page. The caller keeps the page to read it."""
    origin = assert_loopback(origin)
    page = context.new_page()
    try:
        page.goto(origin, timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        page.evaluate(
            "(marker) => { localStorage.setItem('owner', marker); sessionStorage.setItem('owner', marker); }",
            marker,
        )
        context.add_cookies([{"name": "owner", "value": marker, "url": origin}])
        return page
    except BaseException:
        try:
            page.close()
        except Exception:
            logger.warning("Failed closing partial marked page", exc_info=True)
        raise


def read_page_marker(page, context) -> dict:
    stored = page.evaluate(
        "() => ({local: localStorage.getItem('owner') || '', session: sessionStorage.getItem('owner') || ''})"
    )
    cookies = {item["name"]: item["value"] for item in context.cookies()}
    return {"local": stored["local"], "session": stored["session"], "cookie": cookies.get("owner", "")}


def save_download(context, page_url: str, execution_id: str) -> int:
    assert_loopback(page_url)
    page = context.new_page()
    try:
        page.goto(page_url, timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS)
        with page.expect_download(timeout=settings.PLAYWRIGHT_NAVIGATION_TIMEOUT_MS) as download_info:
            page.click("#dl")
        download = download_info.value
        target = _state["downloads"][str(execution_id)] / "note.txt"
        download.save_as(str(target))
        size = target.stat().st_size
    finally:
        try:
            page.close()
        except Exception:
            logger.warning("Failed closing download page", exc_info=True)
    if size > settings.PLAYWRIGHT_MAX_DOWNLOAD_BYTES:
        target.unlink(missing_ok=True)
        raise AppError("RESOURCE_LIMIT", "The download exceeds the allowed size.", 409)
    return size
