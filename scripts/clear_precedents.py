"""
Clears and recreates the case_precedents ChromaDB collection.
Run this before re-embedding when you have bad/stale data.

Usage:
    python scripts/clear_precedents.py
"""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from db.chroma_client import get_client
from config import COLLECTION_PRECEDENTS

client = get_client()

before = client.get_or_create_collection(COLLECTION_PRECEDENTS).count()
print(f"case_precedents currently has {before} documents.")

client.delete_collection(COLLECTION_PRECEDENTS)
client.create_collection(COLLECTION_PRECEDENTS, metadata={"hnsw:space": "cosine"})

after = client.get_collection(COLLECTION_PRECEDENTS).count()
print(f"Cleared. case_precedents now has {after} documents.")
print("Run: python scripts/embed_sc_judgments.py")
