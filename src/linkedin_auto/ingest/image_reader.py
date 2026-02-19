"""Extract career information from images using Ollama vision model."""

import logging

from linkedin_auto.llm.client import OllamaClient
from linkedin_auto.llm.prompts import load_prompt

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def is_image(path: str) -> bool:
    """Check if a file path looks like a supported image."""
    from pathlib import Path
    return Path(path).suffix.lower() in SUPPORTED_EXTENSIONS


def read_image(client: OllamaClient, model: str, image_path: str) -> str:
    """Send an image to the vision model and get career-relevant text back."""
    prompt = load_prompt("describe_career_image")
    description = client.vision(model=model, image_path=image_path, prompt=prompt)
    logger.info("Vision model described %s (%d chars)", image_path, len(description))
    return description.strip()
