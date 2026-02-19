"""Extract text and images from PDF files using pymupdf4llm."""

import logging
from pathlib import Path

import pymupdf4llm
import pymupdf

logger = logging.getLogger(__name__)


def extract_pdf_text(path: str) -> str:
    """Convert a PDF to markdown text using pymupdf4llm."""
    md_text = pymupdf4llm.to_markdown(path)
    logger.info("Extracted %d chars of markdown from %s", len(md_text), path)
    return md_text.strip()


def extract_pdf_images(path: str, output_dir: str = "data/uploads") -> list[str]:
    """Extract embedded images from a PDF and save them to disk.

    Returns list of saved image file paths.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(path)
    saved: list[str] = []
    pdf_name = Path(path).stem

    for page_num in range(len(doc)):
        page = doc[page_num]
        images = page.get_images(full=True)

        for img_idx, img_info in enumerate(images):
            xref = img_info[0]
            base_image = doc.extract_image(xref)
            ext = base_image["ext"]
            image_bytes = base_image["image"]

            img_path = out / f"{pdf_name}_p{page_num + 1}_img{img_idx + 1}.{ext}"
            img_path.write_bytes(image_bytes)
            saved.append(str(img_path))

    doc.close()
    logger.info("Extracted %d images from %s", len(saved), path)
    return saved
