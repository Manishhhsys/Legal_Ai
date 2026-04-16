import json
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import embedder, retriever, reranker, prompt_builder, llm_router
from services.multi_query import expand_query
from config import RETRIEVAL_TOP_K, RERANK_TOP_N, COLLECTION_CASE_DOCS

# When a case file is uploaded, always reserve this many slots for its chunks
# so the uploaded document is never crowded out by the corpus
MIN_CASE_DOC_SLOTS = 7  # out of RERANK_TOP_N=9; leaves 2 slots for corpus/precedents

# Corpus section-title patterns that are never useful citations for a specific uploaded case.
# These appear due to keyword coincidence (e.g. "judgment" → "Judgment in cases tried summarily").
_PROCEDURAL_TITLE_PATTERNS = (
    "summarily", "summary trial",  # CrPC §264 / BNSS §287 "Judgment in cases tried summarily"
    "form of", "manner of", "power of court",
    "procedure for", "cognizance of", "service of", "mode of",
    "record of", "register of", "compensation for", "acquisition of",
    "transfer of property", "sale of property",
)

# When a case file is active, drop non-case-doc chunks below this rerank score.
# Prevents weakly-matched precedents (e.g. Kesavananda in a matrimonial case) from
# polluting the LLM context and appearing as fake citations.
_MIN_RERANK_SCORE_WITH_CASE = 0.40

router = APIRouter()


class ChatRequest(BaseModel):
    query: str
    case_id: str
    preset: str = "base_system"
    mode: str = ""
    history: list[dict] = []


async def _stream_response(
    request: ChatRequest,
) -> AsyncGenerator[bytes, None]:
    # LLM mode comes from request — everything else is always local
    # (ChromaDB vectors were built with bge-m3 locally; must query with same model)
    llm_mode = request.mode or None

    # 1. Expand query — use document-biased templates when a case file is uploaded
    query_variants = expand_query(request.query, has_case_file=bool(request.case_id))

    # 2. Embed / rerank mode — cloud only when MODE=online AND the URL is configured.
    # MODE=local forces local inference even if cloud URLs are present in .env.
    # This lets the lawyer switch modes from the frontend without clearing .env.
    from config import CLOUD_EMBED_URL, CLOUD_RERANKER_URL
    _use_cloud = (llm_mode or config.MODE) == "online"
    embed_mode  = "online" if (_use_cloud and CLOUD_EMBED_URL)  else "local"
    rerank_mode = "online" if (_use_cloud and CLOUD_RERANKER_URL) else "local"
    query_embeddings = await embedder.embed(query_variants, mode=embed_mode)

    # 3. Retrieve from all 3 collections
    chunks = await retriever.retrieve(
        query_embeddings=query_embeddings,
        top_k=RETRIEVAL_TOP_K,
        case_id=request.case_id or None,
    )

    # 4. Rerank — cloud when CLOUD_RERANKER_URL set, else local
    top_chunks = await reranker.rerank(
        query=request.query,
        chunks=chunks,
        top_n=RERANK_TOP_N,
        mode=rerank_mode,
    )

    # 4b. Guarantee minimum case_document slots when a case file is uploaded
    # Prevents the corpus from crowding out the actual uploaded document
    if request.case_id:
        top_chunks = _ensure_case_doc_slots(top_chunks, chunks, MIN_CASE_DOC_SLOTS)

    # 4b2. For judgment summary preset, also inject the LAST page chunks.
    # Final orders and operative directions appear at the end of a judgment — retrieval
    # is biased toward the beginning, so these critical chunks are often missed.
    if request.case_id and request.preset == "judgment_summary":
        top_chunks = _inject_tail_chunks(top_chunks, chunks, tail_slots=2)

    # 4c. When a case file is active, strip corpus chunks with procedural section titles
    # from the LLM context — they land there due to keyword coincidence and cause the
    # model to hallucinate irrelevant "Key Sections" (e.g. CrPC §264, Land Acquisition Act)
    if request.case_id:
        top_chunks = _filter_procedural_corpus_chunks(top_chunks)

    # 4d. Extract case header from chunk metadata (stored at ingest time)
    # so the LLM always knows court / case name / bench / date even if the
    # header page chunk didn't make it into top_chunks.
    case_header_note = ""
    if request.case_id:
        case_header_note = _build_case_header_note(top_chunks, chunks)

    # 5. Build prompts
    system_prompt, user_prompt = prompt_builder.build_prompt(
        preset_name=request.preset,
        chunks=top_chunks,
        query=request.query,
        history=request.history,
    )

    # Prepend case header note to system prompt so it survives context truncation
    if case_header_note:
        system_prompt = case_header_note + "\n\n" + system_prompt

    # 6. Build source list for citation chips
    # Case_documents: aggregate all passages into one chip showing passage count
    # Corpus/precedents: deduplicate by label, keep highest score
    MAX_NON_CASE_DOC_SOURCES = 4  # cap corpus/precedent chips shown

    sources = []
    seen_labels: set[str] = set()
    case_doc_passages = 0
    case_doc_filename = None

    for i, chunk in enumerate(top_chunks):
        meta = chunk.get("metadata", {})
        collection = chunk.get("collection", "")

        if collection == COLLECTION_CASE_DOCS:
            case_doc_passages += 1
            case_doc_filename = meta.get("source_file", meta.get("filename", "Uploaded Document"))
            continue  # aggregate below

        if len(sources) >= MAX_NON_CASE_DOC_SOURCES:
            continue

        # When a case file is active, hide low-confidence citations from chip display
        if request.case_id:
            chip_score = chunk.get("rerank_score", chunk.get("score", 0))
            if chip_score < _MIN_RERANK_SCORE_WITH_CASE:
                continue

        if collection == "legal_corpus":
            act = meta.get("act_name", "Legal Corpus")
            section = meta.get("section_title", "")
            # Skip purely procedural sections — they appear due to keyword coincidence
            # (e.g., CrPC §264 "Judgment in cases tried summarily" matches "judgment" queries)
            if section and any(pat in section.lower() for pat in _PROCEDURAL_TITLE_PATTERNS):
                continue
            label = f"{act} §{section}".strip(" §") if section else act
        else:
            case = meta.get("case_name", "Case")
            year = meta.get("year", "")
            label = f"{case} ({year})" if year else case

        if label in seen_labels:
            continue
        seen_labels.add(label)

        sources.append({
            "label": label,
            "collection": collection,
            "chunk_index": i,
            "score": chunk.get("rerank_score", chunk.get("score", 0)),
            # Passage preview — shown in citation popup on the frontend
            "text": chunk.get("text", "")[:2000],
            "page_num": meta.get("page_num"),
            "section_title": meta.get("section_title", ""),
        })

    # Prepend uploaded document chip (highest priority, shown first)
    if case_doc_passages > 0 and case_doc_filename:
        passage_label = f"{case_doc_filename} ({case_doc_passages} passage{'s' if case_doc_passages > 1 else ''})"
        # Collect all case_doc chunk texts for the aggregate chip preview
        case_doc_texts = [
            {"text": c.get("text", ""), "page_num": c.get("metadata", {}).get("page_num")}
            for c in top_chunks if c.get("collection") == COLLECTION_CASE_DOCS
        ]
        sources.insert(0, {
            "label": passage_label,
            "collection": COLLECTION_CASE_DOCS,
            "chunk_index": -1,
            "score": 1.0,
            "passages": case_doc_texts[:5],  # up to 5 passages for the popup
        })

    # 7. Stream LLM tokens — catch errors and forward them as SSE error events
    try:
        async for token in llm_router.generate_stream(
            prompt=user_prompt,
            system=system_prompt,
            mode=llm_mode,
        ):
            yield f"data: {json.dumps({'token': token})}\n\n".encode()
    except Exception as e:
        error_msg = _friendly_llm_error(str(e), llm_mode or "local")
        yield f"data: {json.dumps({'error': error_msg})}\n\n".encode()
        yield b"data: [DONE]\n\n"
        return

    # 8. Send sources marker then done
    yield f"data: [SOURCES]{json.dumps(sources)}\n\n".encode()
    yield b"data: [DONE]\n\n"


def _ensure_case_doc_slots(
    top_chunks: list[dict],
    all_chunks: list[dict],
    min_slots: int,
) -> list[dict]:
    """
    Ensure at least `min_slots` chunks from case_documents appear in top_chunks.

    Priority order for injection:
    1. Page-1 chunks (case header — contains case name, court, bench, date)
    2. Remaining best-scored case_doc chunks

    Replaces lowest-scored non-case-doc chunks to make room.
    """
    case_docs_present = [c for c in top_chunks if c.get("collection") == COLLECTION_CASE_DOCS]
    slots_needed = min_slots - len(case_docs_present)

    if slots_needed <= 0:
        return top_chunks

    present_texts = {c["text"] for c in top_chunks}
    all_case_docs = [
        c for c in all_chunks
        if c.get("collection") == COLLECTION_CASE_DOCS
        and c["text"] not in present_texts
    ]

    if not all_case_docs:
        return top_chunks

    # Separate page-1 chunks (case header) — inject these first
    page1 = [c for c in all_case_docs if c.get("metadata", {}).get("page_num", 99) == 1]
    rest = sorted(
        [c for c in all_case_docs if c not in page1],
        key=lambda x: x.get("rerank_score", x.get("score", 0)),
        reverse=True,
    )

    # Build injection list: page 1 first, then best-scored rest
    candidates = page1 + rest
    to_inject = candidates[:slots_needed]

    # Remove lowest-scored non-case-doc chunks to make room
    non_case_docs = sorted(
        [c for c in top_chunks if c.get("collection") != COLLECTION_CASE_DOCS],
        key=lambda x: x.get("rerank_score", x.get("score", 0)),
    )

    result = list(top_chunks)
    for i, inject in enumerate(to_inject):
        if i < len(non_case_docs):
            result.remove(non_case_docs[i])
        result.append(inject)

    result.sort(key=lambda x: x.get("rerank_score", x.get("score", 0)), reverse=True)
    return result


def _filter_procedural_corpus_chunks(top_chunks: list[dict]) -> list[dict]:
    """
    When a case file is active, remove chunks that are retrieval noise:

    1. legal_corpus chunks with procedural/unrelated section titles
       (e.g. CrPC §264 "Judgment in cases tried summarily", Land Acquisition Act sections)
       — these appear due to query-keyword coincidence, not genuine relevance.

    2. Any non-case-doc chunk (corpus or precedent) whose rerank score is below
       _MIN_RERANK_SCORE_WITH_CASE — weakly-matched entries like Kesavananda
       in a matrimonial case that pollute the LLM context.

    case_documents chunks are always kept.
    """
    filtered = []
    for chunk in top_chunks:
        collection = chunk.get("collection", "")

        # Always keep uploaded document chunks
        if collection == COLLECTION_CASE_DOCS:
            filtered.append(chunk)
            continue

        # Drop low-scoring non-case-doc chunks (corpus + precedents)
        score = chunk.get("rerank_score", chunk.get("score", 0))
        if score < _MIN_RERANK_SCORE_WITH_CASE:
            continue

        # Drop corpus chunks with procedural section titles
        if collection == "legal_corpus":
            section_title = chunk.get("metadata", {}).get("section_title", "").lower()
            if section_title and any(pat in section_title for pat in _PROCEDURAL_TITLE_PATTERNS):
                continue

        filtered.append(chunk)
    return filtered


def _build_case_header_note(top_chunks: list[dict], all_chunks: list[dict]) -> str:
    """
    Build a case header block from metadata injected at ingest time.

    Searches top_chunks first (fast path), falls back to all_chunks so the
    header is available even if the first-page chunk wasn't reranked highly.

    Returns an empty string when no header metadata is found (e.g. non-judgment PDFs).
    """
    header: dict[str, str] = {}

    for chunk in (top_chunks + all_chunks):
        if chunk.get("collection") != COLLECTION_CASE_DOCS:
            continue
        meta = chunk.get("metadata", {})
        # Populate only fields we haven't found yet
        for field in ("doc_court", "doc_case_number", "doc_case_name", "doc_bench", "doc_judgment_date"):
            if not header.get(field):
                value = meta.get(field, "").strip()
                if value:
                    header[field] = value
        # Stop once all fields are filled
        if all(header.get(f) for f in ("doc_court", "doc_case_name")):
            break

    if not header.get("doc_case_name") and not header.get("doc_court"):
        return ""

    lines = ["=== UPLOADED CASE DOCUMENT — HEADER ==="]
    if header.get("doc_case_name"):
        lines.append(f"Case Name    : {header['doc_case_name']}")
    if header.get("doc_court"):
        lines.append(f"Court        : {header['doc_court']}")
    if header.get("doc_case_number"):
        lines.append(f"Case Number  : {header['doc_case_number']}")
    if header.get("doc_bench"):
        lines.append(f"Bench        : {header['doc_bench']}")
    if header.get("doc_judgment_date"):
        lines.append(f"Date         : {header['doc_judgment_date']}")
    lines.append(
        "Use these details when answering questions about the case name, court, bench, or date."
        " Do NOT say the details are not provided — they are above."
    )
    lines.append("=" * 40)

    return "\n".join(lines)


def _inject_tail_chunks(
    top_chunks: list[dict],
    all_chunks: list[dict],
    tail_slots: int = 2,
) -> list[dict]:
    """
    For judgment summaries: inject chunks from the LAST pages of the uploaded document.

    Final orders, operative directions, and alimony amounts appear at the end of a judgment.
    Normal retrieval is query-biased toward the beginning (case facts, issue framing) and
    often misses the final order page — causing the LLM to say "pending" for a decided case.

    Injects the highest-page-number case_doc chunks that aren't already in top_chunks,
    replacing the lowest-scored non-case-doc chunks to make room.
    """
    present_texts = {c["text"] for c in top_chunks}

    # Find case_doc chunks NOT already in top_chunks, sort by page number descending
    tail_candidates = sorted(
        [
            c for c in all_chunks
            if c.get("collection") == COLLECTION_CASE_DOCS
            and c["text"] not in present_texts
        ],
        key=lambda x: x.get("metadata", {}).get("page_num", 0),
        reverse=True,
    )

    to_inject = tail_candidates[:tail_slots]
    if not to_inject:
        return top_chunks

    # Evict lowest-scored non-case-doc chunks to make room
    non_case_docs = sorted(
        [c for c in top_chunks if c.get("collection") != COLLECTION_CASE_DOCS],
        key=lambda x: x.get("rerank_score", x.get("score", 0)),
    )

    result = list(top_chunks)
    for i, inject in enumerate(to_inject):
        if i < len(non_case_docs):
            result.remove(non_case_docs[i])
        result.append(inject)

    result.sort(key=lambda x: x.get("rerank_score", x.get("score", 0)), reverse=True)
    return result


def _friendly_llm_error(raw: str, mode: str) -> str:
    """Convert technical LLM errors into actionable messages for the frontend."""
    raw_lower = raw.lower()
    if "404" in raw or "connection refused" in raw_lower:
        if mode == "local":
            return (
                "Ollama is not running. "
                "Start it with: `ollama serve` — then pull the model: `ollama pull mistral:7b-instruct`"
            )
        return "Cloud LLM endpoint not reachable. Check CLOUD_EMBED_URL in your .env."
    if "401" in raw or "unauthorized" in raw_lower or "api key" in raw_lower:
        return "Invalid GROQ_API_KEY. Check your .env file."
    if "context" in raw_lower and "length" in raw_lower:
        return "Context window exceeded. Reduce RERANK_TOP_N in config.py (try 5 instead of 7)."
    return f"LLM error: {raw}"


@router.post("/chat")
async def chat(request: ChatRequest):
    return StreamingResponse(
        _stream_response(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
