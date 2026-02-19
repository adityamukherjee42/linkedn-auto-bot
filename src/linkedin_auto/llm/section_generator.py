"""RAG-based content generator: career data + tips → polished LinkedIn sections."""

import logging

from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.llm.prompts import load_prompt
from linkedin_auto.schema.models import GeneratedSection, LinkedInSection
from linkedin_auto.vectorstore.faiss_store import FaissStore

logger = logging.getLogger(__name__)

TOP_K_CAREER = 10
TOP_K_TIPS = 5


class SectionGenerator:
    """Generates LinkedIn section content using RAG over career data and tips."""

    def __init__(
        self,
        client: OllamaClient,
        model: str,
        career_store: FaissStore,
        tips_store: FaissStore,
    ):
        self._client = client
        self._model = model
        self._career_store = career_store
        self._tips_store = tips_store
        self._prompt_template = load_prompt("generate_section")

    def generate(self, section: LinkedInSection) -> GeneratedSection | None:
        """Generate content for a single LinkedIn section.

        Returns None if no career data exists for this section.
        """
        # 1. Retrieve career chunks for this section
        career_results = self._career_store.search_by_section(
            query=f"LinkedIn {section.value} section content",
            section=section.value,
            top_k=TOP_K_CAREER,
        )

        if not career_results:
            logger.info("No career data for section '%s', skipping", section.value)
            return None

        # 2. Build a query from career data to find relevant tips
        career_summary = " ".join(r["text"][:200] for r in career_results[:3])
        tip_results = self._tips_store.search_by_section(
            query=f"{section.value}: {career_summary}",
            section=section.value,
            top_k=TOP_K_TIPS,
        )

        # 3. Format context strings
        career_context = self._format_career_context(career_results)
        tip_context = self._format_tip_context(tip_results)

        # 4. Build the prompt and call the LLM
        prompt = self._prompt_template.format(
            section=section.value,
            career_context=career_context,
            tip_context=tip_context,
        )

        logger.info(
            "Generating '%s' with %d career chunks + %d tips",
            section.value,
            len(career_results),
            len(tip_results),
        )

        content = self._client.chat(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )

        return GeneratedSection(
            section=section,
            content=content.strip(),
            career_chunks_used=len(career_results),
            tips_used=len(tip_results),
        )

    def generate_all(self) -> list[GeneratedSection]:
        """Generate content for every LinkedIn section that has career data."""
        results: list[GeneratedSection] = []
        for section in LinkedInSection:
            generated = self.generate(section)
            if generated:
                results.append(generated)
        return results

    def _format_career_context(self, results: list[dict]) -> str:
        """Format career search results into a readable context block."""
        parts = []
        for i, r in enumerate(results, 1):
            source = r.get("source_label", "unknown")
            confidence = r.get("confidence", 0)
            parts.append(f"[{i}] (source: {source}, confidence: {confidence:.0%})\n{r['text']}")
        return "\n\n".join(parts)

    def _format_tip_context(self, results: list[dict]) -> str:
        """Format tip search results into a readable context block."""
        if not results:
            return "No specific tips available for this section."
        parts = []
        for i, r in enumerate(results, 1):
            parts.append(f"[Tip {i}] {r['text']}")
        return "\n".join(parts)
