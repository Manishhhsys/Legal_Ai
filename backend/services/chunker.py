import re
import tiktoken

ENCODING = tiktoken.get_encoding("cl100k_base")

TARGET_TOKENS = 512
MAX_TOKENS = 768
OVERLAP_TOKENS = 50

# Regex patterns for legal section headings
SECTION_PATTERNS = [
    r"^(?:CHAPTER|PART|SCHEDULE)\s+[IVXLCDM\d]+",   # CHAPTER IV, PART II
    r"^Section\s+\d+[A-Za-z]?\b",                    # Section 302, Section 6A
    r"^\d+[A-Za-z]?\.\s+[A-Z]",                      # 1. Definitions, 6A. Short title
    r"^[A-Z][A-Z\s]{4,}$",                            # ALL CAPS headings
]
SECTION_RE = re.compile("|".join(SECTION_PATTERNS), re.MULTILINE)


def _count_tokens(text: str) -> int:
    return len(ENCODING.encode(text))


def _split_into_sections(text: str) -> list[tuple[str, str]]:
    """
    Split text by detected legal headings.
    Returns list of (section_title, section_text) tuples.
    """
    matches = list(SECTION_RE.finditer(text))
    if not matches:
        return [("", text)]

    sections = []
    for i, match in enumerate(matches):
        title = match.group(0).strip()
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        sections.append((title, body))

    # Capture any text before first heading
    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.insert(0, ("", preamble))

    return sections


def _split_by_paragraph(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]


def _encode(text: str) -> list[int]:
    return ENCODING.encode(text)


def _decode(tokens: list[int]) -> str:
    return ENCODING.decode(tokens)


def _window_chunks(tokens: list[int], section_title: str, source_file: str, page_num: int, base_index: int) -> list[dict]:
    """Sliding window over a token list, respecting TARGET/MAX limits with OVERLAP."""
    chunks = []
    start = 0
    idx = base_index

    while start < len(tokens):
        end = min(start + TARGET_TOKENS, len(tokens))
        chunk_tokens = tokens[start:end]
        text = _decode(chunk_tokens)

        chunks.append({
            "text": text,
            "metadata": {
                "source_file": source_file,
                "chunk_index": idx,
                "section_title": section_title,
                "page_num": page_num,
            },
        })
        idx += 1

        if end >= len(tokens):
            break
        start = end - OVERLAP_TOKENS

    return chunks


def chunk(parsed: dict) -> list[dict]:
    """
    Chunk a parsed PDF document into overlapping token windows.

    Args:
        parsed: output from pdf_parser.parse()

    Returns:
        List of {text, metadata} dicts.
    """
    source_file = parsed["metadata"]["filename"]
    all_chunks: list[dict] = []
    chunk_index = 0

    # Work page-by-page so we can attach page_num metadata
    for page in parsed["pages"]:
        page_num = page["page_num"]
        page_text = page["text"].strip()
        if not page_text:
            continue

        sections = _split_into_sections(page_text)

        for section_title, section_text in sections:
            if not section_text:
                continue

            section_tokens = _encode(section_text)

            if len(section_tokens) <= MAX_TOKENS:
                # Fits in a single chunk
                all_chunks.append({
                    "text": section_text,
                    "metadata": {
                        "source_file": source_file,
                        "chunk_index": chunk_index,
                        "section_title": section_title,
                        "page_num": page_num,
                    },
                })
                chunk_index += 1
            else:
                # Sliding window over the section
                new_chunks = _window_chunks(
                    section_tokens, section_title, source_file, page_num, chunk_index
                )
                all_chunks.extend(new_chunks)
                chunk_index += len(new_chunks)

    return all_chunks
