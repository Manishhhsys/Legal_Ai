import fitz  # PyMuPDF
from pathlib import Path


HEADING_FONT_SIZE_THRESHOLD = 14.0


def parse(file_path: str | Path) -> dict:
    """
    Parse a PDF and return structured text with headings and metadata.

    Returns:
        {
            "pages": [{"page_num": int, "text": str, "headings": [str]}],
            "full_text": str,
            "metadata": {"page_count": int, "filename": str, "is_scanned": bool}
        }

    Raises:
        ValueError: if the PDF appears to be scanned (no extractable text).
    """
    file_path = Path(file_path)
    doc = fitz.open(str(file_path))

    pages = []
    full_text_parts = []
    total_chars = 0

    for page in doc:
        page_text = page.get_text("text")
        total_chars += len(page_text.strip())

        # Extract headings by font size
        headings = []
        blocks = page.get_text("dict")["blocks"]
        for block in blocks:
            if block.get("type") != 0:  # type 0 = text block
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    if span.get("size", 0) > HEADING_FONT_SIZE_THRESHOLD and span.get("text", "").strip():
                        text = span["text"].strip()
                        if text not in headings:
                            headings.append(text)

        pages.append({
            "page_num": page.number + 1,
            "text": page_text,
            "headings": headings,
        })
        full_text_parts.append(page_text)

    doc.close()

    # Scanned PDF detection: fewer than 10 chars per page on average
    avg_chars_per_page = total_chars / max(len(pages), 1)
    if avg_chars_per_page < 10:
        raise ValueError(
            f"'{file_path.name}' appears to be a scanned PDF with no extractable text. "
            "Please use an OCR-processed version before uploading."
        )

    full_text = "\n".join(full_text_parts)

    return {
        "pages": pages,
        "full_text": full_text,
        "metadata": {
            "page_count": len(pages),
            "filename": file_path.name,
            "is_scanned": False,
        },
    }
