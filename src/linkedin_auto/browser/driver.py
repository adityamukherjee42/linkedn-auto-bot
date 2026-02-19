"""Playwright browser driver for LinkedIn automation."""

import logging
from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright, Playwright

logger = logging.getLogger(__name__)

LINKEDIN_LOGIN_URL = "https://www.linkedin.com/login"


class LinkedInDriver:
    """Manages a Playwright browser session for LinkedIn."""

    def __init__(self, headless: bool = False, cookie_file: str | None = None):
        self._headless = headless
        self._cookie_file = cookie_file
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    def start(self) -> Page:
        """Launch the browser and return the page."""
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=self._headless,
            channel="msedge",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-gpu",
                "--force-device-scale-factor=1",
                "--high-dpi-support=1",
                "--no-sandbox",
            ],
        )

        # Use persistent storage dir so login cookies survive between runs
        storage_dir = Path("data/browser_state")
        storage_dir.mkdir(parents=True, exist_ok=True)
        storage_file = storage_dir / "state.json"

        context_opts = {
            "viewport": {"width": 1280, "height": 900},
            "device_scale_factor": 1,
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0"
            ),
        }

        if storage_file.exists():
            context_opts["storage_state"] = str(storage_file)
            logger.info("Loaded saved browser state (cookies/session)")

        self._context = self._browser.new_context(**context_opts)

        self._page = self._context.new_page()
        return self._page

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Browser not started. Call start() first.")
        return self._page

    def login_interactive(self) -> None:
        """Navigate to LinkedIn login and let the user log in manually.

        Pauses execution until the user completes login and presses
        Enter in the terminal.
        """
        self.page.goto(LINKEDIN_LOGIN_URL, wait_until="domcontentloaded", timeout=30000)
        self.page.wait_for_timeout(2000)

        input("\n>> Log in to LinkedIn in the browser, then press Enter here to continue...")

        # Save the session so we don't need to log in again
        self.save_state()
        logger.info("Login complete, session saved")

    def navigate_to_profile(self, profile_url: str) -> None:
        """Navigate to the user's LinkedIn profile."""
        logger.info("Navigating to %s", profile_url)
        self.page.goto(profile_url, wait_until="domcontentloaded", timeout=30000)
        self.page.wait_for_timeout(3000)

    def is_logged_in(self) -> bool:
        """Check if we're currently logged in to LinkedIn."""
        nav = self.page.query_selector("nav.global-nav")
        feed_id = self.page.query_selector("#global-nav")
        return nav is not None or feed_id is not None

    def save_state(self) -> None:
        """Save browser cookies/storage to disk for reuse."""
        storage_dir = Path("data/browser_state")
        storage_dir.mkdir(parents=True, exist_ok=True)
        self._context.storage_state(path=str(storage_dir / "state.json"))
        logger.info("Browser state saved")

    def close(self) -> None:
        """Save state and close the browser."""
        if self._context:
            self.save_state()
        if self._browser:
            self._browser.close()
        if self._playwright:
            self._playwright.stop()
        logger.info("Browser closed")
