"""
Mode-aware embedding router.

Local mode:  sentence-transformers BAAI/bge-m3 (loaded once at module level)
Online mode: POST to CLOUD_EMBED_URL (added in Phase 3)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# ── Local model singleton ────────────────────────────────────────────────────
_local_model = None


def _get_local_model():
    global _local_model
    if _local_model is None:
        from sentence_transformers import SentenceTransformer
        _local_model = SentenceTransformer(config.LOCAL_EMBED_MODEL)
    return _local_model


# ── Public API ───────────────────────────────────────────────────────────────

async def embed(texts: list[str], mode: str | None = None) -> list[list[float]]:
    """
    Embed a list of texts. Returns list of float vectors.

    Args:
        texts: list of strings to embed
        mode:  "local" | "online" — defaults to config.MODE if not provided
    """
    effective_mode = mode or config.MODE

    if effective_mode == "local":
        return _embed_local(texts)
    else:
        return await _embed_online(texts)


def _embed_local(texts: list[str]) -> list[list[float]]:
    model = _get_local_model()
    embeddings = model.encode(
        texts,
        batch_size=32,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return embeddings.tolist()


async def _embed_online(texts: list[str]) -> list[list[float]]:
    import httpx

    if not config.CLOUD_EMBED_URL:
        raise ValueError("CLOUD_EMBED_URL is not set in environment. Cannot use online embedding.")

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            config.CLOUD_EMBED_URL,
            json={"texts": texts},
        )
        response.raise_for_status()
        return response.json()["embeddings"]
