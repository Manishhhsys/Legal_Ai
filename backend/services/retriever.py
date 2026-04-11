"""
Parallel retrieval across all 3 ChromaDB collections.

When a case_id is active, case_documents get a larger allocation
so the uploaded file dominates over corpus chunks in the reranker input.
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

    When case_id is provided:
    - case_documents gets double the allocation (top_k * 2) so uploaded file
      content is well-represented before reranking
    - case_documents chunks get a score boost so they survive reranker cutoff

    Args:
        query_embeddings: list of embedding vectors (one per query variant)
        top_k: number of results to fetch per collection
        case_id: if provided, prioritise this case's uploaded document chunks

    Returns:
        list of {text, metadata, collection, distance, score}
    """
    loop = asyncio.get_event_loop()

    # Give case_documents double allocation when a case is active
    case_doc_top_k = top_k * 2 if case_id else top_k

    tasks = [
        loop.run_in_executor(None, _query_collection, COLLECTION_CORPUS,      query_embeddings, top_k),
        loop.run_in_executor(None, _query_collection, COLLECTION_PRECEDENTS,   query_embeddings, top_k),
        loop.run_in_executor(None, _query_collection, COLLECTION_CASE_DOCS,    query_embeddings, case_doc_top_k),
    ]

    corpus_chunks, precedent_chunks, case_chunks = await asyncio.gather(*tasks)

    # Filter case_documents to only this case's chunks
    if case_id:
        case_chunks = [
            c for c in case_chunks
            if c["metadata"].get("case_id") == case_id
        ]
        # Boost case_document scores so they rank above generic corpus matches
        # during reranking — uploaded file is always more relevant than corpus
        for chunk in case_chunks:
            chunk["score"] = min(chunk["score"] + 0.15, 1.0)

    # Merge all
    all_chunks = corpus_chunks + precedent_chunks + case_chunks

    # Global deduplication by text
    seen, unique = set(), []
    for chunk in all_chunks:
        if chunk["text"] not in seen:
            seen.add(chunk["text"])
            unique.append(chunk)

    # Sort by score descending so reranker gets the best candidates first
    unique.sort(key=lambda c: c["score"], reverse=True)

    return unique
