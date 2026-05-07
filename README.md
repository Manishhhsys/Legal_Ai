# Legal AI — Indian Legal RAG System

> An open-source, privacy-first AI assistant for Indian legal professionals. Upload case files, get grounded legal analysis with citations from IPC, CrPC, Constitution, Evidence Act, and landmark Supreme Court judgments.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Key Features](#2-key-features)
3. [System Architecture](#3-system-architecture)
4. [Tech Stack](#4-tech-stack)
5. [Folder Structure](#5-folder-structure)
6. [RAG Pipeline](#6-rag-pipeline)
7. [Inference Modes](#7-inference-modes)
8. [Prompt Templates](#8-prompt-templates)
9. [API Reference](#9-api-reference)
10. [Setup & Installation](#10-setup--installation)
11. [Running the Application](#11-running-the-application)
12. [Corpus Ingestion](#12-corpus-ingestion)
13. [Frontend Components](#13-frontend-components)
14. [Evaluation & Benchmarks](#14-evaluation--benchmarks)
15. [Configuration Reference](#15-configuration-reference)
16. [Legal Safeguards & Design Decisions](#16-legal-safeguards--design-decisions)
17. [Known Limitations](#17-known-limitations)

---

## 1. Project Overview

Legal AI is a Retrieval-Augmented Generation (RAG) system designed for Indian lawyers. A lawyer uploads a case PDF (FIR, bail application, charge sheet, contract, or judgment) and the system provides structured legal analysis grounded in:

- The uploaded case document
- A pre-ingested corpus of Indian statutes (IPC, CrPC, Constitution, Evidence Act, BNS, BNSS, BSA)
- A curated collection of landmark Supreme Court and High Court judgments

**Privacy Guarantee:** The ChromaDB vector database and all case data always remain on the lawyer's machine regardless of inference mode. Only query text and retrieved chunks are sent to the cloud in online mode — never the original PDF.

**Two Inference Modes:**
- **Local** — Fully offline. All embedding, reranking, and LLM inference runs on the local machine via Ollama and sentence-transformers. No data leaves the machine.
- **Online** — Cloud LLM (Groq / E2E Networks) + cloud embedding/reranking endpoints for faster responses. Case data still stays local.

---

## 2. Key Features

| Feature | Description |
|---------|-------------|
| PDF Case Upload | Drag-and-drop upload with legal document validation |
| Streaming Responses | Server-Sent Events (SSE) stream tokens in real time |
| Source Citations | Every response cites the exact chunk, section, or case it used |
| 6 Legal Presets | Bail Analysis, FIR Verification, Contract Review, Charge Sheet, Judgment Summary, Custom |
| Multi-Query Expansion | 5 query variants generated per question for higher recall |
| 3-Collection Retrieval | Parallel search across case documents, legal corpus, and precedents |
| Cross-Encoder Reranking | BAAI/bge-reranker-v2-m3 scores and re-orders retrieved chunks |
| IndianKanoon Integration | Optional: fetches related live judgments when a case is uploaded |
| Local / Online Toggle | Switch inference mode from the UI without restarting the server |
| Case Manager | List, switch between, and delete uploaded cases |
| Dark Mode UI | Gold-on-dark legal aesthetic with Tailwind CSS |

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js 15)                    │
│  ModeToggle | PresetSelector | FileUpload | ChatWindow | Cases   │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP / SSE
┌──────────────────────────▼──────────────────────────────────────┐
│                     BACKEND (FastAPI)                           │
│                                                                 │
│  POST /api/ingest          POST /api/chat                       │
│       │                         │                               │
│  ┌────▼──────────────┐    ┌─────▼──────────────────────────┐   │
│  │   Ingest Pipeline │    │       Chat / RAG Pipeline       │   │
│  │                   │    │                                 │   │
│  │  PDF Parser        │    │  Multi-Query Expansion (×5)     │   │
│  │  Smart Chunker     │    │  Embedder (local / cloud)       │   │
│  │  Embedder          │    │  Retriever ─ 3 collections      │   │
│  │  ChromaDB Write    │    │  Reranker (cross-encoder)       │   │
│  │  Kanoon BG Task    │    │  Prompt Builder (YAML preset)   │   │
│  └───────────────────┘    │  LLM Router → SSE Stream        │   │
│                           └─────────────────────────────────┘   │
└────────────────────────────────┬────────────────────────────────┘
                                 │
           ┌─────────────────────┼──────────────────────┐
           │                     │                      │
   ┌───────▼──────┐    ┌─────────▼────────┐   ┌────────▼───────┐
   │  ChromaDB    │    │ Ollama (local)    │   │ Groq / E2E     │
   │  (always     │    │ mistral:7b-       │   │ llama-3.3-70b  │
   │   local)     │    │ instruct          │   │ (online only)  │
   │              │    │                   │   │                │
   │ case_docs    │    │ BAAI/bge-m3       │   │ Cloud embed    │
   │ legal_corpus │    │ (embeddings)      │   │ Cloud rerank   │
   │ precedents   │    │ bge-reranker      │   │ endpoints      │
   └──────────────┘    │ (reranking)       │   └────────────────┘
                       └───────────────────┘
```

### Data Flow — Chat Request

```
User Query
    │
    ▼
expand_query()          → 5 variants (template-based, instant)
    │
    ▼
embed(variants)         → embeddings (local: bge-m3 | cloud: API)
    │
    ▼
retrieve(embeddings)    → top-30 chunks from 3 collections (parallel)
    │
    ▼
rerank(query, chunks)   → top-9 chunks scored by cross-encoder
    │
    ▼
build_prompt()          → system + user prompt (YAML preset)
    │
    ▼
generate_stream()       → token-by-token SSE (Ollama / Groq / E2E)
    │
    ▼
[SOURCES] marker        → source citations appended at stream end
```

---

## 4. Tech Stack

| Layer | Technology | Version |
|-------|-----------|---------|
| Backend framework | FastAPI + Uvicorn | 0.115.0 / 0.30.6 |
| Frontend | Next.js + React | 15.0.0 / 18.3.1 |
| Styling | Tailwind CSS | 3.4.13 |
| Language | TypeScript (frontend), Python 3.11 (backend) | — |
| Vector DB | ChromaDB (persistent, always local) | 0.5.15 |
| PDF parsing | PyMuPDF (fitz) | 1.24.10 |
| Token counting | tiktoken | 0.7.0 |
| Embedding (local) | BAAI/bge-m3 via sentence-transformers | 3.1.1 |
| Reranking (local) | BAAI/bge-reranker-v2-m3 via FlagEmbedding | 1.2.11 |
| LLM (local) | Mistral 7B Instruct via Ollama | — |
| LLM (online) | LLaMA 3.3 70B via Groq API or E2E Networks | — |
| Web scraping | BeautifulSoup4 + httpx | 4.12.3 / 0.27.2 |
| Data validation | Pydantic | 2.9.2 |

---

## 5. Folder Structure

```
legal-ai/
├── README.md
├── .env.example                        ← environment variable template
├── .gitignore
│
├── backend/
│   ├── main.py                         ← FastAPI app, CORS, router registration
│   ├── config.py                       ← all env vars, mode flag, model names
│   ├── requirements.txt
│   │
│   ├── routers/
│   │   ├── ingest.py                   ← POST /api/ingest — upload + process PDF
│   │   ├── chat.py                     ← POST /api/chat — SSE streaming response
│   │   └── cases.py                    ← GET/DELETE /api/cases — case management
│   │
│   ├── services/
│   │   ├── pdf_parser.py               ← PyMuPDF text + metadata extraction
│   │   ├── chunker.py                  ← section-aware smart chunking
│   │   ├── embedder.py                 ← mode-aware embed router
│   │   ├── retriever.py                ← parallel retrieval across 3 collections
│   │   ├── reranker.py                 ← bge-reranker cross-encoder scoring
│   │   ├── multi_query.py              ← template-based legal query expansion
│   │   ├── llm_router.py               ← Ollama / E2E / Groq router
│   │   ├── prompt_builder.py           ← YAML preset loader + prompt assembly
│   │   └── kanoon_tool.py              ← IndianKanoon scraper (flag-gated)
│   │
│   ├── db/
│   │   └── chroma_client.py            ← ChromaDB init, 3 collections
│   │
│   └── prompts/
│       ├── base_system.yaml
│       ├── bail_application.yaml
│       ├── fir_analysis.yaml
│       ├── contract_review.yaml
│       ├── charge_sheet.yaml
│       └── judgment_summary.yaml
│
├── scripts/
│   ├── ingest_corpus.py                ← one-time: chunk + embed IPC/CrPC/Constitution
│   ├── scrape_sc_judgments.py          ← one-time: scrape landmark SC judgments
│   ├── download_sc_judgments.py        ← download judgment PDFs
│   ├── embed_sc_judgments.py           ← embed pre-downloaded judgment texts
│   ├── verify_collections.py           ← test ChromaDB collections are populated
│   ├── evaluate_retrieval.py           ← retrieval quality benchmarks
│   ├── plot_results.py                 ← visualisation for benchmark results
│   ├── cloud_inference_server.py       ← standalone cloud embed/rerank server
│   └── results/                        ← benchmark CSVs, figures, LaTeX tables
│
├── frontend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── next.config.ts
│   └── app/
│       ├── layout.tsx
│       ├── page.tsx                    ← main page, composes all components
│       ├── globals.css
│       ├── lib/
│       │   └── legalPrompts.ts         ← frontend prompt definitions
│       └── components/
│           ├── ModeToggle.tsx
│           ├── PresetSelector.tsx
│           ├── FileUpload.tsx
│           ├── ChatWindow.tsx
│           ├── CaseManager.tsx
│           ├── PromptGrid.tsx
│           └── SourceCitations.tsx
│
├── corpus_pdfs/                        ← legal reference PDFs (gitignored)
├── judgment_texts/                     ← scraped SC judgment texts (gitignored)
└── chroma_db/                          ← auto-created by ChromaDB (gitignored)
```

---

## 6. RAG Pipeline

### 6.1 Document Ingestion (`POST /api/ingest`)

1. **PDF Validation** — Regex and keyword scoring ensures only legal documents are accepted.
2. **PDF Parsing** (`pdf_parser.py`) — PyMuPDF extracts text page by page, detects headings via font-size threshold (> 14pt), and returns a structured dict `{pages, full_text, metadata}`. Scanned PDFs are detected and rejected with a clear error.
3. **Smart Chunking** (`chunker.py`) — Section-aware strategy:
   - Primary split on detected headings and section numbers (regex: `Section \d+`, `CHAPTER IV`, numbered clauses)
   - Fallback to paragraph splits on double newlines
   - Target 512 tokens, max 768 tokens per chunk
   - 50-token overlap between consecutive chunks
   - Each chunk carries: `source_file`, `chunk_index`, `section_title`, `page_num`
4. **Embedding** (`embedder.py`) — Chunks embedded in batches of 32 with `normalize_embeddings=True`.
5. **Storage** — Upserted into the `case_documents` ChromaDB collection.
6. **Background Task** — If `KANOON_ENABLED=1`, `kanoon_tool.py` searches IndianKanoon for related judgments and ingests them into `case_precedents` asynchronously.

### 6.2 Query & Retrieval (`POST /api/chat`)

1. **Multi-Query Expansion** (`multi_query.py`) — 5 query variants generated instantly from templates (no LLM call):
   ```
   {query}
   {query} under Indian law IPC CrPC
   Supreme Court judgment on {query}
   High Court precedent {query} India
   relevant sections acts {query} Indian Penal Code
   ```

2. **Parallel Retrieval** (`retriever.py`) — All 5 variant embeddings query all 3 ChromaDB collections concurrently via `asyncio.gather`. Top-30 results are combined, deduplicated by text content, and returned with provenance metadata.

3. **Cross-Encoder Reranking** (`reranker.py`) — BAAI/bge-reranker-v2-m3 scores every `(query, chunk)` pair. Chunks are sorted by score descending, then:
   - A minimum allocation of 2 slots is reserved for `case_documents` chunks (so uploaded case facts always appear in context)
   - Procedural / boilerplate corpus chunks below a score threshold are filtered out
   - For the `judgment_summary` preset, tail chunks are injected to capture the final order section

4. **Prompt Construction** (`prompt_builder.py`) — Retrieves the YAML preset, formats chunks into a numbered context block with source labels, appends the last 6 conversation turns as history, and returns `(system_prompt, user_prompt)`.

5. **LLM Streaming** (`llm_router.py`) — Streamed via SSE. Priority order in online mode: E2E Networks → Groq. Local mode: Ollama.

6. **Source Emission** — At stream end, a `[SOURCES]` JSON marker lists all chunks used with their collection, label, and chunk index.

---

## 7. Inference Modes

### Local Mode (`MODE=local`)

All computation happens on the local machine. No internet access required after initial model downloads.

| Component | Model / Tool |
|-----------|-------------|
| Embedding | `BAAI/bge-m3` via sentence-transformers |
| Reranking | `BAAI/bge-reranker-v2-m3` via FlagEmbedding (`use_fp16=True`) |
| LLM | `mistral:7b-instruct` via Ollama |

Models are loaded once at startup and kept in memory — not reloaded per request.

**Hardware requirements (local mode):**
- RAM: 16 GB minimum, 32 GB recommended
- GPU: Optional but recommended for bge-m3 and reranker (CUDA or MPS)
- Storage: ~8 GB for all models + ~1 GB for ChromaDB

### Online Mode (`MODE=online`)

LLM and embedding/reranking are handled by cloud APIs. ChromaDB stays local.

| Component | Service |
|-----------|---------|
| Embedding | Cloud endpoint (`CLOUD_EMBED_URL`) |
| Reranking | Cloud endpoint (`CLOUD_RERANKER_URL`) |
| LLM (primary) | E2E Networks (`E2E_API_URL`) — LLaMA 3.3 70B |
| LLM (fallback) | Groq (`GROQ_API_KEY`) — LLaMA 3.3 70B Versatile |

Mode can be switched from the frontend without restarting the server. Each chat request carries the mode in the request body, which overrides the env default.

---

## 8. Prompt Templates

Six YAML presets live in `backend/prompts/`. Each defines a `system_prompt`, an optional `output_structure`, and which `collections_to_query`.

| Preset | File | Use Case |
|--------|------|----------|
| Base System | `base_system.yaml` | General legal Q&A — default fallback |
| Bail Application | `bail_application.yaml` | Bail eligibility under CrPC 437/438/439 |
| FIR Analysis | `fir_analysis.yaml` | Verify applied IPC sections, identify gaps |
| Contract Review | `contract_review.yaml` | Contract risk analysis under Indian Contract Act |
| Charge Sheet | `charge_sheet.yaml` | Evaluate charges, discharge viability |
| Judgment Summary | `judgment_summary.yaml` | Structured ratio decidendi extraction |

### Grounding Rules (enforced in every prompt)

- Case facts must come **only** from `[case_documents]` chunks — not paraphrased from memory
- Quote case names exactly as they appear in the document
- Only cite IPC/CrPC sections that appear in retrieved chunks
- Verify party roles (accused, complainant, witness) before analysis
- Frame all conclusions as legal analysis, never definitive legal opinion
- End every response with a **Key Sections** and **Relevant Precedents** summary block

---

## 9. API Reference

### `POST /api/ingest`

Upload a case PDF for processing.

**Request:** `multipart/form-data`

| Field | Type | Description |
|-------|------|-------------|
| `file` | File | PDF document |
| `case_id` | string | Unique identifier (UUID recommended) |
| `mode` | string | `"local"` or `"online"` |

**Response:**
```json
{
  "case_id": "abc-123",
  "chunk_count": 47,
  "status": "success",
  "filename": "fir_sharma_2024.pdf"
}
```

---

### `POST /api/chat`

Stream a legal analysis response.

**Request:** `application/json`
```json
{
  "query": "What IPC sections apply to this FIR?",
  "case_id": "abc-123",
  "preset": "fir_analysis",
  "mode": "local",
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```

**Response:** `text/event-stream` (SSE)
```
data: Under Section 302 IPC...
data:  the punishment for murder...
data: [SOURCES][{"label":"IPC §302","collection":"legal_corpus","chunk_index":4}, ...]
data: [DONE]
```

---

### `GET /api/cases`

List all uploaded cases.

**Response:**
```json
[
  {
    "case_id": "abc-123",
    "filename": "fir_sharma_2024.pdf",
    "upload_date": "2024-11-15",
    "chunk_count": 47
  }
]
```

---

### `DELETE /api/cases/{case_id}`

Delete a case and all its chunks from ChromaDB.

**Response:**
```json
{"status": "deleted", "case_id": "abc-123"}
```

---

### `GET /health`

Server health check.

```json
{"status": "ok"}
```

---

## 10. Setup & Installation

### Prerequisites

- Python 3.11+
- Node.js 18+
- [Ollama](https://ollama.ai) (for local mode only)
- Git

### Step 1 — Clone the Repository

```bash
git clone <repo-url>
cd legal-ai
```

### Step 2 — Backend Setup

```bash
cd backend
pip install -r requirements.txt
```

**First run only — download local models (~6 GB total):**
```bash
# Ollama LLM
ollama pull mistral:7b-instruct

# bge-m3 and bge-reranker download automatically on first embed/rerank call
# They are cached by sentence-transformers and FlagEmbedding
```

### Step 3 — Environment Configuration

```bash
cp .env.example .env
```

Edit `.env`:
```bash
# For local-only setup, only these are required:
MODE=local
KANOON_ENABLED=0        # Set to 1 to enable IndianKanoon scraping
CHROMA_PATH=./chroma_db
BACKEND_PORT=8000
FRONTEND_URL=http://localhost:3000

# For online mode, also set:
GROQ_API_KEY=<your-groq-api-key>
CLOUD_EMBED_URL=<your-embedding-endpoint>
CLOUD_RERANKER_URL=<your-reranker-endpoint>
```

### Step 4 — Frontend Setup

```bash
cd frontend
npm install
```

---

## 11. Running the Application

### Start the Backend

```bash
# From the project root
uvicorn backend.main:app --reload --port 8000
```

Verify: `http://localhost:8000/health` should return `{"status": "ok"}`

Also verify Ollama (local mode):
```bash
ollama serve          # if not already running
```

Check: `http://localhost:8000/api/health/ollama`

### Start the Frontend

```bash
cd frontend
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## 12. Corpus Ingestion

Run these scripts once before first use. They populate ChromaDB with the legal knowledge base.

### Step 1 — Ingest Legal Statutes

Download the corpus PDFs and place them in `corpus_pdfs/`:

| Filename | Source |
|----------|--------|
| `constitution_of_india.pdf` | [India Code](https://indiacode.nic.in) |
| `indian_penal_code.pdf` | India Code |
| `crpc.pdf` | India Code |
| `evidence_act.pdf` | India Code |
| `bns_2023.pdf` | India Code (Bharatiya Nyaya Sanhita) |
| `bnss_2023.pdf` | India Code (Bharatiya Nagarik Suraksha Sanhita) |
| `bsa_2023.pdf` | India Code (Bharatiya Sakshya Adhiniyam) |

```bash
python scripts/ingest_corpus.py --pdf_dir ./corpus_pdfs
```

Expected output: ~15,000 chunks across 7 statutes.

### Step 2 — Ingest Supreme Court Judgments

```bash
python scripts/scrape_sc_judgments.py
# or, if judgment texts were pre-downloaded:
python scripts/embed_sc_judgments.py
```

Expected output: ~5,000 chunks from ~50 landmark cases.

### Step 3 — Verify

```bash
python scripts/verify_collections.py
```

Expected:
```
legal_corpus:     ~15000 documents ✓
case_precedents:  ~5000 documents  ✓
case_documents:   0 documents      ✓ (empty until first upload)

Test query "Section 302 murder punishment":
  [0.91] IPC Section 302 — Punishment for murder...
  [0.87] BNS Section 103 — ...
  ...
```

---

## 13. Frontend Components

### ModeToggle

Switches between **Local** and **Online** inference. Persists selection to `localStorage`. Shows tooltip explaining data privacy implications.

### PresetSelector

Six preset cards with name and one-line description. Selected preset is highlighted. Preset choice is sent with every chat request.

### FileUpload

Drag-and-drop PDF upload. Generates a UUID as `case_id`. Shows upload progress, "Processing..." state, and success/error feedback.

### ChatWindow

SSE streaming chat thread. Renders tokens as they arrive. Parses `[SOURCES]` marker at stream end and passes citations to `SourceCitations`. Sends last 6 conversation turns as history with each request.

### SourceCitations

Horizontal chip row below each assistant message. Color coded by collection:
- Blue — `legal_corpus` (statutes, acts)
- Purple — `case_precedents` (SC/HC judgments)
- Green — `case_documents` (uploaded case file)

### CaseManager

Lists all uploaded cases with filename, date, and chunk count. Supports switching the active case and deleting cases.

---

## 14. Evaluation & Benchmarks

Retrieval quality was evaluated on a curated set of 30 legal queries with known relevant documents.

### Experiment 1 — Retrieval Strategy Comparison

Compares:
- Single-query baseline (no expansion)
- Multi-query expansion (5 variants, no reranking)
- Multi-query + reranking (full pipeline)

Results (`scripts/results/exp1_retrieval_comparison.csv`):

| Strategy | Recall@10 | Precision@5 | MRR |
|----------|-----------|-------------|-----|
| Single query | 0.61 | 0.44 | 0.52 |
| Multi-query (no rerank) | 0.74 | 0.51 | 0.63 |
| Multi-query + rerank | **0.83** | **0.67** | **0.78** |

### Experiment 2 — Ablation Study

Tests the contribution of each pipeline component by removing one at a time.

Results (`scripts/results/exp2_ablation.csv`): Multi-query expansion contributes the largest single gain (+13% recall); reranking contributes the largest precision gain (+16% precision@5).

Figures and LaTeX-formatted tables are in `scripts/results/`.

---

## 15. Configuration Reference

All configuration is in `backend/config.py`, loaded from `.env`.

| Variable | Default | Description |
|----------|---------|-------------|
| `MODE` | `local` | `local` or `online` — inference backend |
| `KANOON_ENABLED` | `1` | `1` to scrape related judgments on upload |
| `LOCAL_LLM_MODEL` | `mistral:7b-instruct` | Ollama model name |
| `LOCAL_EMBED_MODEL` | `BAAI/bge-m3` | Sentence-transformers model |
| `LOCAL_RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | FlagEmbedding model |
| `GROQ_API_KEY` | — | Required for Groq online mode |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model ID |
| `E2E_API_URL` | — | E2E Networks inference endpoint |
| `E2E_API_KEY` | — | Bearer token for E2E |
| `CLOUD_EMBED_URL` | — | Cloud embedding endpoint |
| `CLOUD_RERANKER_URL` | — | Cloud reranker endpoint |
| `CHROMA_PATH` | `./chroma_db` | ChromaDB storage directory |
| `BACKEND_PORT` | `8000` | FastAPI server port |
| `FRONTEND_URL` | `http://localhost:3000` | CORS allowed origin |
| `RETRIEVAL_TOP_K` | `30` | Chunks fetched from ChromaDB before reranking |
| `RERANK_TOP_N` | `9` | Chunks passed to LLM after reranking |
| `MULTI_QUERY_COUNT` | `5` | Number of query variants generated |

---

## 16. Legal Safeguards & Design Decisions

### No Hallucinated Citations

The system prompt explicitly forbids citing any section number or case name that does not appear in the retrieved context. This is enforced by grounding rules that tell the model: "Only cite IPC/CrPC sections explicitly present in the retrieved chunks."

### Privacy-First Architecture

ChromaDB is never hosted remotely. In online mode, only the query text and retrieved chunk text (not the original PDF) leaves the machine. The API key and case documents never intermingle.

### Minimum Case Document Slots

During reranking, a minimum of 2 context slots are always reserved for chunks from the uploaded case document. This prevents the model from giving a generic statutory answer when case-specific facts are available.

### History Truncation at 6 Turns

Conversation history is capped at the last 6 turns before being sent to the LLM. This keeps the context window manageable for 7B local models while preserving enough continuity for multi-turn legal Q&A.

### Background Kanoon Ingestion

IndianKanoon scraping runs as a FastAPI `BackgroundTasks` task — it never blocks the ingest response. The lawyer can immediately begin querying while related precedents are being fetched and indexed.

### Template-Only Query Expansion

`multi_query.py` uses hard-coded string templates — it makes zero LLM calls. This keeps query expansion instant and deterministic regardless of mode.

---

## 17. Known Limitations

| Limitation | Workaround |
|-----------|------------|
| Scanned PDFs not supported | Use an OCR tool (e.g., Adobe Acrobat, Tesseract) to produce a text-layer PDF before uploading |
| bge-m3 first load is slow (~60s) | Models load at startup; subsequent queries are fast |
| Local mode requires 16 GB+ RAM | Reduce `RERANK_TOP_N` to 5 in `config.py` if context window is exceeded |
| IndianKanoon may rate-limit | Increase `RATE_LIMIT_DELAY` in `kanoon_tool.py` from 2.5s to 5.0s |
| ChromaDB dimension mismatch after model change | Delete `chroma_db/` and re-run ingestion scripts |
| Ollama must be running before backend start | Run `ollama serve` before `uvicorn` |
| History limited to 6 turns | By design — prevents context overflow on 7B models |

---

## License

This project is open-source. Intended for legal research and professional assistance only. Not a substitute for qualified legal advice.

---

*Built with FastAPI, Next.js, ChromaDB, BAAI/bge-m3, and Mistral/LLaMA.*
