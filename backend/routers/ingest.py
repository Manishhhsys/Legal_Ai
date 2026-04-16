import re
import uuid
import tempfile
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, BackgroundTasks, HTTPException
from pydantic import BaseModel

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import pdf_parser, chunker, embedder, kanoon_tool
import config
from db.chroma_client import get_or_create_collection
from config import COLLECTION_CASE_DOCS

router = APIRouter()

UPSERT_BATCH = 100

# ── Legal document validation ─────────────────────────────────────────────
#
# Two-tier keyword scoring:
#   HIGH-specificity  (score ×3) — virtually never appear in non-legal documents
#   MEDIUM-specificity (score ×1) — legal but also found in general writing
#
# A document passes when its TOTAL SCORE ≥ 8, which requires roughly:
#   - 3 high-specificity words alone, OR
#   - 2 high + 2 medium, OR
#   - 1 high + 5 medium, OR
#   - 8 medium words (very hard without legal context)
#
# Additionally, ANY ONE of the regex patterns is treated as a guaranteed pass
# (case numbers, court name in header, party lines with "vs." etc.)
# ─────────────────────────────────────────────────────────────────────────

_HIGH = [
    "petitioner", "respondent", "fir", "first information report",
    "crpc", "ipc", "bnss", "bns", "bsa",
    "charge sheet", "chargesheet", "bail application",
    "writ petition", "suo motu", "suo-motu",
    "coram", "hon'ble", "honble",
    "magistrate", "sessions court", "sessions judge",
    "high court", "supreme court",
    "anticipatory bail", "regular bail",
    "complainant", "accused person",
    "acquittal", "conviction", "remand",
    "cognizable", "non-cognizable",
    "challan", "vakalatnama", "affidavit",
]

_MEDIUM = [
    "accused", "bail", "judgment", "judgement",
    "plaintiff", "defendant", "writ",
    "tribunal", "magistrate", "sessions",
    "district court", "appeal", "appellate",
    "exhibit", "evidence", "witness",
    "decree", "legal notice", "injunction",
    "arbitration", "advocate", "counsel",
    "criminal", "civil suit", "conviction",
    "respondent", "petitioner",
    "versus", "v/s",
]

# Regex patterns that alone guarantee acceptance
_LEGAL_PATTERNS = [
    # Case / appeal / petition numbers  e.g. "Civil Appeal No. 1234 of 2024"
    re.compile(
        r"(civil|criminal|writ|slp|crp|crl|mat|fa|sa|rsa|wp|mc|cw|arb)"
        r"[\s.]*(?:appeal|petition|case|revision|misc|application|suit)"
        r"[\s\w()./&-]*no[\s.]?\s*\d+",
        re.IGNORECASE,
    ),
    # Court header lines
    re.compile(
        r"in\s+the\s+(supreme\s+court|high\s+court|district\s+court|"
        r"sessions\s+court|family\s+court|tribunal)",
        re.IGNORECASE,
    ),
    # Party lines:  "XYZ ... Petitioner/Respondent/Appellant"
    re.compile(
        r"\.\.\.\s*(petitioner|respondent|appellant|complainant|accused|plaintiff|defendant)",
        re.IGNORECASE,
    ),
    # FIR number
    re.compile(r"fir\s*no\.?\s*\d+", re.IGNORECASE),
    # Section citations  e.g. "Section 498A IPC" / "u/s 302"
    re.compile(
        r"(section\s+\d+[a-z]?\s+(ipc|crpc|bns|bnss|bsa|cpc|evidence act)"
        r"|u/s\s+\d+[a-z]?)",
        re.IGNORECASE,
    ),
]


def _is_legal_document(text: str) -> tuple[bool, str]:
    """
    Returns (is_legal, reason_if_rejected).

    First checks structural regex patterns (fast path).
    Then falls back to keyword scoring on first 8000 chars.
    """
    sample = text[:8000]
    sample_lower = sample.lower()

    # Fast path: any structural pattern → definitely a legal document
    for pattern in _LEGAL_PATTERNS:
        if pattern.search(sample):
            return True, ""

    # Keyword scoring
    score = 0
    score += sum(3 for kw in _HIGH if kw in sample_lower)
    score += sum(1 for kw in _MEDIUM if kw in sample_lower)

    if score >= 8:
        return True, ""

    return False, (
        f"This PDF does not appear to be a legal document (relevance score: {score}/8). "
        "Please upload an Indian court document — FIR, bail application, charge sheet, "
        "judgment, petition, contract, or similar legal filing."
    )


class IngestResponse(BaseModel):
    case_id: str
    chunk_count: int
    filename: str
    status: str


MAX_FILE_SIZE_MB = 50
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

# First 4 bytes of a valid PDF file (magic bytes)
PDF_MAGIC = b"%PDF"


@router.post("/ingest", response_model=IngestResponse)
async def ingest_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    case_id: str = Form(default=""),
    mode: str = Form(default=""),
):
    # ── L1: Extension check ───────────────────────────────────────────────
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    if not case_id:
        case_id = str(uuid.uuid4())

    # ── Read file content once ────────────────────────────────────────────
    content = await file.read()

    # ── L2: File size check ───────────────────────────────────────────────
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(content) // (1024*1024)} MB). Maximum allowed size is {MAX_FILE_SIZE_MB} MB.",
        )

    # ── L3: MIME / magic bytes check ─────────────────────────────────────
    # A real PDF always starts with %PDF — catches renamed image/docx files
    if not content[:4].startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=400,
            detail=(
                "The uploaded file is not a valid PDF. "
                "It may have been renamed from another format. Please upload a genuine PDF file."
            ),
        )

    # ── Write to temp file (content already read above) ──────────────────
    suffix = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        # ── L4: Parse (catches scanned PDFs) ──────────────────────────────
        try:
            parsed = pdf_parser.parse(tmp_path)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except Exception:
            # fitz throws generic errors for password-protected or corrupt PDFs
            raise HTTPException(
                status_code=422,
                detail=(
                    "Could not read this PDF. It may be password-protected or corrupt. "
                    "Please unlock the PDF and try again, or use a different file."
                ),
            )

        # Legal document validation — reject non-legal PDFs early
        is_legal, rejection_reason = _is_legal_document(parsed["full_text"])
        if not is_legal:
            raise HTTPException(status_code=422, detail=rejection_reason)

        # Chunk
        chunks = chunker.chunk(parsed)
        if not chunks:
            raise HTTPException(status_code=422, detail="No text could be extracted from the PDF.")

        # Extract case header from first 2 pages (court, case name, bench, date)
        case_header = pdf_parser.extract_case_header(parsed["pages"])

        # Inject case metadata
        from datetime import datetime, timezone
        upload_date = datetime.now(timezone.utc).isoformat()
        for chunk in chunks:
            chunk["metadata"]["case_id"] = case_id
            chunk["metadata"]["filename"] = file.filename
            chunk["metadata"]["upload_date"] = upload_date
            # Header fields — stored on every chunk so they survive arbitrary retrieval
            chunk["metadata"]["doc_court"] = case_header["court"]
            chunk["metadata"]["doc_case_number"] = case_header["case_number"]
            chunk["metadata"]["doc_case_name"] = case_header["case_name"]
            chunk["metadata"]["doc_bench"] = case_header["bench"]
            chunk["metadata"]["doc_judgment_date"] = case_header["judgment_date"]

        # Embed — cloud only when MODE=online AND CLOUD_EMBED_URL is set.
        # MODE=local always uses local model even if the URL is configured.
        texts = [c["text"] for c in chunks]
        embed_mode = "online" if (config.MODE == "online" and config.CLOUD_EMBED_URL) else "local"
        embeddings = await embedder.embed(texts, mode=embed_mode)

        # Upsert into case_documents collection
        collection = get_or_create_collection(COLLECTION_CASE_DOCS)
        ids = [f"{case_id}_chunk_{c['metadata']['chunk_index']}" for c in chunks]
        metadatas = [c["metadata"] for c in chunks]

        for b in range(0, len(chunks), UPSERT_BATCH):
            collection.upsert(
                ids=ids[b : b + UPSERT_BATCH],
                embeddings=embeddings[b : b + UPSERT_BATCH],
                documents=texts[b : b + UPSERT_BATCH],
                metadatas=metadatas[b : b + UPSERT_BATCH],
            )

        # Background: Kanoon scrape (non-blocking)
        if kanoon_tool.config.KANOON_ENABLED:
            background_tasks.add_task(
                kanoon_tool.ingest_kanoon_results,
                parsed["full_text"][:3000],
                case_id,
            )

    finally:
        tmp_path.unlink(missing_ok=True)

    return IngestResponse(
        case_id=case_id,
        chunk_count=len(chunks),
        filename=file.filename,
        status="success",
    )
