"""
Cloud Inference Server — BAAI/bge-m3 embeddings + BAAI/bge-reranker-v2-m3 reranker
Deploy this on the remote GPU/CPU machine.

Usage:
    pip install -r cloud_inference_requirements.txt
    INFERENCE_API_KEY=your-secret-key uvicorn cloud_inference_server:app \
        --host 0.0.0.0 --port 7860 --workers 1 --log-level warning

Endpoints:
    POST /embed   {"texts": [...]}                       → {"embeddings": [...]}
    POST /rerank  {"query": "...", "passages": [...]}    → {"scores": [...]}
    GET  /health                                         → {"status": "ok", ...}

Security:
    Set INFERENCE_API_KEY env var. All /embed and /rerank calls must include:
        Authorization: Bearer <key>
    /health is public (used for uptime checks).
    /docs and /redoc are disabled in production.
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

EMBED_MODEL_NAME  = os.getenv("EMBED_MODEL",  "BAAI/bge-m3")
RERANK_MODEL_NAME = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
API_KEY           = os.getenv("INFERENCE_API_KEY", "")
EMBED_BATCH_SIZE  = int(os.getenv("EMBED_BATCH_SIZE", "32"))
# Allowlist of client IPs that may call this server (comma-separated, empty = any IP)
ALLOWED_IPS       = [ip.strip() for ip in os.getenv("ALLOWED_IPS", "").split(",") if ip.strip()]

# ── Singletons ────────────────────────────────────────────────────────────
_embed_model  = None
_rerank_model = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _embed_model, _rerank_model

    log.info("Loading embedding model: %s", EMBED_MODEL_NAME)
    from sentence_transformers import SentenceTransformer
    _embed_model = SentenceTransformer(EMBED_MODEL_NAME)
    log.info("Embedding model loaded ✓")

    log.info("Loading reranker model: %s", RERANK_MODEL_NAME)
    from FlagEmbedding import FlagReranker
    import torch
    use_fp16 = torch.cuda.is_available()
    _rerank_model = FlagReranker(RERANK_MODEL_NAME, use_fp16=use_fp16,device='cuda')
    log.info("Reranker model loaded ✓ (fp16=%s, device=%s)",
             use_fp16, "cuda" if torch.cuda.is_available() else "cpu")

    log.info("Server ready — API key protection: %s", "ON" if API_KEY else "OFF (open access)")
    if not API_KEY:
        log.warning("INFERENCE_API_KEY is not set — server is publicly accessible!")
    yield
    log.info("Shutting down")


# Disable /docs and /redoc in production to avoid leaking API shape to strangers
app = FastAPI(
    title="Legal AI — Inference Server",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,    # disables /docs (Swagger UI)
    redoc_url=None,   # disables /redoc
    openapi_url=None, # disables /openapi.json entirely
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)


# ── IP allowlist guard ────────────────────────────────────────────────────
@app.middleware("http")
async def ip_allowlist(request: Request, call_next):
    if ALLOWED_IPS and request.url.path != "/health":
        client_ip = request.client.host if request.client else ""
        if client_ip not in ALLOWED_IPS:
            log.warning("Blocked request from unauthorized IP: %s %s", client_ip, request.url.path)
            return JSONResponse(status_code=403, content={"detail": "Forbidden"})
    return await call_next(request)


# ── Bearer token guard ────────────────────────────────────────────────────
def _check_auth(authorization: str | None):
    if not API_KEY:
        return  # no key set → open (use only on private/firewalled networks)
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Authorization: Bearer <key>")
    if authorization.split(" ", 1)[1] != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")


# ── Request / Response schemas ────────────────────────────────────────────
class EmbedRequest(BaseModel):
    texts: list[str]

class EmbedResponse(BaseModel):
    embeddings: list[list[float]]
    model: str
    count: int

class RerankRequest(BaseModel):
    query: str
    passages: list[str]

class RerankResponse(BaseModel):
    scores: list[float]
    model: str


# ── Routes ────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    """Public health check — no auth required."""
    return {
        "status": "ok",
        "models_loaded": _embed_model is not None and _rerank_model is not None,
        "embed_model": EMBED_MODEL_NAME,
        "rerank_model": RERANK_MODEL_NAME,
    }


@app.post("/embed", response_model=EmbedResponse)
def embed(req: EmbedRequest, authorization: str | None = Header(default=None)):
    _check_auth(authorization)

    if not req.texts:
        raise HTTPException(status_code=400, detail="texts list cannot be empty")
    if _embed_model is None:
        raise HTTPException(status_code=503, detail="Embedding model not loaded yet")

    try:
        all_embeddings: list[Any] = []
        for i in range(0, len(req.texts), EMBED_BATCH_SIZE):
            batch = req.texts[i : i + EMBED_BATCH_SIZE]
            vecs = _embed_model.encode(
                batch,
                batch_size=EMBED_BATCH_SIZE,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            all_embeddings.extend(vecs.tolist())

        return EmbedResponse(
            embeddings=all_embeddings,
            model=EMBED_MODEL_NAME,
            count=len(all_embeddings),
        )
    except Exception as e:
        log.error("Embed error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rerank", response_model=RerankResponse)
def rerank(req: RerankRequest, authorization: str | None = Header(default=None)):
    _check_auth(authorization)

    if not req.passages:
        raise HTTPException(status_code=400, detail="passages list cannot be empty")
    if _rerank_model is None:
        raise HTTPException(status_code=503, detail="Reranker model not loaded yet")

    try:
        pairs = [(req.query, passage) for passage in req.passages]
        scores = _rerank_model.compute_score(pairs, normalize=True)

        if isinstance(scores, float):
            scores = [scores]

        return RerankResponse(scores=scores, model=RERANK_MODEL_NAME)
    except Exception as e:
        log.error("Rerank error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
