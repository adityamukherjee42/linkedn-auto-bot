"""Fetch and extract text from URLs using the Playwright-based scraper."""

import logging

from linkedin_auto.tips.scraper import TipScraper

logger = logging.getLogger(__name__)


def read_url(url: str, cache_dir: str = "data/cache") -> str:
    """Open a URL in a browser and return the extracted text content.

    Reuses the TipScraper which handles Playwright, caching, and text extraction.
    """
    scraper = TipScraper(cache_dir=cache_dir)
    text = scraper.scrape(url)
    logger.info("Extracted %d chars from URL %s", len(text), url)
    return text
