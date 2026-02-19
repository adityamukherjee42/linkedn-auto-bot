import numpy as np

from linkedin_auto.llm.client import OllamaClient


class OllamaEmbedder:
    """Generate and normalize text embeddings via Ollama."""

    def __init__(self, client: OllamaClient, model_name: str = "nomic-embed-text"):
        self._client = client
        self._model = model_name
        self._dimension: int | None = None

    @property
    def dimension(self) -> int:
        """Return embedding dimension, probing the model on first call."""
        if self._dimension is None:
            sample = self.embed(["test"])
            self._dimension = len(sample[0])
        return self._dimension

    def embed(self, texts: list[str]) -> np.ndarray:
        """Embed a list of texts. Returns L2-normalized vectors as numpy array."""
        raw = self._client.embed(model=self._model, texts=texts)
        vectors = np.array(raw, dtype=np.float32)
        # L2-normalize so inner product == cosine similarity
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1  # avoid division by zero
        vectors /= norms
        return vectors
