"""FAISS index management with JSON metadata sidecar."""

import json
import logging
from pathlib import Path
from typing import Callable

import faiss
import numpy as np

from linkedin_auto.vectorstore.embedder import OllamaEmbedder

logger = logging.getLogger(__name__)


class FaissStore:
    """Manages a single FAISS index with a parallel metadata store."""

    def __init__(self, index_path: str, meta_path: str, embedder: OllamaEmbedder):
        self._index_path = Path(index_path)
        self._meta_path = Path(meta_path)
        self._embedder = embedder
        self._index: faiss.IndexFlatIP | None = None
        self._metadata: dict[int, dict] = {}
        self._next_id: int = 0

    def initialize(self) -> None:
        """Create a new index or load existing one from disk."""
        if self._index_path.exists() and self._meta_path.exists():
            self.load()
        else:
            self._index = faiss.IndexFlatIP(self._embedder.dimension)
            self._metadata = {}
            self._next_id = 0
            logger.info("Created new FAISS index (dim=%d)", self._embedder.dimension)

    def add(self, texts: list[str], metadatas: list[dict]) -> list[int]:
        """Embed texts and add to the index. Returns assigned IDs."""
        if len(texts) != len(metadatas):
            raise ValueError("texts and metadatas must have the same length")

        vectors = self._embedder.embed(texts)
        ids = list(range(self._next_id, self._next_id + len(texts)))
        self._next_id += len(texts)

        self._index.add(vectors)

        for id_, text, meta in zip(ids, texts, metadatas):
            self._metadata[id_] = {"text": text, **meta}

        logger.info("Added %d vectors to index (total: %d)", len(texts), self._index.ntotal)
        return ids

    def search(
        self,
        query: str,
        top_k: int = 5,
        filter_fn: Callable[[dict], bool] | None = None,
    ) -> list[dict]:
        """Search the index. Returns top_k results with metadata and score."""
        query_vector = self._embedder.embed([query])
        # Fetch extra results if we need to post-filter
        fetch_k = top_k * 3 if filter_fn else top_k
        scores, indices = self._index.search(query_vector, min(fetch_k, self._index.ntotal))

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            meta = self._metadata.get(int(idx))
            if meta is None:
                continue
            if filter_fn and not filter_fn(meta):
                continue
            results.append({"id": int(idx), "score": float(score), **meta})
            if len(results) >= top_k:
                break

        return results

    def search_by_section(self, query: str, section: str, top_k: int = 5) -> list[dict]:
        """Search with a section metadata filter."""
        def section_filter(meta: dict) -> bool:
            meta_section = meta.get("section")
            meta_sections = meta.get("sections", [])
            return meta_section == section or section in meta_sections

        return self.search(query, top_k=top_k, filter_fn=section_filter)

    def save(self) -> None:
        """Persist index and metadata to disk."""
        self._index_path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(self._index_path))
        with open(self._meta_path, "w") as f:
            json.dump(
                {"next_id": self._next_id, "entries": {str(k): v for k, v in self._metadata.items()}},
                f,
                indent=2,
            )
        logger.info("Saved index (%d vectors) to %s", self._index.ntotal, self._index_path)

    def load(self) -> None:
        """Load index and metadata from disk."""
        self._index = faiss.read_index(str(self._index_path))
        with open(self._meta_path) as f:
            raw = json.load(f)
        self._next_id = raw.get("next_id", 0)
        self._metadata = {int(k): v for k, v in raw.get("entries", {}).items()}
        logger.info("Loaded index (%d vectors) from %s", self._index.ntotal, self._index_path)

    def clear(self) -> None:
        """Reset the index and metadata."""
        self._index = faiss.IndexFlatIP(self._embedder.dimension)
        self._metadata = {}
        self._next_id = 0
        logger.info("Cleared index")

    @property
    def total(self) -> int:
        """Number of vectors in the index."""
        return self._index.ntotal if self._index else 0
