

from pathlib import Path

from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.schema.models import FaissConfig
from linkedin_auto.vectorstore.embedder import OllamaEmbedder
from linkedin_auto.vectorstore.faiss_store import FaissStore


class IndexRegistry:
    """Manages the career_data and tips FAISS indexes."""

    def __init__(self, faiss_config: FaissConfig, ollama_client: OllamaClient, embedding_model: str):
        self._config = faiss_config
        self._embedder = OllamaEmbedder(client=ollama_client, model_name=embedding_model)
        index_dir = Path(faiss_config.index_dir)

        self._career = FaissStore(
            index_path=str(index_dir / f"{faiss_config.career_index_name}.index"),
            meta_path=str(index_dir / f"{faiss_config.career_index_name}_meta.json"),
            embedder=self._embedder,
        )
        self._tips = FaissStore(
            index_path=str(index_dir / f"{faiss_config.tips_index_name}.index"),
            meta_path=str(index_dir / f"{faiss_config.tips_index_name}_meta.json"),
            embedder=self._embedder,
        )

    def initialize(self) -> None:
        """Create or load both indexes."""
        self._career.initialize()
        self._tips.initialize()

    @property
    def career_data(self) -> FaissStore:
        return self._career

    @property
    def tips(self) -> FaissStore:
        return self._tips

    @property
    def embedder(self) -> OllamaEmbedder:
        return self._embedder
