"""Ingestion pipeline: detect input type → extract text → classify → store in FAISS."""

import logging
from datetime import datetime, timezone
from pathlib import Path

from linkedin_auto.ingest.classifier import CareerClassifier
from linkedin_auto.ingest.image_reader import is_image, read_image
from linkedin_auto.ingest.pdf_parser import extract_pdf_images, extract_pdf_text
from linkedin_auto.ingest.text_reader import chunk_text, read_text_file
from linkedin_auto.ingest.url_reader import read_url
from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.schema.models import ClassifiedChunk, InputType, RawInput
from linkedin_auto.vectorstore.faiss_store import FaissStore

logger = logging.getLogger(__name__)


def detect_input_type(source: str) -> InputType:
    """Determine whether a source is a PDF, image, URL, or text file."""
    if source.startswith("http://") or source.startswith("https://"):
        return InputType.URL

    path = Path(source)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return InputType.PDF
    if is_image(source):
        return InputType.IMAGE
    return InputType.TEXT


class IngestionPipeline:
    """Orchestrates: detect type → extract text → classify → embed → store."""

    def __init__(
        self,
        client: OllamaClient,
        classifier: CareerClassifier,
        vector_store: FaissStore,
        vision_model: str = "llama3.2-vision",
    ):
        self._client = client
        self._classifier = classifier
        self._store = vector_store
        self._vision_model = vision_model

    def ingest(self, source: str) -> list[ClassifiedChunk]:
        """Process a single source end-to-end. Returns classified chunks."""
        input_type = detect_input_type(source)
        label = Path(source).name if input_type != InputType.URL else source
        logger.info("Ingesting %s (type: %s)", label, input_type.value)

        raw = RawInput(source=source, input_type=input_type)

        # 1. Extract raw text
        raw.raw_text = self._extract(raw)
        if not raw.raw_text:
            logger.warning("No text extracted from %s", source)
            return []

        # 2. Chunk the text
        chunks = chunk_text(raw.raw_text)
        logger.info("Split into %d chunks", len(chunks))

        # 3. Classify each chunk
        classified = self._classifier.classify_batch(chunks, source_label=label)

        # 4. Store in FAISS
        self._store_chunks(classified)

        return classified

    def ingest_many(self, sources: list[str]) -> list[ClassifiedChunk]:
        """Process multiple sources. Returns all classified chunks."""
        all_chunks: list[ClassifiedChunk] = []
        for source in sources:
            chunks = self.ingest(source)
            all_chunks.extend(chunks)
        return all_chunks

    def _extract(self, raw: RawInput) -> str:
        """Extract text from the raw input based on its type."""
        if raw.input_type == InputType.TEXT:
            return read_text_file(raw.source)

        if raw.input_type == InputType.PDF:
            text = extract_pdf_text(raw.source)
            # Also extract and describe any embedded images
            images = extract_pdf_images(raw.source)
            for img_path in images:
                desc = read_image(self._client, self._vision_model, img_path)
                text += f"\n\n[Image description: {desc}]"
            return text

        if raw.input_type == InputType.IMAGE:
            return read_image(self._client, self._vision_model, raw.source)

        if raw.input_type == InputType.URL:
            return read_url(raw.source)

        return ""

    def _store_chunks(self, chunks: list[ClassifiedChunk]) -> None:
        """Embed and store classified chunks in the FAISS career_data index."""
        if not chunks:
            return

        texts = [c.text for c in chunks]
        metadatas = [
            {
                "section": c.section.value,
                "confidence": c.confidence,
                "source_label": c.source_label,
                "summary": c.summary,
                "ingested_at": datetime.now(timezone.utc).isoformat(),
            }
            for c in chunks
        ]

        self._store.add(texts, metadatas)
        self._store.save()
        logger.info("Stored %d chunks in career_data index", len(chunks))
