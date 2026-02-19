"""Manage tip sources: scrape, process, and store in FAISS."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from linkedin_auto.schema.models import Tip, TipSource
from linkedin_auto.tips.scraper import TipScraper
from linkedin_auto.tips.tip_processor import TipProcessor
from linkedin_auto.vectorstore.faiss_store import FaissStore

logger = logging.getLogger(__name__)

SOURCES_FILE = "data/tip_sources.json"


class TipManager:
    """Orchestrates the full tip pipeline: scrape → process → embed → store."""

    def __init__(
        self,
        scraper: TipScraper,
        processor: TipProcessor,
        vector_store: FaissStore,
        sources_file: str = SOURCES_FILE,
    ):
        self._scraper = scraper
        self._processor = processor
        self._store = vector_store
        self._sources_file = Path(sources_file)
        self._sources: list[TipSource] = self._load_sources()

    def add_source(self, url: str) -> int:
        """Scrape a URL, extract tips, embed and store them. Returns tip count."""
        raw_text = self._scraper.scrape(url)
        if not raw_text.strip():
            logger.warning("No text extracted from %s", url)
            return 0

        tips = self._processor.process(raw_text, source_url=url)
        if not tips:
            logger.warning("No tips extracted from %s", url)
            return 0

        self._store_tips(tips)
        self._store.save()

        # Update source registry
        now = datetime.now(timezone.utc).isoformat()
        existing = next((s for s in self._sources if s.url == url), None)
        if existing:
            existing.tip_count = len(tips)
            existing.last_scraped = now
        else:
            self._sources.append(TipSource(url=url, tip_count=len(tips), last_scraped=now))
        self._save_sources()

        logger.info("Added %d tips from %s", len(tips), url)
        return len(tips)

    def refresh_all(self) -> int:
        """Re-scrape all registered sources and rebuild the tips index."""
        self._store.clear()
        total = 0

        for source in self._sources:
            try:
                raw_text = self._scraper.scrape(source.url)
                if not raw_text.strip():
                    continue
                tips = self._processor.process(raw_text, source_url=source.url)
                self._store_tips(tips)
                source.tip_count = len(tips)
                source.last_scraped = datetime.now(timezone.utc).isoformat()
                total += len(tips)
            except Exception as e:
                logger.error("Failed to refresh %s: %s", source.url, e)

        self._store.save()
        self._save_sources()
        logger.info("Refreshed all sources: %d total tips", total)
        return total

    def list_sources(self) -> list[TipSource]:
        """Return all registered tip sources."""
        return list(self._sources)

    def _store_tips(self, tips: list[Tip]) -> None:
        """Embed and add tips to the FAISS store."""
        texts = [t.text for t in tips]
        metadatas = [
            {
                "sections": t.sections,
                "theme": t.theme,
                "source_url": t.source_url,
            }
            for t in tips
        ]
        self._store.add(texts, metadatas)

    def _load_sources(self) -> list[TipSource]:
        if self._sources_file.exists():
            with open(self._sources_file) as f:
                raw = json.load(f)
            return [TipSource(**s) for s in raw]
        return []

    def _save_sources(self) -> None:
        self._sources_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self._sources_file, "w") as f:
            json.dump([s.model_dump() for s in self._sources], f, indent=2)
