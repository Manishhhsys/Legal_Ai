"""
Verifies ChromaDB collections are properly populated.
Run after ingest_corpus.py and scrape_sc_judgments.py.

Usage:
    python scripts/verify_collections.py
"""
import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from db.chroma_client import get_or_create_collection
from services import embedder
from config import COLLECTION_CASE_DOCS, COLLECTION_CORPUS, COLLECTION_PRECEDENTS


async def main():
    collections = {
        COLLECTION_CASE_DOCS: get_or_create_collection(COLLECTION_CASE_DOCS),
        COLLECTION_CORPUS: get_or_create_collection(COLLECTION_CORPUS),
        COLLECTION_PRECEDENTS: get_or_create_collection(COLLECTION_PRECEDENTS),
    }

    print("── Collection counts ────────────────────────")
    any_empty = False
    for name, col in collections.items():
        count = col.count()
        status = "OK" if count > 0 else "EMPTY"
        print(f"  {name:<25} {count:>7} docs   [{status}]")
        if count == 0:
            any_empty = True
    print("─────────────────────────────────────────────\n")

    # Test query 1: IPC murder punishment
    query1 = "Section 302 murder punishment"
    print(f"Test query: '{query1}'")
    q1_emb = await embedder.embed([query1], mode="local")
    results1 = collections[COLLECTION_CORPUS].query(
        query_embeddings=q1_emb,
        n_results=3,
        include=["documents", "metadatas", "distances"],
    )
    _print_results(results1)

    # Test query 2: anticipatory bail
    query2 = "anticipatory bail guidelines"
    print(f"\nTest query: '{query2}'")
    q2_emb = await embedder.embed([query2], mode="local")
    results2 = collections[COLLECTION_PRECEDENTS].query(
        query_embeddings=q2_emb,
        n_results=3,
        include=["documents", "metadatas", "distances"],
    )
    _print_results(results2)

    if any_empty:
        print("\nWARNING: One or more collections are empty. Run ingest scripts first.")
        sys.exit(1)
    else:
        print("\nAll collections populated. Phase 1 complete.")


def _print_results(results: dict):
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    if not docs:
        print("  No results found.")
        return

    for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances)):
        source = meta.get("act_name") or meta.get("case_name") or meta.get("source_file", "unknown")
        section = meta.get("section_title", "")
        snippet = doc[:200].replace("\n", " ")
        print(f"  [{i+1}] {source} | {section} | score={1 - dist:.3f}")
        print(f"      {snippet}...")


if __name__ == "__main__":
    asyncio.run(main())
