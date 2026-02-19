"""Configuration loading for linkedin-auto."""

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from linkedin_auto.schema.models import Config


def load_config(config_path: str = "config.yaml") -> Config:
    """Load config from YAML file and overlay environment variables."""
    load_dotenv()

    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_file) as f:
        raw = yaml.safe_load(f)

    # Overlay sensitive values from environment
    if "linkedin" not in raw:
        raw["linkedin"] = {}
    if os.getenv("LINKEDIN_USERNAME"):
        raw["linkedin"]["username"] = os.getenv("LINKEDIN_USERNAME")
    if os.getenv("LINKEDIN_PASSWORD"):
        raw["linkedin"]["password"] = os.getenv("LINKEDIN_PASSWORD")
    if os.getenv("OLLAMA_HOST"):
        raw.setdefault("ollama", {})["host"] = os.getenv("OLLAMA_HOST")

    return Config(**raw)
