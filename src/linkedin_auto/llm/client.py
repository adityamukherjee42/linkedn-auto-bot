

import base64
import logging
import time
from pathlib import Path
import ollama

logger = logging.getLogger(__name__)


class OllamaClient:
    """Thin wrapper around the Ollama Python SDK with retry logic."""

    def __init__(self, host: str = "http://localhost:11434", max_retries: int = 3):
        self._client = ollama.Client(host=host)
        self._max_retries = max_retries

    def _retry(self, fn, *args, **kwargs):
        """Execute a function with exponential backoff retry."""
        last_error = None
        for attempt in range(self._max_retries):
            try:
                return fn(*args, **kwargs)
            except (ollama.ResponseError, ConnectionError) as e:
                last_error = e
                wait = 2**attempt
                logger.warning(
                    "Ollama call failed (attempt %d/%d): %s. Retrying in %ds...",
                    attempt + 1,
                    self._max_retries,
                    e,
                    wait,
                )
                time.sleep(wait)
        raise last_error

    def chat(
        self,
        model: str,
        messages: list[dict],
        temperature: float = 0.7,
    ) -> str:
        """Send a chat completion request. Returns the assistant's response text."""
        response = self._retry(
            self._client.chat,
            model=model,
            messages=messages,
            options={"temperature": temperature},
        )
        return response["message"]["content"]

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts. Returns list of vectors."""
        response = self._retry(
            self._client.embed,
            model=model,
            input=texts,
        )
        return response["embeddings"]

    def vision(self, model: str, image_path: str, prompt: str) -> str:
        """Send an image + prompt to a vision model. Returns description text."""
        image_bytes = Path(image_path).read_bytes()
        image_b64 = base64.b64encode(image_bytes).decode("utf-8")

        response = self._retry(
            self._client.chat,
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                    "images": [image_b64],
                }
            ],
        )
        return response["message"]["content"]

    def list_models(self) -> list[str]:
        """List available models on the Ollama server."""
        response = self._client.list()
        return [m["name"] for m in response["models"]]
