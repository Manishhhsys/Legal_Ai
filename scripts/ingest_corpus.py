"""
One-time script to populate the legal_corpus ChromaDB collection.

Usage:
    python scripts/ingest_corpus.py --pdf_dir ./corpus_pdfs

Place downloaded PDFs in corpus_pdfs/ before running.
Expected files (any subset works):
  - constitution_of_india.pdf
  - indian_penal_code.pdf
  - crpc.pdf
  - evidence_act.pdf
  - bns_2023.pdf       (Bharatiya Nyaya Sanhita)
  - bnss_2023.pdf      (Bharatiya Nagarik Suraksha Sanhita)
  - bsa_2023.pdf       (Bharatiya Sakshya Adhiniyam)
"""
import argparse
import asyncio
import sys
from pathlib import Path

# Allow imports from backend/
REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from services import pdf_parser, chunker, embedder
from db.chroma_client import get_or_create_collection
from config import COLLECTION_CORPUS

# Map filename stems → human-readable act names stored in metadata
FILENAME_TO_ACT = {
    "constitution_of_india": "Constitution of India",
    "indian_penal_code": "Indian Penal Code",
    "crpc": "Code of Criminal Procedure",
    "evidence_act": "Indian Evidence Act",
    "bns_2023": "Bharatiya Nyaya Sanhita 2023",
    "bnss_2023": "Bharatiya Nagarik Suraksha Sanhita 2023",
    "bsa_2023": "Bharatiya Sakshya Adhiniyam 2023",
}


async def ingest_pdf(pdf_path: Path, collection) -> int:
    act_name = FILENAME_TO_ACT.get(pdf_path.stem.lower(), pdf_path.stem)

    print(f"\nParsing  : {pdf_path.name}")
    parsed = pdf_parser.parse(pdf_path)
    print(f"Pages    : {parsed['metadata']['page_count']}")

    print(f"Chunking : {pdf_path.name}")
    chunks = chunker.chunk(parsed)
    print(f"Chunks   : {len(chunks)}")

    # Inject act_name into each chunk's metadata
    for chunk in chunks:
        chunk["metadata"]["act_name"] = act_name
        chunk["metadata"]["source"] = act_name

    EMBED_BATCH = 32      # sentence-transformers batch size
    UPSERT_BATCH = 100    # ChromaDB max is 166; use 100 to stay safe

    # Embed in batches of 32
    all_embeddings: list[list[float]] = []
    total_embed_batches = (len(chunks) + EMBED_BATCH - 1) // EMBED_BATCH
    for i in range(0, len(chunks), EMBED_BATCH):
        batch_texts = [c["text"] for c in chunks[i : i + EMBED_BATCH]]
        batch_embeddings = await embedder.embed(batch_texts, mode="local")
        all_embeddings.extend(batch_embeddings)
        print(f"  Embedded batch {i // EMBED_BATCH + 1}/{total_embed_batches}", end="\r")
    print()

    # Upsert into ChromaDB in batches (hard limit ~166 per call)
    ids = [f"{pdf_path.stem}_chunk_{c['metadata']['chunk_index']}" for c in chunks]
    documents = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    total_upsert_batches = (len(chunks) + UPSERT_BATCH - 1) // UPSERT_BATCH
    for i in range(0, len(chunks), UPSERT_BATCH):
        collection.upsert(
            ids=ids[i : i + UPSERT_BATCH],
            embeddings=all_embeddings[i : i + UPSERT_BATCH],
            documents=documents[i : i + UPSERT_BATCH],
            metadatas=metadatas[i : i + UPSERT_BATCH],
        )
        print(f"  Upserted batch {i // UPSERT_BATCH + 1}/{total_upsert_batches}", end="\r")
    print()

    print(f"Ingested : {len(chunks)} chunks from {pdf_path.name}")
    return len(chunks)


async def main():
    parser = argparse.ArgumentParser(description="Ingest legal corpus PDFs into ChromaDB")
    parser.add_argument("--pdf_dir", type=str, default="./corpus_pdfs", help="Directory containing corpus PDFs")
    args = parser.parse_args()

    pdf_dir = Path(args.pdf_dir)
    if not pdf_dir.exists():
        print(f"Error: PDF directory '{pdf_dir}' does not exist.")
        sys.exit(1)

    pdf_files = sorted(pdf_dir.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in '{pdf_dir}'.")
        sys.exit(1)

    collection = get_or_create_collection(COLLECTION_CORPUS)
    totals: dict[str, int] = {}

    for pdf_path in pdf_files:
        try:
            count = await ingest_pdf(pdf_path, collection)
            totals[pdf_path.name] = count
        except ValueError as e:
            print(f"Skipping {pdf_path.name}: {e}")
        except Exception as e:
            print(f"Error processing {pdf_path.name}: {e}")

    print("\n── Summary ──────────────────────────────────")
    for filename, count in totals.items():
        print(f"  {filename:<45} {count:>6} chunks")
    print(f"  {'TOTAL':<45} {sum(totals.values()):>6} chunks")
    print("─────────────────────────────────────────────")


if __name__ == "__main__":
    asyncio.run(main())
