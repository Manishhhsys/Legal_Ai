import uuid
import tempfile
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, BackgroundTasks, HTTPException
from pydantic import BaseModel

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import pdf_parser, chunker, embedder, kanoon_tool
from db.chroma_client import get_or_create_collection
from config import COLLECTION_CASE_DOCS

router = APIRouter()

UPSERT_BATCH = 100


class IngestResponse(BaseModel):
    case_id: str
    chunk_count: int
    filename: str
    status: str


@router.post("/ingest", response_model=IngestResponse)
async def ingest_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    case_id: str = Form(default=""),
    mode: str = Form(default=""),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    if not case_id:
        case_id = str(uuid.uuid4())

    # Save upload to a temp file
    suffix = Path(file.filename).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        # Parse
        try:
            parsed = pdf_parser.parse(tmp_path)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))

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

        # Embed — always local (ChromaDB vectors must use same model regardless of LLM mode)
        texts = [c["text"] for c in chunks]
        embeddings = await embedder.embed(texts, mode="local")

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
