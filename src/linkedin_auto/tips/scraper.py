

import hashlib
import logging
from pathlib import Path

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


class TipScraper:
    """Opens a real browser via Playwright to fetch and extract article text."""

    def __init__(self, cache_dir: str = "data/cache", headless: bool = False):
        self._cache_dir = Path(cache_dir)
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._headless = headless

    def scrape(self, url: str) -> str:
        """Open URL in a browser and return cleaned article text.

        Caches rendered HTML to avoid re-fetching.
        """
        cached = self._get_cached(url)
        if cached:
            logger.info("Using cached HTML for %s", url)
            html = cached
        else:
            logger.info("Opening browser for %s", url)
            html = self._fetch_with_browser(url)
            self._save_cache(url, html)

        return self._extract_text(html)

    def _fetch_with_browser(self, url: str) -> str:
        """Launch browser, navigate to URL, wait for content, return HTML."""
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=self._headless,
                channel="msedge",
                args=[
                    "--disable-gpu",
                    "--disable-gpu-compositing",
                    "--disable-gpu-rasterization",
                    "--disable-accelerated-2d-canvas",
                    "--disable-software-rasterizer",
                    "--use-gl=swiftshader",
                    "--force-device-scale-factor=1",
                    "--high-dpi-support=1",
                ]
            )
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(url, wait_until="networkidle", timeout=60000)
            page.pause() 
            page.wait_for_selector("body", state="visible", timeout=10000)
            scroll_height = page.evaluate("document.body.scrollHeight")
            for i in range(0, scroll_height, 300):
                page.evaluate(f"window.scrollTo(0, {i})")
                page.wait_for_timeout(200)
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(3000)
            html = page.content()
            browser.close()
        return html

    def _extract_text(self, html: str) -> str:
        """Parse HTML and extract main article content."""
        soup = BeautifulSoup(html, "lxml")

        # Remove non-content elements
        for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "iframe"]):
            tag.decompose()

        # Try to find the main article body
        article = (
            soup.find("article")
            or soup.find("main")
            or soup.find("div", class_="article-body")
            or soup.find("div", class_="post-content")
            or soup.find("div", {"role": "main"})
            or soup.body
        )

        if article is None:
            return ""

        # Get text with paragraph separation
        paragraphs = article.find_all(["p", "li", "h1", "h2", "h3", "h4"])
        if paragraphs:
            return "\n\n".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))

        return article.get_text(separator="\n", strip=True)

    def _cache_key(self, url: str) -> str:
        return hashlib.md5(url.encode()).hexdigest()

    def _get_cached(self, url: str) -> str | None:
        path = self._cache_dir / f"{self._cache_key(url)}.html"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    def _save_cache(self, url: str, html: str) -> None:
        path = self._cache_dir / f"{self._cache_key(url)}.html"
        path.write_text(html, encoding="utf-8")