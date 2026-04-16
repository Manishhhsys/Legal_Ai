import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import APIRouter, HTTPException
from db.chroma_client import get_or_create_collection
from config import COLLECTION_CASE_DOCS

router = APIRouter()


@router.get("/cases")
def list_cases():
    """
    Return all uploaded cases, deduplicated by case_id, sorted newest first.
    Reads metadata stored at ingest time — no extra DB needed.
    """
    collection = get_or_create_collection(COLLECTION_CASE_DOCS)

    try:
        result = collection.get(include=["metadatas"])
    except Exception:
        return {"cases": []}

    cases: dict[str, dict] = {}
    for meta in result.get("metadatas") or []:
        case_id = meta.get("case_id", "")
        if not case_id:
            continue
        if case_id not in cases:
            cases[case_id] = {
                "case_id": case_id,
                "filename": meta.get("filename", "Unknown"),
                "upload_date": meta.get("upload_date", ""),
                "chunk_count": 0,
                # Header fields (empty string when not extracted)
                "doc_case_name": meta.get("doc_case_name", ""),
                "doc_court": meta.get("doc_court", ""),
                "doc_judgment_date": meta.get("doc_judgment_date", ""),
            }
        cases[case_id]["chunk_count"] += 1

    sorted_cases = sorted(
        cases.values(),
        key=lambda x: x["upload_date"],
        reverse=True,
    )
    return {"cases": sorted_cases}


@router.delete("/cases/{case_id}")
def delete_case(case_id: str):
    """Delete all chunks belonging to a case_id from ChromaDB."""
    collection = get_or_create_collection(COLLECTION_CASE_DOCS)

    result = collection.get(where={"case_id": case_id}, include=[])
    ids = result.get("ids") or []
    if not ids:
        raise HTTPException(status_code=404, detail="Case not found.")

    # ChromaDB hard-limits delete() to 166 IDs per call.
    # Large case PDFs produce hundreds of chunks — delete in batches.
    CHROMA_DELETE_BATCH = 160
    for start in range(0, len(ids), CHROMA_DELETE_BATCH):
        collection.delete(ids=ids[start : start + CHROMA_DELETE_BATCH])

    return {"status": "deleted", "case_id": case_id, "chunks_removed": len(ids)}
