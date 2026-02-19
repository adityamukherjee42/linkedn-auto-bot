"""Read and chunk plain text files."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

MAX_CHUNK_CHARS = 1500
OVERLAP_CHARS = 200


def read_text_file(path: str) -> str:
    """Read a plain text file and return its contents."""
    text = Path(path).read_text(encoding="utf-8")
    logger.info("Read text file %s (%d chars)", path, len(text))
    return text.strip()


def chunk_text(text: str, max_chars: int = MAX_CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Split text into overlapping chunks by paragraph boundaries.

    Tries to split on double-newlines first, falls back to hard split.
    """
    if len(text) <= max_chars:
        return [text]

    paragraphs = text.split("\n\n")
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}" if current else para
        else:
            if current:
                chunks.append(current)
            # If a single paragraph exceeds max, hard-split it
            if len(para) > max_chars:
                for i in range(0, len(para), max_chars - overlap):
                    chunks.append(para[i : i + max_chars])
                current = ""
            else:
                current = para

    if current:
        chunks.append(current)

    logger.info("Chunked text into %d pieces", len(chunks))
    return chunks
