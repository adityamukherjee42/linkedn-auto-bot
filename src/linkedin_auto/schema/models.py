"""Configuration schema models."""

from enum import Enum

from pydantic import BaseModel, Field


class OllamaConfig(BaseModel):
    host: str = "http://localhost:11434"
    reasoning_model: str = "gpt-oss"
    vision_model: str = "llama3.2-vision"
    embedding_model: str = "nomic-embed-text"


class LinkedInConfig(BaseModel):
    profile_url: str
    cookie_file: str | None = None
    username: str | None = None
    password: str | None = None


class SeleniumConfig(BaseModel):
    headless: bool = False
    implicit_wait: int = 10
    human_delay_min: float = 1.0
    human_delay_max: float = 3.5


class FaissConfig(BaseModel):
    index_dir: str = "data/faiss_indexes"
    career_index_name: str = "career_data"
    tips_index_name: str = "tips"


class Config(BaseModel):
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    linkedin: LinkedInConfig
    selenium: SeleniumConfig = Field(default_factory=SeleniumConfig)
    faiss: FaissConfig = Field(default_factory=FaissConfig)
    tip_sources: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Ingestion models
# ---------------------------------------------------------------------------


class InputType(str, Enum):
    PDF = "pdf"
    IMAGE = "image"
    URL = "url"
    TEXT = "text"


class LinkedInSection(str, Enum):
    HEADLINE = "headline"
    ABOUT = "about"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    SKILLS = "skills"
    CERTIFICATIONS = "certifications"
    PROJECTS = "projects"
    ACHIEVEMENTS = "achievements"


class RawInput(BaseModel):
    """A single user-provided career source before processing."""

    source: str  # file path or URL
    input_type: InputType
    raw_text: str | None = None  # populated after extraction


class ClassifiedChunk(BaseModel):
    """A piece of career text classified into a LinkedIn section."""

    text: str
    section: LinkedInSection
    confidence: float = Field(ge=0.0, le=1.0)
    source_label: str  # e.g. "resume.pdf", "portfolio.com"
    summary: str  # one-line explanation of why it maps to this section


# ---------------------------------------------------------------------------
# Content generation models
# ---------------------------------------------------------------------------


class GeneratedSection(BaseModel):
    """A generated LinkedIn section ready for review."""

    section: LinkedInSection
    content: str  # the polished LinkedIn text
    career_chunks_used: int  # how many career chunks fed into generation
    tips_used: int  # how many tips fed into generation


# ---------------------------------------------------------------------------
# Tip models
# ---------------------------------------------------------------------------


class Tip(BaseModel):
    """A single actionable LinkedIn tip extracted from a web article."""

    text: str
    sections: list[str]  # LinkedIn sections this tip applies to
    theme: str  # e.g. "keyword_optimization", "quantifying_achievements"
    source_url: str


class TipSource(BaseModel):
    """A registered tip source URL with scrape metadata."""

    url: str
    tip_count: int = 0
    last_scraped: str | None = None
