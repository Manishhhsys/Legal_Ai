import re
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


def extract_case_header(pages: list[dict]) -> dict:
    """
    Extract case header metadata from the first 2 pages of an Indian court judgment.

    Returns a dict with these keys (empty string when not found):
        court           – e.g. "SUPREME COURT OF INDIA"
        case_number     – e.g. "CIVIL APPEAL NO. 4567 OF 2023"
        case_name       – e.g. "Ramesh Kumar vs. State of Bihar"
        bench           – e.g. "Justice A.S. Bopanna, Justice P.S. Narasimha"
        judgment_date   – e.g. "14 March 2024"
    """
    header_text = "\n".join(p["text"] for p in pages[:2])

    header: dict[str, str] = {
        "court": "",
        "case_number": "",
        "case_name": "",
        "bench": "",
        "judgment_date": "",
    }

    # ── Court name ──────────────────────────────────────────────────────────
    court_match = re.search(
        r"(?:IN\s+THE\s+)?"
        r"(SUPREME\s+COURT\s+OF\s+INDIA"
        r"|HIGH\s+COURT\s+OF\s+(?:JUDICATURE\s+AT\s+)?[\w\s]+?"
        r"|NATIONAL\s+CONSUMER\s+DISPUTES\s+REDRESSAL\s+COMMISSION"
        r"|NATIONAL\s+COMPANY\s+LAW\s+(?:APPELLATE\s+)?TRIBUNAL)",
        header_text,
        re.IGNORECASE,
    )
    if court_match:
        header["court"] = re.sub(r"\s+", " ", court_match.group(1)).strip()

    # ── Case / appeal number ─────────────────────────────────────────────────
    case_num_match = re.search(
        r"((?:CIVIL|CRIMINAL|WRIT|SPECIAL\s+LEAVE|SLP|TRANSFER|CONTEMPT|"
        r"ARBITRATION|MATRIMONIAL|COMPANY|COMPANY\s+APPEAL|REVIEW|CURATIVE)"
        r"[\s\w()./&-]+?NO(?:S)?\.?\s*\d+[\s\w/,.-]*?(?:OF|\/)\s*\d{4})",
        header_text,
        re.IGNORECASE,
    )
    if case_num_match:
        header["case_number"] = re.sub(r"\s+", " ", case_num_match.group(1)).strip()

    # ── Parties / case name ──────────────────────────────────────────────────
    # Pattern 1: "[Name] ... Appellant(s)/Petitioner(s) VERSUS [Name] ... Respondent(s)"
    vs_match = re.search(
        r"([A-Z][A-Za-z\s&.,()'-]{2,60?}?)"        # appellant name
        r"(?:\s*\.{2,}|\s*\n+)\s*"                  # dots or newlines
        r"(?:Appellant|Petitioner|Plaintiff|Claimant)s?"
        r".{0,200}?"                                 # anything in between
        r"(?:VERSUS|Versus|Vs\.?|V/S|V\.)\s*\n?"
        r"\s*([A-Z][A-Za-z\s&.,()'-]{2,60?}?)"      # respondent name
        r"(?:\s*\.{2,}|\s*\n+)\s*"
        r"(?:Respondent|Defendant|Opposite\s+Party)",
        header_text,
        re.DOTALL | re.IGNORECASE,
    )
    if vs_match:
        appellant = re.sub(r"\s+", " ", vs_match.group(1)).strip().rstrip(",.")
        respondent = re.sub(r"\s+", " ", vs_match.group(2)).strip().rstrip(",.")
        header["case_name"] = f"{appellant} vs. {respondent}"

    # Pattern 2: Simple "X v. Y" on a single line (fallback)
    if not header["case_name"]:
        simple_vs = re.search(
            r"^([A-Z][A-Za-z\s&.,()'-]{3,50}?)\s+(?:v\.|vs\.?|versus)\s+"
            r"([A-Z][A-Za-z\s&.,()'-]{3,50}?)$",
            header_text,
            re.MULTILINE | re.IGNORECASE,
        )
        if simple_vs:
            header["case_name"] = (
                f"{simple_vs.group(1).strip()} vs. {simple_vs.group(2).strip()}"
            )

    # ── Bench ────────────────────────────────────────────────────────────────
    # "HON'BLE MR./MRS./MS. JUSTICE [Name]"
    bench_names = re.findall(
        r"HON'?BLE\s+(?:THE\s+)?(?:CHIEF\s+JUSTICE|MR\.?|MRS\.?|MS\.?|DR\.?)?\s*"
        r"(?:JUSTICE\s+)?([A-Z][A-Za-z\s.]{3,40}?)(?=\n|,\s*J\.|HON'?BLE|$)",
        header_text,
        re.IGNORECASE,
    )
    if bench_names:
        header["bench"] = ", ".join(
            re.sub(r"\s+", " ", n).strip().rstrip(",;") for n in bench_names[:3]
        )

    # ── Judgment date ────────────────────────────────────────────────────────
    date_match = re.search(
        r"(?:DATE(?:D)?(?:\s+OF\s+(?:JUDGMENT|ORDER|PRONOUNCEMENT))?|"
        r"PRONOUNCED\s+ON|ORDER\s+DATED?|JUDGMENT\s+DATED?)\s*:?\s*"
        r"(\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|"
        r"July|August|September|October|November|December)\s+\d{4}"
        r"|\d{1,2}[./-]\d{1,2}[./-]\d{4})",
        header_text,
        re.IGNORECASE,
    )
    if date_match:
        header["judgment_date"] = date_match.group(1).strip()

    return header
