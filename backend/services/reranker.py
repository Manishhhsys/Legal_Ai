"""
Mode-aware reranker using BAAI/bge-reranker-v2-m3.

Local mode:  FlagReranker cross-encoder (loaded once at module level)
Online mode: POST to CLOUD_RERANKER_URL
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

_local_reranker = None


def _get_local_reranker():
    global _local_reranker
    if _local_reranker is None:
        from FlagEmbedding import FlagReranker
        _local_reranker = FlagReranker(
            config.LOCAL_RERANKER_MODEL,
            use_fp16=True,
            device='cuda' 
        )
    return _local_reranker


async def rerank(
    query: str,
    chunks: list[dict],
    top_n: int,
    mode: str | None = None,
) -> list[dict]:
    """
    Score each chunk against the query, sort descending, return top_n.

    Args:
        query:  the original user query string
        chunks: list of {text, metadata, collection, score, ...}
        top_n:  number of chunks to return after reranking
        mode:   "local" | "online" — defaults to config.MODE

    Returns:
        top_n chunks with added "rerank_score" key, sorted best-first
    """
    if not chunks:
        return []

    effective_mode = mode or config.MODE

    if effective_mode == "local":
        scores = _rerank_local(query, chunks)
    else:
        scores = await _rerank_online(query, chunks)

    for chunk, score in zip(chunks, scores):
        chunk["rerank_score"] = round(float(score), 4)

    ranked = sorted(chunks, key=lambda c: c["rerank_score"], reverse=True)
    return ranked[:top_n]


def _rerank_local(query: str, chunks: list[dict]) -> list[float]:
    reranker = _get_local_reranker()
    pairs = [(query, c["text"]) for c in chunks]
    scores = reranker.compute_score(pairs, normalize=True)
    # compute_score may return a single float when len==1
    if isinstance(scores, float):
        scores = [scores]
    return scores


async def _rerank_online(query: str, chunks: list[dict]) -> list[float]:
    import httpx

    if not config.CLOUD_RERANKER_URL:
        raise ValueError("CLOUD_RERANKER_URL is not set. Cannot use online reranker.")

    passages = [c["text"] for c in chunks]
    # GPU reranking is fast (~0.5s); CPU fallback can take 60-90s.
    # 180s read timeout covers both cases comfortably.
    timeout = httpx.Timeout(connect=10.0, read=180.0, write=10.0, pool=10.0)
    headers = {}
    if config.CLOUD_INFERENCE_KEY:
        headers["Authorization"] = f"Bearer {config.CLOUD_INFERENCE_KEY}"
    async with httpx.AsyncClient(timeout=timeout, headers=headers) as client:
        response = await client.post(
            config.CLOUD_RERANKER_URL,
            json={"query": query, "passages": passages},
        )
        response.raise_for_status()
        return response.json()["scores"]
