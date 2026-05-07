"""
scripts/evaluate_retrieval.py
==============================
Experiments 1 & 2 for the research paper:

  Experiment 1 — Retrieval Performance Comparison
    Baselines vs proposed multi-source system across 6 IR metrics.

  Experiment 2 — Ablation Study
    Shows the contribution of each pipeline component
    (multi-query expansion, multi-source retrieval, cross-encoder reranking).

Run from the project root:
    cd C:/Major_Project/legal-ai
    python scripts/evaluate_retrieval.py

Outputs (written to  scripts/results/):
    exp1_retrieval_comparison.csv
    exp2_ablation.csv
    fig1_recall_at_k.png  /  .pdf
    fig2_precision_at_k.png  /  .pdf
    fig3_ablation_ndcg_bar.png  /  .pdf
    paper_tables_latex.txt     ← copy-paste directly into the paper
    raw_scores.json            ← all per-query scores for auditing
"""

import asyncio
import csv
import json
import math
import os
import sys
import time
from pathlib import Path

# ── path setup — run from project root ───────────────────────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import config  # noqa: E402
from db.chroma_client import get_or_create_collection  # noqa: E402
from services.embedder import embed as _embed  # noqa: E402
from services.multi_query import expand_query  # noqa: E402

# ── output directory ──────────────────────────────────────────────────────────
RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

# ── evaluation hyper-parameters ───────────────────────────────────────────────
K_VALUES   = [1, 3, 5, 10, 20]   # the K values for Recall@K and Precision@K
NDCG_K     = 10                   # K for nDCG
POOL_K     = 100                  # retrieval depth for building the relevance pool

# ─────────────────────────────────────────────────────────────────────────────
# 50 TEST QUERIES  (10 per legal category)
# A chunk is RELEVANT to a query when it contains ANY relevance_keyword
# (case-insensitive substring match — standard pseudo-relevance labeling)
# ─────────────────────────────────────────────────────────────────────────────
TEST_QUERIES = [
    # ── 1. Bail & Pretrial Detention ─────────────────────────────────────────
    {"id": "bail_01", "cat": "Bail & Pretrial Detention",
     "query": "anticipatory bail conditions grounds section 438 CrPC",
     "keys": ["anticipatory bail", "section 438", "438"]},

    {"id": "bail_02", "cat": "Bail & Pretrial Detention",
     "query": "bail non-bailable offence conditions section 437 CrPC magistrate",
     "keys": ["section 437", "437", "non-bailable"]},

    {"id": "bail_03", "cat": "Bail & Pretrial Detention",
     "query": "Arnesh Kumar guidelines Supreme Court police arrest bail",
     "keys": ["arnesh kumar", "arrest", "bail guidelines"]},

    {"id": "bail_04", "cat": "Bail & Pretrial Detention",
     "query": "default bail 60 days charge sheet not filed section 167 CrPC",
     "keys": ["167", "60 days", "default bail", "charge sheet not filed"]},

    {"id": "bail_05", "cat": "Bail & Pretrial Detention",
     "query": "bail cancellation grounds section 439 High Court Supreme Court",
     "keys": ["section 439", "439", "bail cancel"]},

    {"id": "bail_06", "cat": "Bail & Pretrial Detention",
     "query": "Satender Kumar Antil Supreme Court bail guidelines categories",
     "keys": ["satender kumar antil", "antil", "bail categories"]},

    {"id": "bail_07", "cat": "Bail & Pretrial Detention",
     "query": "bail NDPS narcotic drugs psychotropic substances stringent conditions section 37",
     "keys": ["ndps", "narcotic", "section 37", "37"]},

    {"id": "bail_08", "cat": "Bail & Pretrial Detention",
     "query": "economic offence white collar crime bail conditions stringent",
     "keys": ["economic offence", "white collar", "bail"]},

    {"id": "bail_09", "cat": "Bail & Pretrial Detention",
     "query": "Sanjay Chandra bail 2G scam economic offence Supreme Court",
     "keys": ["sanjay chandra", "2g", "economic offence bail"]},

    {"id": "bail_10", "cat": "Bail & Pretrial Detention",
     "query": "personal surety bond bail conditions accused flight risk evidence tampering",
     "keys": ["surety", "personal bond", "flight risk", "evidence tampering"]},

    # ── 2. Criminal Offences IPC / BNS ───────────────────────────────────────
    {"id": "ipc_01", "cat": "Criminal Offences IPC/BNS",
     "query": "punishment murder death penalty imprisonment life section 302 IPC",
     "keys": ["section 302", "302", "murder", "death penalty"]},

    {"id": "ipc_02", "cat": "Criminal Offences IPC/BNS",
     "query": "culpable homicide not amounting to murder distinction section 304 IPC",
     "keys": ["section 304", "304", "culpable homicide", "not amounting to murder"]},

    {"id": "ipc_03", "cat": "Criminal Offences IPC/BNS",
     "query": "cheating fraud criminal misrepresentation section 420 IPC punishment",
     "keys": ["section 420", "420", "cheating", "fraud"]},

    {"id": "ipc_04", "cat": "Criminal Offences IPC/BNS",
     "query": "kidnapping abduction of minor section 363 IPC punishment",
     "keys": ["section 363", "363", "kidnapping", "abduction"]},

    {"id": "ipc_05", "cat": "Criminal Offences IPC/BNS",
     "query": "rape sexual assault punishment minimum sentence section 376 IPC",
     "keys": ["section 376", "376", "rape", "sexual assault"]},

    {"id": "ipc_06", "cat": "Criminal Offences IPC/BNS",
     "query": "dowry death cruelty wife section 304B 498A IPC husband in-laws",
     "keys": ["section 304b", "304b", "section 498a", "498a", "dowry"]},

    {"id": "ipc_07", "cat": "Criminal Offences IPC/BNS",
     "query": "criminal conspiracy abetment section 120B IPC elements proof",
     "keys": ["section 120b", "120b", "criminal conspiracy", "abetment"]},

    {"id": "ipc_08", "cat": "Criminal Offences IPC/BNS",
     "query": "robbery dacoity armed robbery section 390 392 IPC",
     "keys": ["section 390", "390", "section 392", "392", "robbery", "dacoity"]},

    {"id": "ipc_09", "cat": "Criminal Offences IPC/BNS",
     "query": "grievous hurt voluntarily causing hurt section 320 322 IPC",
     "keys": ["section 320", "320", "grievous hurt"]},

    {"id": "ipc_10", "cat": "Criminal Offences IPC/BNS",
     "query": "sedition anti-national speech section 124A IPC constitutional validity",
     "keys": ["section 124a", "124a", "sedition"]},

    # ── 3. Constitutional Rights ──────────────────────────────────────────────
    {"id": "const_01", "cat": "Constitutional Rights",
     "query": "right to life personal liberty article 21 constitution of India protection",
     "keys": ["article 21", "right to life", "personal liberty"]},

    {"id": "const_02", "cat": "Constitutional Rights",
     "query": "right to equality equal protection article 14 constitution arbitrary action",
     "keys": ["article 14", "right to equality", "equal protection"]},

    {"id": "const_03", "cat": "Constitutional Rights",
     "query": "freedom of speech expression article 19 reasonable restrictions",
     "keys": ["article 19", "freedom of speech", "freedom of expression"]},

    {"id": "const_04", "cat": "Constitutional Rights",
     "query": "habeas corpus writ article 32 226 fundamental rights enforcement Supreme Court",
     "keys": ["habeas corpus", "article 32", "article 226", "writ"]},

    {"id": "const_05", "cat": "Constitutional Rights",
     "query": "right against self-incrimination article 20 accused protection",
     "keys": ["article 20", "self-incrimination", "incriminate"]},

    {"id": "const_06", "cat": "Constitutional Rights",
     "query": "double jeopardy protection article 20 tried twice same offence",
     "keys": ["double jeopardy", "article 20", "tried twice", "autrefois"]},

    {"id": "const_07", "cat": "Constitutional Rights",
     "query": "Maneka Gandhi fundamental rights passport article 21 procedure established by law",
     "keys": ["maneka gandhi", "article 21", "procedure established by law"]},

    {"id": "const_08", "cat": "Constitutional Rights",
     "query": "Kesavananda Bharati basic structure doctrine constitutional amendment limits",
     "keys": ["kesavananda bharati", "kesavananda", "basic structure"]},

    {"id": "const_09", "cat": "Constitutional Rights",
     "query": "judicial review constitutional validity legislation ultra vires",
     "keys": ["judicial review", "constitutional validity", "ultra vires"]},

    {"id": "const_10", "cat": "Constitutional Rights",
     "query": "right to fair trial natural justice audi alteram partem due process",
     "keys": ["fair trial", "natural justice", "audi alteram", "due process"]},

    # ── 4. Evidence Law ───────────────────────────────────────────────────────
    {"id": "evid_01", "cat": "Evidence Law",
     "query": "burden of proof beyond reasonable doubt criminal trial evidence act",
     "keys": ["burden of proof", "reasonable doubt", "evidence act", "onus"]},

    {"id": "evid_02", "cat": "Evidence Law",
     "query": "confession police officer inadmissible section 25 evidence act",
     "keys": ["section 25", "confession", "police officer", "inadmissible"]},

    {"id": "evid_03", "cat": "Evidence Law",
     "query": "dying declaration admissibility evidentiary value section 32 evidence act",
     "keys": ["dying declaration", "section 32", "32", "admissibility"]},

    {"id": "evid_04", "cat": "Evidence Law",
     "query": "FIR first information report evidentiary value substantive evidence section 154",
     "keys": ["first information report", "fir", "section 154", "154", "evidentiary"]},

    {"id": "evid_05", "cat": "Evidence Law",
     "query": "electronic evidence digital record admissibility certificate section 65B",
     "keys": ["section 65b", "65b", "electronic evidence", "digital evidence", "certificate"]},

    {"id": "evid_06", "cat": "Evidence Law",
     "query": "expert witness opinion evidence forensic scientific admissibility",
     "keys": ["expert opinion", "expert witness", "forensic", "scientific evidence"]},

    {"id": "evid_07", "cat": "Evidence Law",
     "query": "presumption of innocence accused until proven guilty standard",
     "keys": ["presumption of innocence", "innocent until", "presumption"]},

    {"id": "evid_08", "cat": "Evidence Law",
     "query": "cross examination witness credibility impeachment hostile witness",
     "keys": ["cross examination", "cross-examination", "hostile witness", "credibility"]},

    {"id": "evid_09", "cat": "Evidence Law",
     "query": "documentary evidence primary secondary admissibility best evidence rule",
     "keys": ["documentary evidence", "primary evidence", "secondary evidence"]},

    {"id": "evid_10", "cat": "Evidence Law",
     "query": "accomplice testimony corroboration requirement conviction evidence",
     "keys": ["accomplice", "corroboration", "testimony", "approver"]},

    # ── 5. Criminal Procedure CrPC / BNSS ────────────────────────────────────
    {"id": "crpc_01", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "FIR registration cognizable offence police duty mandatory section 154 CrPC",
     "keys": ["section 154", "154", "fir", "first information report", "cognizable"]},

    {"id": "crpc_02", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "charge sheet police report filing section 173 CrPC challan",
     "keys": ["section 173", "173", "charge sheet", "police report", "challan"]},

    {"id": "crpc_03", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "discharge application framing of charges section 227 239 CrPC",
     "keys": ["section 227", "227", "section 239", "239", "discharge", "framing of charges"]},

    {"id": "crpc_04", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "quashing FIR inherent powers High Court section 482 CrPC",
     "keys": ["section 482", "482", "quashing", "inherent powers"]},

    {"id": "crpc_05", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "remand judicial custody police custody section 167 CrPC magistrate",
     "keys": ["section 167", "167", "remand", "judicial custody", "police custody"]},

    {"id": "crpc_06", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "cognizable non-cognizable offence police investigation powers arrest",
     "keys": ["cognizable", "non-cognizable", "investigation", "arrest powers"]},

    {"id": "crpc_07", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "appeal revision sessions court High Court against conviction acquittal",
     "keys": ["appeal", "revision", "sessions court", "high court", "conviction"]},

    {"id": "crpc_08", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "section 313 examination of accused court statement no oath",
     "keys": ["section 313", "313", "examination of accused", "accused statement"]},

    {"id": "crpc_09", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "summons warrant trial procedure magistrate court types",
     "keys": ["summons", "warrant", "summons trial", "warrant trial", "magistrate"]},

    {"id": "crpc_10", "cat": "Criminal Procedure CrPC/BNSS",
     "query": "acquittal reversal High Court powers appeal against acquittal",
     "keys": ["acquittal", "reversal", "appeal against acquittal", "section 378"]},
]

# ─────────────────────────────────────────────────────────────────────────────
# RELEVANCE FUNCTION
# A retrieved chunk is relevant if its text contains ANY keyword (case-insensitive)
# ─────────────────────────────────────────────────────────────────────────────
def is_relevant(chunk_text: str, query_info: dict) -> bool:
    t = chunk_text.lower()
    return any(k.lower() in t for k in query_info["keys"])


# ─────────────────────────────────────────────────────────────────────────────
# IR METRICS
# ─────────────────────────────────────────────────────────────────────────────
def precision_at_k(chunks: list[dict], query_info: dict, k: int) -> float:
    top = chunks[:k]
    if not top:
        return 0.0
    rel = sum(1 for c in top if is_relevant(c["text"], query_info))
    return rel / len(top)


def recall_at_k(chunks: list[dict], query_info: dict, k: int, total_relevant: int) -> float:
    """Recall@K = |relevant in top K| / total_relevant (from pool)."""
    if total_relevant == 0:
        return 0.0
    top = chunks[:k]
    rel = sum(1 for c in top if is_relevant(c["text"], query_info))
    return rel / total_relevant


def mean_reciprocal_rank(chunks: list[dict], query_info: dict) -> float:
    for rank, c in enumerate(chunks, start=1):
        if is_relevant(c["text"], query_info):
            return 1.0 / rank
    return 0.0


def ndcg_at_k(chunks: list[dict], query_info: dict, k: int) -> float:
    """Binary relevance nDCG@K."""
    def dcg(hits):
        return sum(h / math.log2(i + 2) for i, h in enumerate(hits[:k]))

    gains   = [1 if is_relevant(c["text"], query_info) else 0 for c in chunks[:k]]
    ideal   = sorted(gains, reverse=True)
    actual  = dcg(gains)
    perfect = dcg(ideal)
    return actual / perfect if perfect > 0 else 0.0


# ─────────────────────────────────────────────────────────────────────────────
# CHROMADB HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def _query_collection_raw(name: str, embeddings: list, top_k: int) -> list[dict]:
    col = get_or_create_collection(name)
    count = col.count()
    if count == 0:
        return []
    results = col.query(
        query_embeddings=embeddings,
        n_results=min(top_k, count),
        include=["documents", "metadatas", "distances"],
    )
    chunks = []
    seen: set[str] = set()
    for docs, metas, dists in zip(
        results.get("documents", [[]]),
        results.get("metadatas", [[]]),
        results.get("distances", [[]]),
    ):
        for doc, meta, dist in zip(docs, metas, dists):
            if doc in seen:
                continue
            seen.add(doc)
            chunks.append({
                "text":     doc,
                "metadata": meta or {},
                "score":    round(1 - dist, 4),
            })
    chunks.sort(key=lambda c: c["score"], reverse=True)
    return chunks


def _get_bm25_corpus() -> tuple[list[str], list[str]]:
    """
    Fetch up to 10 000 documents from legal_corpus for BM25 index.
    Returns (texts, ids).
    """
    col = get_or_create_collection(config.COLLECTION_CORPUS)
    total = col.count()
    if total == 0:
        return [], []

    texts, ids = [], []
    batch = 1000
    for offset in range(0, min(total, 10_000), batch):
        res = col.get(limit=batch, offset=offset, include=["documents"])
        texts.extend(res.get("documents") or [])
        ids.extend(res.get("ids") or [])
    return texts, ids


# ─────────────────────────────────────────────────────────────────────────────
# RETRIEVAL CONFIGURATIONS
# ─────────────────────────────────────────────────────────────────────────────

async def retrieve_bm25(query_info: dict, top_k: int) -> list[dict]:
    """BM25 keyword baseline — single-source (legal_corpus only)."""
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        print("  [WARN] rank_bm25 not installed. Skipping BM25 config.")
        print("         Install with:  pip install rank-bm25")
        return []

    texts, ids = _get_bm25_corpus()
    if not texts:
        return []

    tokenized = [t.lower().split() for t in texts]
    bm25      = BM25Okapi(tokenized)
    q_tokens  = query_info["query"].lower().split()
    scores    = bm25.get_scores(q_tokens)

    # Pair and sort
    indexed = sorted(zip(scores, texts), key=lambda x: x[0], reverse=True)
    return [
        {"text": txt, "metadata": {}, "score": round(float(sc), 4)}
        for sc, txt in indexed[:top_k]
    ]


async def retrieve_dense_single(query_info: dict, top_k: int) -> list[dict]:
    """
    Config B — Dense retrieval, single source (legal_corpus only).
    Single query (no expansion), no reranker.
    """
    embs = await _embed([query_info["query"]])
    return _query_collection_raw(config.COLLECTION_CORPUS, embs, top_k)


async def retrieve_dense_multi_no_rerank(query_info: dict, top_k: int) -> list[dict]:
    """
    Config C — Dense retrieval, multi-source (all 3 collections).
    Multi-query expansion, NO reranker.
    """
    queries = expand_query(query_info["query"], has_case_file=False)
    embs    = await _embed(queries)

    corpus_chunks    = _query_collection_raw(config.COLLECTION_CORPUS,     embs, top_k)
    precedent_chunks = _query_collection_raw(config.COLLECTION_PRECEDENTS,  embs, top_k)

    # Merge and deduplicate
    seen, merged = set(), []
    for c in corpus_chunks + precedent_chunks:
        if c["text"] not in seen:
            seen.add(c["text"])
            merged.append(c)

    merged.sort(key=lambda c: c["score"], reverse=True)
    return merged[:top_k]


async def retrieve_full_system(query_info: dict, top_k: int) -> list[dict]:
    """
    Config D — Full proposed system:
    Multi-query + Multi-source + BGE Cross-encoder Reranker.
    """
    from services.reranker import rerank

    queries = expand_query(query_info["query"], has_case_file=False)
    embs    = await _embed(queries)

    corpus_chunks    = _query_collection_raw(config.COLLECTION_CORPUS,     embs, top_k)
    precedent_chunks = _query_collection_raw(config.COLLECTION_PRECEDENTS,  embs, top_k)

    seen, merged = set(), []
    for c in corpus_chunks + precedent_chunks:
        if c["text"] not in seen:
            seen.add(c["text"])
            merged.append(c)
    merged.sort(key=lambda c: c["score"], reverse=True)

    # Rerank top-K with BGE cross-encoder
    candidates = merged[:top_k]
    if candidates:
        reranked = await rerank(query_info["query"], candidates, top_n=top_k)
        return reranked
    return []


# ─────────────────────────────────────────────────────────────────────────────
# ABLATION CONFIGS  (Experiment 2)
# ─────────────────────────────────────────────────────────────────────────────

async def retrieve_ablation_A(query_info: dict, top_k: int) -> list[dict]:
    """A — Single query · Single source · No reranker."""
    return await retrieve_dense_single(query_info, top_k)


async def retrieve_ablation_B(query_info: dict, top_k: int) -> list[dict]:
    """B — Multi-query · Single source · No reranker."""
    queries = expand_query(query_info["query"], has_case_file=False)
    embs    = await _embed(queries)
    return _query_collection_raw(config.COLLECTION_CORPUS, embs, top_k)


async def retrieve_ablation_C(query_info: dict, top_k: int) -> list[dict]:
    """C — Multi-query · Multi-source · No reranker."""
    return await retrieve_dense_multi_no_rerank(query_info, top_k)


async def retrieve_ablation_D(query_info: dict, top_k: int) -> list[dict]:
    """D — Multi-query · Multi-source · With reranker  (= Full System)."""
    return await retrieve_full_system(query_info, top_k)


# ─────────────────────────────────────────────────────────────────────────────
# CORE EVALUATION LOOP
# ─────────────────────────────────────────────────────────────────────────────

async def evaluate_config(
    name: str,
    retrieve_fn,
    queries: list[dict],
    pool_k: int = POOL_K,
) -> dict:
    """
    Run `retrieve_fn` on every query and compute all metrics.

    Returns a dict:
      {
        "name": str,
        "per_query": [{"id", "P@K", "R@K", "MRR", "nDCG@K", ...}],
        "aggregate": {"P@5", "R@5", "R@10", "R@20", "MRR", "nDCG@10"},
        "latency_ms_mean": float,
      }
    """
    print(f"\n  ▶ Evaluating: {name}")
    per_query_results = []
    latencies = []

    for q in queries:
        t0 = time.perf_counter()
        try:
            chunks = await retrieve_fn(q, pool_k)
        except Exception as exc:
            print(f"    [ERROR] query {q['id']}: {exc}")
            chunks = []
        elapsed = (time.perf_counter() - t0) * 1000  # ms
        latencies.append(elapsed)

        # Total relevant from the pool
        total_relevant = sum(1 for c in chunks if is_relevant(c["text"], q))
        total_relevant = max(total_relevant, 1)  # avoid div-by-zero

        row = {"id": q["id"], "category": q["cat"]}
        for k in K_VALUES:
            row[f"P@{k}"] = round(precision_at_k(chunks, q, k), 4)
            row[f"R@{k}"] = round(recall_at_k(chunks, q, k, total_relevant), 4)
        row["MRR"]       = round(mean_reciprocal_rank(chunks, q), 4)
        row["nDCG@10"]   = round(ndcg_at_k(chunks, q, NDCG_K), 4)
        per_query_results.append(row)
        print(f"    [{q['id']:9s}]  P@5={row['P@5']:.3f}  R@10={row['R@10']:.3f}  "
              f"MRR={row['MRR']:.3f}  nDCG@10={row['nDCG@10']:.3f}  ({elapsed:.0f}ms)")

    # Aggregate averages
    n = len(per_query_results)
    aggregate = {}
    for k in K_VALUES:
        aggregate[f"P@{k}"]  = round(sum(r[f"P@{k}"]  for r in per_query_results) / n, 4)
        aggregate[f"R@{k}"]  = round(sum(r[f"R@{k}"]  for r in per_query_results) / n, 4)
    aggregate["MRR"]      = round(sum(r["MRR"]     for r in per_query_results) / n, 4)
    aggregate["nDCG@10"]  = round(sum(r["nDCG@10"] for r in per_query_results) / n, 4)

    mean_lat = round(sum(latencies) / len(latencies), 1) if latencies else 0.0

    print(f"    ── Aggregate: P@5={aggregate['P@5']:.4f}  R@10={aggregate['R@10']:.4f}  "
          f"MRR={aggregate['MRR']:.4f}  nDCG@10={aggregate['nDCG@10']:.4f}  "
          f"avg_latency={mean_lat:.0f}ms")

    return {
        "name":              name,
        "per_query":         per_query_results,
        "aggregate":         aggregate,
        "latency_ms_mean":   mean_lat,
    }


# ─────────────────────────────────────────────────────────────────────────────
# CSV WRITERS
# ─────────────────────────────────────────────────────────────────────────────

def write_aggregate_csv(results: list[dict], path: Path):
    """Write one row per configuration with all aggregate metrics."""
    fields = ["System", "P@1", "P@3", "P@5", "R@5", "R@10", "R@20",
              "MRR", "nDCG@10", "Avg_Latency_ms"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in results:
            agg = r["aggregate"]
            w.writerow({
                "System":         r["name"],
                "P@1":            agg.get("P@1",  "—"),
                "P@3":            agg.get("P@3",  "—"),
                "P@5":            agg.get("P@5",  "—"),
                "R@5":            agg.get("R@5",  "—"),
                "R@10":           agg.get("R@10", "—"),
                "R@20":           agg.get("R@20", "—"),
                "MRR":            agg.get("MRR",  "—"),
                "nDCG@10":        agg.get("nDCG@10", "—"),
                "Avg_Latency_ms": r.get("latency_ms_mean", "—"),
            })
    print(f"  CSV saved → {path}")


# ─────────────────────────────────────────────────────────────────────────────
# FIGURE GENERATION
# ─────────────────────────────────────────────────────────────────────────────

def setup_matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        # IEEE single-column style
        "font.family":       "serif",
        "font.serif":        ["Times New Roman", "Times", "DejaVu Serif"],
        "font.size":         9,
        "axes.titlesize":    10,
        "axes.labelsize":    9,
        "xtick.labelsize":   8,
        "ytick.labelsize":   8,
        "legend.fontsize":   8,
        "legend.framealpha": 0.85,
        "figure.dpi":        150,
        "savefig.dpi":       300,
        "savefig.bbox":      "tight",
        "axes.spines.top":   False,
        "axes.spines.right": False,
        "axes.grid":         True,
        "grid.alpha":        0.3,
        "grid.linestyle":    "--",
        "lines.linewidth":   1.6,
        "lines.markersize":  5,
    })
    return plt


def plot_recall_at_k(exp1_results: list[dict], save_dir: Path):
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(3.5, 2.8))

    styles = [
        ("s--", "#555555"),   # BM25
        ("o-",  "#0072B2"),   # Dense Single
        ("^-",  "#E69F00"),   # Dense Multi
        ("D-",  "#009E73"),   # Full System
    ]

    for (marker_style, color), r in zip(styles, exp1_results):
        y = [r["aggregate"].get(f"R@{k}", 0) for k in K_VALUES]
        ax.plot(K_VALUES, y, marker_style, color=color,
                label=r["name"], markerfacecolor="white", markeredgewidth=1.5)

    ax.set_xlabel("K  (number of retrieved documents)")
    ax.set_ylabel("Recall@K")
    ax.set_title("Fig. 1: Recall@K — Retrieval System Comparison")
    ax.set_xticks(K_VALUES)
    ax.set_ylim(0, 1.05)
    ax.legend(loc="lower right", frameon=True)
    plt.tight_layout()

    for ext in ("png", "pdf"):
        p = save_dir / f"fig1_recall_at_k.{ext}"
        fig.savefig(p)
        print(f"  Figure saved → {p}")
    plt.close(fig)


def plot_precision_at_k(exp1_results: list[dict], save_dir: Path):
    plt = setup_matplotlib()
    fig, ax = plt.subplots(figsize=(3.5, 2.8))

    styles = [
        ("s--", "#555555"),
        ("o-",  "#0072B2"),
        ("^-",  "#E69F00"),
        ("D-",  "#009E73"),
    ]

    for (marker_style, color), r in zip(styles, exp1_results):
        y = [r["aggregate"].get(f"P@{k}", 0) for k in K_VALUES]
        ax.plot(K_VALUES, y, marker_style, color=color,
                label=r["name"], markerfacecolor="white", markeredgewidth=1.5)

    ax.set_xlabel("K  (number of retrieved documents)")
    ax.set_ylabel("Precision@K")
    ax.set_title("Fig. 2: Precision@K — Retrieval System Comparison")
    ax.set_xticks(K_VALUES)
    ax.set_ylim(0, 1.05)
    ax.legend(loc="upper right", frameon=True)
    plt.tight_layout()

    for ext in ("png", "pdf"):
        p = save_dir / f"fig2_precision_at_k.{ext}"
        fig.savefig(p)
        print(f"  Figure saved → {p}")
    plt.close(fig)


def plot_ablation_bar(exp2_results: list[dict], save_dir: Path):
    plt  = setup_matplotlib()
    import numpy as np

    configs = [r["name"] for r in exp2_results]
    ndcg    = [r["aggregate"]["nDCG@10"] for r in exp2_results]
    mrr     = [r["aggregate"]["MRR"]     for r in exp2_results]
    p5      = [r["aggregate"]["P@5"]     for r in exp2_results]

    x   = np.arange(len(configs))
    w   = 0.26
    fig, ax = plt.subplots(figsize=(5.0, 3.0))

    bars1 = ax.bar(x - w,   ndcg, w, label="nDCG@10", color="#0072B2", alpha=0.88)
    bars2 = ax.bar(x,        mrr,  w, label="MRR",      color="#E69F00", alpha=0.88)
    bars3 = ax.bar(x + w,    p5,   w, label="P@5",       color="#009E73", alpha=0.88)

    # Value labels on bars
    for bars in (bars1, bars2, bars3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.012,
                    f"{h:.3f}", ha="center", va="bottom", fontsize=6.5)

    ax.set_xticks(x)
    ax.set_xticklabels(configs, fontsize=8)
    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.15)
    ax.set_title("Fig. 3: Ablation Study — Component Contribution")
    ax.legend(loc="upper left", frameon=True)
    plt.tight_layout()

    for ext in ("png", "pdf"):
        p = save_dir / f"fig3_ablation_bar.{ext}"
        fig.savefig(p)
        print(f"  Figure saved → {p}")
    plt.close(fig)


# ─────────────────────────────────────────────────────────────────────────────
# LATEX TABLE GENERATOR
# ─────────────────────────────────────────────────────────────────────────────

def build_latex_tables(exp1: list[dict], exp2: list[dict]) -> str:
    lines = []

    # ── Table 1: Experiment 1 ─────────────────────────────────────────────────
    lines += [
        r"% ── TABLE 1: Retrieval Performance Comparison ─────────────────────────",
        r"\begin{table}[htbp]",
        r"  \centering",
        r"  \caption{Retrieval Performance Comparison Across Configurations "
        r"(50 Indian Legal Queries, 5 Categories). "
        r"Bold values denote the best result per column.}",
        r"  \label{tab:retrieval_comparison}",
        r"  \begin{tabular}{lcccccc}",
        r"    \hline",
        r"    \textbf{System} & \textbf{P@5} & \textbf{R@5} & \textbf{R@10} & "
        r"\textbf{R@20} & \textbf{MRR} & \textbf{nDCG@10} \\",
        r"    \hline",
    ]

    # Find best per column
    metrics = ["P@5", "R@5", "R@10", "R@20", "MRR", "nDCG@10"]
    best = {m: max(r["aggregate"].get(m, 0) for r in exp1) for m in metrics}

    for r in exp1:
        agg  = r["aggregate"]
        name = r["name"]
        is_last = (r == exp1[-1])

        def cell(m):
            v = agg.get(m, 0)
            s = f"{v:.4f}"
            return f"\\textbf{{{s}}}" if v == best[m] else s

        row = "    " + (" & ".join([name] + [cell(m) for m in metrics])) + r" \\"
        lines.append(row)
        if is_last:
            lines.append(r"    \hline")

    lines += [
        r"  \end{tabular}",
        r"\end{table}",
        "",
    ]

    # ── Table 2: Experiment 2 (Ablation) ─────────────────────────────────────
    lines += [
        r"% ── TABLE 2: Ablation Study ──────────────────────────────────────────",
        r"\begin{table}[htbp]",
        r"  \centering",
        r"  \caption{Ablation Study: Contribution of Each Pipeline Component. "
        r"\checkmark indicates the component is active. "
        r"Bold values indicate the best result per column.}",
        r"  \label{tab:ablation}",
        r"  \begin{tabular}{lcccccc}",
        r"    \hline",
        r"    \textbf{Config} & \textbf{Multi-Query} & \textbf{Multi-Source} & "
        r"\textbf{Reranker} & \textbf{P@5} & \textbf{MRR} & \textbf{nDCG@10} \\",
        r"    \hline",
    ]

    ablation_meta = [
        ("A", r"$\times$", r"$\times$", r"$\times$"),
        ("B", r"\checkmark", r"$\times$", r"$\times$"),
        ("C", r"\checkmark", r"\checkmark", r"$\times$"),
        ("D", r"\checkmark", r"\checkmark", r"\checkmark"),
    ]

    abl_metrics = ["P@5", "MRR", "nDCG@10"]
    abl_best = {m: max(r["aggregate"].get(m, 0) for r in exp2) for m in abl_metrics}

    for (cfg_label, mq, ms, rr), r in zip(ablation_meta, exp2):
        agg = r["aggregate"]

        def acell(m):
            v = agg.get(m, 0)
            s = f"{v:.4f}"
            return f"\\textbf{{{s}}}" if v == abl_best[m] else s

        row = (f"    {cfg_label} & {mq} & {ms} & {rr} & "
               f"{acell('P@5')} & {acell('MRR')} & {acell('nDCG@10')}"
               r" \\")
        lines.append(row)

    lines += [
        r"    \hline",
        r"  \end{tabular}",
        r"\end{table}",
        "",
    ]

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

async def main():
    print("=" * 68)
    print("  LEGAL RAG — RETRIEVAL EVALUATION")
    print("  Experiments 1 & 2")
    print(f"  Queries : {len(TEST_QUERIES)} | Pool K : {POOL_K}")
    print(f"  Mode    : {config.MODE}")
    print("=" * 68)

    # ── Warm-up: load embedding model once ────────────────────────────────────
    print("\n[0] Warming up embedding model …")
    t0 = time.perf_counter()
    await _embed(["warm up"])
    print(f"    Embedding model ready in {(time.perf_counter()-t0)*1000:.0f} ms")

    # ─────────────────────────────────────────────────────────────────────────
    # EXPERIMENT 1 — 4 configurations
    # ─────────────────────────────────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  EXPERIMENT 1: Retrieval Performance Comparison")
    print("=" * 68)

    exp1_configs = [
        ("BM25 (Baseline)",           retrieve_bm25),
        ("Dense Single-Source",        retrieve_dense_single),
        ("Dense Multi-Source",         retrieve_dense_multi_no_rerank),
        ("Ours (Multi-Query+Multi-Src+Rerank)", retrieve_full_system),
    ]

    exp1_results = []
    for name, fn in exp1_configs:
        result = await evaluate_config(name, fn, TEST_QUERIES, pool_k=POOL_K)
        exp1_results.append(result)

    # ─────────────────────────────────────────────────────────────────────────
    # EXPERIMENT 2 — Ablation
    # ─────────────────────────────────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  EXPERIMENT 2: Ablation Study")
    print("  A = Single-Query + Single-Src + No Reranker")
    print("  B = Multi-Query  + Single-Src + No Reranker")
    print("  C = Multi-Query  + Multi-Src  + No Reranker")
    print("  D = Multi-Query  + Multi-Src  + Reranker  (Full System)")
    print("=" * 68)

    exp2_configs = [
        ("A — Single-Query / Single-Src",   retrieve_ablation_A),
        ("B — Multi-Query / Single-Src",    retrieve_ablation_B),
        ("C — Multi-Query / Multi-Src",     retrieve_ablation_C),
        ("D — Full System",                 retrieve_ablation_D),
    ]

    exp2_results = []
    for name, fn in exp2_configs:
        result = await evaluate_config(name, fn, TEST_QUERIES, pool_k=POOL_K)
        exp2_results.append(result)

    # ─────────────────────────────────────────────────────────────────────────
    # SAVE CSV FILES
    # ─────────────────────────────────────────────────────────────────────────
    print("\n[SAVING] CSV files …")
    write_aggregate_csv(exp1_results, RESULTS_DIR / "exp1_retrieval_comparison.csv")
    write_aggregate_csv(exp2_results, RESULTS_DIR / "exp2_ablation.csv")

    # Raw per-query scores
    raw = {
        "experiment_1": [{"name": r["name"], "per_query": r["per_query"]} for r in exp1_results],
        "experiment_2": [{"name": r["name"], "per_query": r["per_query"]} for r in exp2_results],
    }
    raw_path = RESULTS_DIR / "raw_scores.json"
    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=2)
    print(f"  Raw scores saved → {raw_path}")

    # ─────────────────────────────────────────────────────────────────────────
    # GENERATE FIGURES
    # ─────────────────────────────────────────────────────────────────────────
    print("\n[FIGURES] Generating publication-quality figures …")
    try:
        plot_recall_at_k(exp1_results,     RESULTS_DIR)
        plot_precision_at_k(exp1_results,  RESULTS_DIR)
        plot_ablation_bar(exp2_results,    RESULTS_DIR)
    except ImportError:
        print("  [WARN] matplotlib not installed — skipping figures.")
        print("         Install with:  pip install matplotlib numpy")

    # ─────────────────────────────────────────────────────────────────────────
    # GENERATE LATEX TABLES
    # ─────────────────────────────────────────────────────────────────────────
    print("\n[LATEX] Generating paper tables …")
    latex = build_latex_tables(exp1_results, exp2_results)
    latex_path = RESULTS_DIR / "paper_tables_latex.txt"
    with open(latex_path, "w", encoding="utf-8") as f:
        f.write(latex)
    print(f"  LaTeX tables saved → {latex_path}")

    # ─────────────────────────────────────────────────────────────────────────
    # PRINT FINAL SUMMARY TO CONSOLE
    # ─────────────────────────────────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  EXPERIMENT 1 — FINAL SUMMARY")
    print(f"  {'System':<42} {'P@5':>6} {'R@10':>6} {'MRR':>6} {'nDCG@10':>8}")
    print("  " + "-" * 66)
    for r in exp1_results:
        agg = r["aggregate"]
        print(f"  {r['name']:<42} {agg['P@5']:>6.4f} {agg['R@10']:>6.4f} "
              f"{agg['MRR']:>6.4f} {agg['nDCG@10']:>8.4f}")

    print("\n  EXPERIMENT 2 — ABLATION SUMMARY")
    print(f"  {'Config':<42} {'P@5':>6} {'R@10':>6} {'MRR':>6} {'nDCG@10':>8}")
    print("  " + "-" * 66)
    for r in exp2_results:
        agg = r["aggregate"]
        print(f"  {r['name']:<42} {agg['P@5']:>6.4f} {agg['R@10']:>6.4f} "
              f"{agg['MRR']:>6.4f} {agg['nDCG@10']:>8.4f}")

    print("\n" + "=" * 68)
    print("  ALL RESULTS SAVED TO:  scripts/results/")
    print("=" * 68)


if __name__ == "__main__":
    asyncio.run(main())
