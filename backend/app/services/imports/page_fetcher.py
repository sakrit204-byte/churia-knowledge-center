"""
Unified page fetcher for the import pipeline.

Strategy
--------
1. Try a **Selenium-rendered** fetch first. This executes JavaScript and scrolls
   the page, forcing lazy-loaded / JS-driven content to materialise — in
   particular the `dflip` / flipbook viewers on brcrn.gov.np whose PDF URLs are
   injected by client-side scripts and are absent from the static HTML.
2. Transparently **fall back to a plain `requests` fetch** when Selenium is
   disabled, a browser/driver is unavailable, or rendering fails.

A single browser is created lazily and reused across pages within the process
for efficiency, guarded by a lock so it is safe to call from sync Celery tasks.

No secrets are hardcoded — every tunable comes from settings/env.
"""

from __future__ import annotations

import tempfile
import threading
import time

import requests
import structlog
import urllib3

from app.core.config import settings

log = structlog.get_logger(__name__)

# Gov sources often have expired certs; we opt out of verification (see config).
if not settings.SCRAPER_VERIFY_SSL:
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# A realistic desktop user-agent so the origin serves the full page.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
}

# Module-level singleton browser, reused across calls.
_driver = None
_driver_lock = threading.Lock()
# Once browser construction fails (no Chromium/driver present), stop retrying
# for the rest of the process and fall back to plain HTTP — retrying is slow.
_selenium_unavailable = False


# ── Selenium driver lifecycle ─────────────────────────────────────────────────

def _build_driver():
    """Construct a headless Chrome/Chromium webdriver from settings."""
    from selenium import webdriver  # noqa: PLC0415
    from selenium.webdriver.chrome.options import Options  # noqa: PLC0415
    from selenium.webdriver.chrome.service import Service  # noqa: PLC0415

    options = Options()
    if settings.SELENIUM_HEADLESS:
        options.add_argument("--headless=new")
    # Flags required to run Chromium as a non-root user inside containers.
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument(f"--user-agent={USER_AGENT}")
    # Unique, guaranteed-writable profile dir — avoids "profile in use" clashes
    # when multiple prefork workers each build their own browser.
    options.add_argument(f"--user-data-dir={tempfile.mkdtemp(prefix='brcrn-chrome-')}")
    if settings.CHROME_BINARY_PATH:
        options.binary_location = settings.CHROME_BINARY_PATH

    # Remote Selenium Grid takes precedence when configured.
    if settings.SELENIUM_REMOTE_URL:
        return webdriver.Remote(
            command_executor=settings.SELENIUM_REMOTE_URL,
            options=options,
        )

    if settings.CHROMEDRIVER_PATH:
        return webdriver.Chrome(
            service=Service(settings.CHROMEDRIVER_PATH),
            options=options,
        )

    # No explicit driver path — rely on Selenium Manager / driver on PATH.
    return webdriver.Chrome(options=options)


def _get_driver():
    global _driver
    if _driver is None:
        _driver = _build_driver()
    return _driver


def _reset_driver() -> None:
    """Tear down the current driver so the next call rebuilds it cleanly."""
    global _driver
    if _driver is not None:
        try:
            _driver.quit()
        except Exception:  # noqa: BLE001 — best-effort cleanup
            pass
        _driver = None


def shutdown() -> None:
    """Public hook to release the browser at the end of an import run."""
    global _selenium_unavailable
    with _driver_lock:
        _reset_driver()
        # Allow a subsequent run to re-attempt browser construction.
        _selenium_unavailable = False


# ── Lazy-load scrolling ───────────────────────────────────────────────────────

def _scroll_to_bottom(driver) -> None:
    """Progressively scroll to the bottom to trigger lazy-loaded content."""
    last_height = 0
    for _ in range(settings.SELENIUM_MAX_SCROLLS):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(settings.SELENIUM_SCROLL_PAUSE)
        height = driver.execute_script("return document.body.scrollHeight")
        if height == last_height:
            break
        last_height = height


# ── Fetchers ──────────────────────────────────────────────────────────────────

def fetch_rendered(url: str) -> str | None:
    """Return fully rendered page HTML via Selenium, or None on failure/disabled."""
    global _selenium_unavailable
    if not settings.SELENIUM_ENABLED or _selenium_unavailable:
        return None

    with _driver_lock:
        # Build (or reuse) the browser. A construction failure means no browser
        # is installed — disable Selenium for the rest of the run.
        try:
            driver = _get_driver()
        except Exception as exc:  # noqa: BLE001
            log.warning("selenium_unavailable", error=str(exc))
            _selenium_unavailable = True
            _reset_driver()
            return None

        try:
            driver.set_page_load_timeout(settings.SELENIUM_TIMEOUT)
            driver.get(url)
            _scroll_to_bottom(driver)
            time.sleep(settings.SELENIUM_SETTLE_SECONDS)
            html = driver.page_source
            log.info("selenium_fetch_ok", url=url, length=len(html or ""))
            return html
        except Exception as exc:  # noqa: BLE001
            log.warning("selenium_fetch_failed", url=url, error=str(exc))
            # A crashed/odd browser state should not poison subsequent fetches.
            _reset_driver()
            return None


_session = None


def _get_session():
    """A pooled requests session with automatic retry + backoff on transient
    failures (429/5xx, dropped connections) — gov servers are frequently flaky."""
    global _session
    if _session is None:
        from requests.adapters import HTTPAdapter  # noqa: PLC0415
        from urllib3.util.retry import Retry  # noqa: PLC0415

        # GET/HEAD are retried by urllib3's default allowed-methods set, so we
        # don't pass allowed_methods (its kwarg name differs across versions).
        retry = Retry(
            total=3,
            connect=3,
            read=3,
            backoff_factor=0.6,
            status_forcelist=(429, 500, 502, 503, 504),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=10)
        s = requests.Session()
        s.headers.update(HEADERS)
        s.mount("http://", adapter)
        s.mount("https://", adapter)
        _session = s
    return _session


def fetch_requests(url: str) -> str:
    """Plain HTTP fetch fallback (retrying session). Returns '' on failure."""
    try:
        resp = _get_session().get(
            url,
            timeout=settings.SCRAPER_HTTP_TIMEOUT,
            verify=settings.SCRAPER_VERIFY_SSL,
        )
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as exc:
        log.warning("requests_fetch_failed", url=url, error=str(exc))
        return ""


def get_html(url: str) -> str:
    """
    Fetch a page, preferring a Selenium-rendered result and falling back to a
    plain HTTP GET. Always returns a string ('' if everything failed).
    """
    rendered = fetch_rendered(url)
    if rendered:
        return rendered
    return fetch_requests(url)
