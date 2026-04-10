"""
Parallel retrieval across all 3 ChromaDB collections.
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.chroma_client import get_or_create_collection
from config import COLLECTION_CASE_DOCS, COLLECTION_CORPUS, COLLECTION_PRECEDENTS


def _query_collection(name: str, embeddings: list[list[float]], top_k: int) -> list[dict]:
    collection = get_or_create_collection(name)
    if collection.count() == 0:
        return []

    results = collection.query(
        query_embeddings=embeddings,
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    docs_list = results.get("documents", [[]])
    meta_list = results.get("metadatas", [[]])
    dist_list = results.get("distances", [[]])

    # query_embeddings returns one result set per embedding — merge all
    seen_texts: set[str] = set()
    for docs, metas, dists in zip(docs_list, meta_list, dist_list):
        for doc, meta, dist in zip(docs, metas, dists):
            if doc in seen_texts:
                continue
            seen_texts.add(doc)
            chunks.append({
                "text": doc,
                "metadata": meta or {},
                "collection": name,
                "distance": dist,
                "score": round(1 - dist, 4),
            })

    return chunks


async def retrieve(
    query_embeddings: list[list[float]],
    top_k: int,
    case_id: str | None = None,
) -> list[dict]:
    """
    Query all 3 collections concurrently and return merged, deduplicated chunks.

    Args:
        query_embeddings: list of embedding vectors (one per query variant)
        top_k: number of results to fetch per collection
        case_id: if provided, filter case_documents to this case only

    Returns:
        list of {text, metadata, collection, distance, score}
    """
    loop = asyncio.get_event_loop()

    # Run all 3 collection queries concurrently in a thread pool
    # (ChromaDB client is sync; wrap in executor to avoid blocking the event loop)
    tasks = [
        loop.run_in_executor(None, _query_collection, COLLECTION_CORPUS,     query_embeddings, top_k),
        loop.run_in_executor(None, _query_collection, COLLECTION_PRECEDENTS,  query_embeddings, top_k),
        loop.run_in_executor(None, _query_collection, COLLECTION_CASE_DOCS,   query_embeddings, top_k),
    ]

    results_per_collection = await asyncio.gather(*tasks)

    # Merge
    all_chunks: list[dict] = []
    for chunks in results_per_collection:
        all_chunks.extend(chunks)

    # Filter case_documents by case_id if provided
    if case_id:
        filtered = []
        for chunk in all_chunks:
            if chunk["collection"] == COLLECTION_CASE_DOCS:
                if chunk["metadata"].get("case_id") == case_id:
                    filtered.append(chunk)
            else:
                filtered.append(chunk)
        all_chunks = filtered

    # Global deduplication by text
    seen, unique = set(), []
    for chunk in all_chunks:
        if chunk["text"] not in seen:
            seen.add(chunk["text"])
            unique.append(chunk)

    # Sort by score descending so reranker gets the best candidates first
    unique.sort(key=lambda c: c["score"], reverse=True)

    return unique
