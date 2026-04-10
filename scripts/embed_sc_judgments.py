"""
Step 2 of 2: Embed downloaded judgment texts into ChromaDB case_precedents collection.

Usage:
    python scripts/embed_sc_judgments.py

Reads from ./judgment_texts/ (populated by download_sc_judgments.py).
Processes one case at a time so you can track progress clearly.
Already-embedded cases are skipped (safe to resume).
"""
import asyncio
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from services import chunker, embedder
from db.chroma_client import get_or_create_collection
from config import COLLECTION_PRECEDENTS

INPUT_DIR = REPO_ROOT / "judgment_texts"
EMBED_BATCH = 32
UPSERT_BATCH = 100


async def embed_case(
    case_name: str,
    text: str,
    meta: dict,
    collection,
    case_index: int,
    total_cases: int,
) -> int:
    parsed = {
        "pages": [{"page_num": 1, "text": text, "headings": []}],
        "full_text": text,
        "metadata": {"page_count": 1, "filename": case_name, "is_scanned": False},
    }
    chunks = chunker.chunk(parsed)
    if not chunks:
        print("  → 0 chunks produced, skipping")
        return 0

    total_embed_batches = (len(chunks) + EMBED_BATCH - 1) // EMBED_BATCH
    total_upsert_batches = (len(chunks) + UPSERT_BATCH - 1) // UPSERT_BATCH
    cases_remaining = total_cases - case_index  # cases left including this one

    print(f"  chunks      : {len(chunks)}")
    print(f"  embed batches : {total_embed_batches}  (batch size {EMBED_BATCH})")
    print(f"  cases left  : {cases_remaining}")

    # Embed with per-batch progress
    all_embeddings: list[list[float]] = []
    for b in range(0, len(chunks), EMBED_BATCH):
        batch_num = b // EMBED_BATCH + 1
        batch_texts = [c["text"] for c in chunks[b : b + EMBED_BATCH]]
        chunks_done = min(b + EMBED_BATCH, len(chunks))
        print(
            f"  embedding   : batch {batch_num}/{total_embed_batches}"
            f"  [{chunks_done}/{len(chunks)} chunks]",
            end="\r",
        )
        batch_emb = await embedder.embed(batch_texts, mode="local")
        all_embeddings.extend(batch_emb)
    print(f"  embedding   : done ({len(chunks)} chunks embedded)          ")

    safe_name = case_name.replace(" ", "_").replace("/", "_")[:60]
    ids = [f"{safe_name}_chunk_{c['metadata']['chunk_index']}" for c in chunks]
    documents = [c["text"] for c in chunks]
    metadatas = [
        {
            **c["metadata"],
            "case_name": meta["case_name"],
            "court": meta["court"],
            "year": str(meta["year"]),
            "citation": meta["citation"],
            "area_of_law": meta["area_of_law"],
            "source": "kanoon_scrape",
            "url": meta["url"],
        }
        for c in chunks
    ]

    # Upsert in safe batches with progress
    for b in range(0, len(chunks), UPSERT_BATCH):
        batch_num = b // UPSERT_BATCH + 1
        chunks_done = min(b + UPSERT_BATCH, len(chunks))
        print(
            f"  upserting   : batch {batch_num}/{total_upsert_batches}"
            f"  [{chunks_done}/{len(chunks)} chunks]",
            end="\r",
        )
        collection.upsert(
            ids=ids[b : b + UPSERT_BATCH],
            embeddings=all_embeddings[b : b + UPSERT_BATCH],
            documents=documents[b : b + UPSERT_BATCH],
            metadatas=metadatas[b : b + UPSERT_BATCH],
        )
    print(f"  upserting   : done                                          ")

    return len(chunks)


async def main():
    if not INPUT_DIR.exists():
        print(f"'{INPUT_DIR}' not found. Run download_sc_judgments.py first.")
        sys.exit(1)

    meta_path = INPUT_DIR / "_metadata.json"
    if not meta_path.exists():
        print("_metadata.json not found. Run download_sc_judgments.py first.")
        sys.exit(1)

    metadata: dict = json.loads(meta_path.read_text())
    txt_files = sorted(f for f in INPUT_DIR.glob("*.txt") if f.name != "_metadata.json")

    if not txt_files:
        print("No .txt files found. Run download_sc_judgments.py first.")
        sys.exit(1)

    collection = get_or_create_collection(COLLECTION_PRECEDENTS)

    # Find already-embedded IDs to skip
    try:
        existing = collection.get(include=[])
        embedded_prefixes = set()
        for eid in existing["ids"]:
            # IDs look like "CaseName_chunk_0" — extract prefix before "_chunk_"
            if "_chunk_" in eid:
                embedded_prefixes.add(eid.rsplit("_chunk_", 1)[0])
    except Exception:
        embedded_prefixes = set()

    total_chunks = 0
    skipped = 0
    failed = []

    # Count how many actually need embedding (for "cases remaining" display)
    pending = []
    for txt_path in txt_files:
        fname = txt_path.name
        meta = metadata.get(fname)
        if not meta:
            continue
        safe_name = meta["case_name"].replace(" ", "_").replace("/", "_")[:60]
        if safe_name not in embedded_prefixes:
            pending.append(txt_path)

    print(f"Cases to embed : {len(pending)}  |  already done : {len(txt_files) - len(pending)}\n")

    pending_index = 0
    for i, txt_path in enumerate(txt_files):
        fname = txt_path.name
        meta = metadata.get(fname)
        if not meta:
            print(f"[{i+1:02}/{len(txt_files)}] SKIP  {fname} (no metadata)")
            skipped += 1
            continue

        case_name = meta["case_name"]
        safe_name = case_name.replace(" ", "_").replace("/", "_")[:60]

        # Skip if already embedded
        if safe_name in embedded_prefixes:
            print(f"[{i+1:02}/{len(txt_files)}] SKIP  {case_name} (already in ChromaDB)")
            skipped += 1
            continue

        pending_index += 1
        print(f"[{i+1:02}/{len(txt_files)}] EMBED {case_name}")
        try:
            text = txt_path.read_text(encoding="utf-8")
            count = await embed_case(
                case_name, text, meta, collection,
                case_index=pending_index,
                total_cases=len(pending),
            )
            total_chunks += count
            print(f"  ✓ stored {count} chunks  |  total so far: {total_chunks}\n")
        except Exception as e:
            print(f"  ERROR: {e}\n")
            failed.append(case_name)

    print(f"\n── Summary ──────────────────────────────────")
    print(f"  Total chunks stored : {total_chunks}")
    print(f"  Cases embedded      : {len(txt_files) - skipped - len(failed)}")
    print(f"  Skipped             : {skipped}")
    print(f"  Failed              : {len(failed)}")
    for c in failed:
        print(f"    - {c}")
    print(f"\nNext step: python scripts/verify_collections.py")
    print("─────────────────────────────────────────────")


if __name__ == "__main__":
    asyncio.run(main())
