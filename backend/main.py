import sys
from pathlib import Path

# Ensure backend/ is on sys.path regardless of where uvicorn is launched from
_BACKEND_DIR = Path(__file__).parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import ingest, chat, cases
from db.chroma_client import init_collections
from config import FRONTEND_URL, BACKEND_PORT

app = FastAPI(title="Legal AI", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(cases.router, prefix="/api")


@app.on_event("startup")
async def startup():
    init_collections()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/health/ollama")
async def health_ollama():
    """Check if Ollama is running and return available models."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.get("http://localhost:11434/api/tags")
            data = res.json()
            models = [m["name"] for m in data.get("models", [])]
            return {"status": "ok", "models": models}
    except Exception as e:
        return {"status": "error", "message": str(e), "models": []}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=BACKEND_PORT, reload=True)
