"""Extract and categorize individual tips from scraped article text."""

import json
import logging

from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.llm.prompts import load_prompt
from linkedin_auto.schema.models import Tip

logger = logging.getLogger(__name__)


class TipProcessor:
    """Uses gpt-oss to extract structured tips from raw article text."""

    def __init__(self, llm_client: OllamaClient, model_name: str = "gpt-oss"):
        self._client = llm_client
        self._model = model_name

    def process(self, raw_text: str, source_url: str) -> list[Tip]:
        """Extract individual tips from article text.

        Sends text to gpt-oss which returns a JSON array of tips,
        each tagged with relevant LinkedIn sections and a theme.
        """
        prompt = load_prompt("extract_tips").format(article_text=raw_text)

        response = self._client.chat(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )

        tips = self._parse_response(response, source_url)
        logger.info("Extracted %d tips from %s", len(tips), source_url)
        return tips

    def _parse_response(self, response: str, source_url: str) -> list[Tip]:
        """Parse LLM JSON response into Tip objects."""
        # Strip markdown code fences if present
        text = response.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        try:
            items = json.loads(text)
        except json.JSONDecodeError:
            logger.error("Failed to parse LLM response as JSON: %s", text[:200])
            return []

        tips = []
        for item in items:
            try:
                tips.append(
                    Tip(
                        text=item["text"],
                        sections=item.get("sections", []),
                        theme=item.get("theme", "general"),
                        source_url=source_url,
                    )
                )
            except (KeyError, TypeError) as e:
                logger.warning("Skipping malformed tip entry: %s", e)

        return tips
