"""Classify career text chunks into LinkedIn sections using Ollama."""

import json
import logging

from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.llm.prompts import load_prompt
from linkedin_auto.schema.models import ClassifiedChunk, LinkedInSection

logger = logging.getLogger(__name__)

# Fallback if model returns an unrecognized section name
SECTION_ALIASES = {
    "work experience": "experience",
    "work": "experience",
    "jobs": "experience",
    "summary": "about",
    "bio": "about",
    "certs": "certifications",
    "licenses": "certifications",
    "accomplishments": "achievements",
    "honors": "achievements",
    "awards": "achievements",
    "skill": "skills",
    "project": "projects",
    "cert": "certifications",
}


class CareerClassifier:
    """Classifies text chunks into LinkedIn sections via an LLM."""

    def __init__(self, client: OllamaClient, model: str):
        self._client = client
        self._model = model
        self._prompt_template = load_prompt("classify_career_chunk")

    def classify(self, text: str, source_label: str) -> ClassifiedChunk:
        """Classify a single text chunk. Returns a ClassifiedChunk."""
        prompt = self._prompt_template.format(text=text)

        response = self._client.chat(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )

        parsed = self._parse_response(response)

        return ClassifiedChunk(
            text=text,
            section=parsed["section"],
            confidence=parsed["confidence"],
            source_label=source_label,
            summary=parsed["summary"],
        )

    def classify_batch(self, chunks: list[str], source_label: str) -> list[ClassifiedChunk]:
        """Classify multiple text chunks sequentially."""
        results = []
        for i, chunk in enumerate(chunks):
            logger.info("Classifying chunk %d/%d from %s", i + 1, len(chunks), source_label)
            result = self.classify(chunk, source_label)
            results.append(result)
            logger.info("  → %s (%.0f%%)", result.section.value, result.confidence * 100)
        return results

    def _parse_response(self, response: str) -> dict:
        """Extract JSON from the LLM response."""
        # Try to find JSON in the response (model may wrap it in markdown)
        text = response.strip()
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0]
        elif "```" in text:
            text = text.split("```")[1].split("```")[0]

        try:
            data = json.loads(text.strip())
        except json.JSONDecodeError:
            logger.warning("Failed to parse classifier response as JSON: %s", response[:200])
            return {
                "section": LinkedInSection.ABOUT,
                "confidence": 0.3,
                "summary": "Could not parse LLM response, defaulting to about section.",
            }

        # Normalize the section name
        raw_section = data.get("section", "about").lower().strip()
        raw_section = SECTION_ALIASES.get(raw_section, raw_section)

        try:
            section = LinkedInSection(raw_section)
        except ValueError:
            logger.warning("Unknown section '%s', defaulting to about", raw_section)
            section = LinkedInSection.ABOUT

        confidence = float(data.get("confidence", 0.5))
        confidence = max(0.0, min(1.0, confidence))

        summary = data.get("summary", "")

        return {"section": section, "confidence": confidence, "summary": summary}
