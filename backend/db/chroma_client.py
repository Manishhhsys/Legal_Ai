import chromadb
from chromadb.config import Settings
from typing import Any
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CHROMA_PATH, COLLECTION_CASE_DOCS, COLLECTION_CORPUS, COLLECTION_PRECEDENTS

_client: Any = None


def get_client() -> Any:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(
            path=CHROMA_PATH,
            settings=Settings(anonymized_telemetry=False),
        )
    return _client


def get_or_create_collection(name: str) -> chromadb.Collection:
    client = get_client()
    return client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"},
    )


def get_collection(name: str) -> chromadb.Collection:
    client = get_client()
    return client.get_collection(name=name)


def init_collections() -> None:
    """Create all 3 collections on startup if they don't exist."""
    get_or_create_collection(COLLECTION_CASE_DOCS)
    get_or_create_collection(COLLECTION_CORPUS)
    get_or_create_collection(COLLECTION_PRECEDENTS)
