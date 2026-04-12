import os
from dotenv import load_dotenv

load_dotenv()

MODE = os.getenv("MODE", "local")                          # "local" | "online"
KANOON_ENABLED = os.getenv("KANOON_ENABLED", "1") == "1"  # True | False

LOCAL_LLM_MODEL = os.getenv("LOCAL_LLM_MODEL", "mistral:7b-instruct")
LOCAL_EMBED_MODEL = os.getenv("LOCAL_EMBED_MODEL", "BAAI/bge-m3")
LOCAL_RERANKER_MODEL = os.getenv("LOCAL_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
CLOUD_EMBED_URL = os.getenv("CLOUD_EMBED_URL", "")
CLOUD_RERANKER_URL = os.getenv("CLOUD_RERANKER_URL", "")

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
COLLECTION_CASE_DOCS = "case_documents"
COLLECTION_CORPUS = "legal_corpus"
COLLECTION_PRECEDENTS = "case_precedents"

BACKEND_PORT = int(os.getenv("BACKEND_PORT", "8000"))
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")

# Retrieval config
RETRIEVAL_TOP_K = 30       # chunks fetched from ChromaDB before reranking (increased for richer case_doc coverage)
RERANK_TOP_N = 9           # chunks passed to LLM after reranking (increased so more case_doc facts reach the LLM)
MULTI_QUERY_COUNT = 5      # number of query variants generated
