import json
from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services import embedder, retriever, reranker, prompt_builder, llm_router
from services.multi_query import expand_query
from config import RETRIEVAL_TOP_K, RERANK_TOP_N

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
    effective_mode = request.mode or None

    # 1. Expand query into 5 variants
    query_variants = expand_query(request.query)

    # 2. Embed all variants
    query_embeddings = await embedder.embed(query_variants, mode=effective_mode)

    # 3. Retrieve from all 3 collections
    chunks = await retriever.retrieve(
        query_embeddings=query_embeddings,
        top_k=RETRIEVAL_TOP_K,
        case_id=request.case_id or None,
    )

    # 4. Rerank
    top_chunks = await reranker.rerank(
        query=request.query,
        chunks=chunks,
        top_n=RERANK_TOP_N,
        mode=effective_mode,
    )

    # 5. Build prompts
    system_prompt, user_prompt = prompt_builder.build_prompt(
        preset_name=request.preset,
        chunks=top_chunks,
        query=request.query,
        history=request.history,
    )

    # 6. Build source list for citation chips
    sources = []
    for i, chunk in enumerate(top_chunks):
        meta = chunk.get("metadata", {})
        collection = chunk.get("collection", "")

        if collection == "legal_corpus":
            act = meta.get("act_name", "Legal Corpus")
            section = meta.get("section_title", "")
            label = f"{act} §{section}".strip(" §") if section else act
        elif collection == "case_precedents":
            case = meta.get("case_name", "Case")
            year = meta.get("year", "")
            label = f"{case} ({year})" if year else case
        else:
            label = meta.get("filename", "Uploaded Document")

        sources.append({
            "label": label,
            "collection": collection,
            "chunk_index": i,
            "score": chunk.get("rerank_score", chunk.get("score", 0)),
        })

    # 7. Stream LLM tokens — catch errors and forward them as SSE error events
    try:
        async for token in llm_router.generate_stream(
            prompt=user_prompt,
            system=system_prompt,
            mode=effective_mode,
        ):
            yield f"data: {json.dumps({'token': token})}\n\n".encode()
    except Exception as e:
        error_msg = _friendly_llm_error(str(e), effective_mode or "local")
        yield f"data: {json.dumps({'error': error_msg})}\n\n".encode()
        yield b"data: [DONE]\n\n"
        return

    # 8. Send sources marker then done
    yield f"data: [SOURCES]{json.dumps(sources)}\n\n".encode()
    yield b"data: [DONE]\n\n"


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
