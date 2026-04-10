"""
IndianKanoon scraper — only active when KANOON_ENABLED=True.
All functions are no-ops when disabled.
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from services.multi_query import extract_keywords

KANOON_BASE = "https://indiankanoon.org"
RATE_LIMIT_DELAY = 2.5
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LegalAI-Research/1.0)"}


async def search_kanoon(query: str, max_results: int = 5) -> list[dict]:
    """Search IndianKanoon and return result metadata."""
    if not config.KANOON_ENABLED:
        return []

    import httpx
    from bs4 import BeautifulSoup

    url = f"{KANOON_BASE}/search/?formInput={query}&pagenum=0"
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(url, headers=HEADERS)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    results = []

    for item in soup.select(".result")[:max_results]:
        title_tag = item.select_one(".result_title a")
        if not title_tag:
            continue
        title = title_tag.get_text(strip=True)
        href = title_tag.get("href", "")
        full_url = KANOON_BASE + href if href.startswith("/") else href

        # Try to extract year from text snippet
        snippet = item.get_text(" ", strip=True)
        import re
        year_match = re.search(r"\b(19|20)\d{2}\b", snippet)
        year = int(year_match.group(0)) if year_match else 0

        results.append({
            "title": title,
            "url": full_url,
            "year": year,
            "court": "",
            "citation": href.strip("/").split("/")[-1],
        })

    return results


async def fetch_judgment_text(url: str) -> str:
    """Fetch and extract clean judgment text from an IndianKanoon URL."""
    if not config.KANOON_ENABLED:
        return ""

    import httpx
    from bs4 import BeautifulSoup

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.get(url, headers=HEADERS)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    div = (
        soup.find("div", {"id": "judgments"})
        or soup.find("div", class_="judgments")
        or soup.find("div", {"id": "main_related_links"})
    )
    if div:
        return div.get_text(separator="\n", strip=True)
    return soup.get_text(separator="\n", strip=True)


async def ingest_kanoon_results(case_text: str, case_id: str) -> None:
    """
    Background task: search Kanoon using keywords from case_text,
    fetch judgment texts, embed and store in case_precedents collection.
    """
    if not config.KANOON_ENABLED:
        return

    from services import chunker, embedder
    from db.chroma_client import get_or_create_collection

    try:
        keywords = extract_keywords(case_text)
        if not keywords:
            return

        query = " ".join(keywords[:5])
        results = await search_kanoon(query, max_results=5)

        collection = get_or_create_collection(config.COLLECTION_PRECEDENTS)

        for result in results:
            await asyncio.sleep(RATE_LIMIT_DELAY)
            text = await fetch_judgment_text(result["url"])
            if not text or len(text) < 500:
                continue

            parsed = {
                "pages": [{"page_num": 1, "text": text, "headings": []}],
                "full_text": text,
                "metadata": {"page_count": 1, "filename": result["title"], "is_scanned": False},
            }
            chunks = chunker.chunk(parsed)
            if not chunks:
                continue

            texts = [c["text"] for c in chunks]
            embeddings = await embedder.embed(texts)

            safe = result["title"].replace(" ", "_").replace("/", "_")[:60]
            ids = [f"kanoon_{case_id}_{safe}_chunk_{c['metadata']['chunk_index']}" for c in chunks]
            metadatas = [
                {
                    **c["metadata"],
                    "case_name": result["title"],
                    "court": result.get("court", ""),
                    "year": str(result.get("year", "")),
                    "citation": result["citation"],
                    "source": "kanoon_scrape",
                    "case_id": case_id,
                    "url": result["url"],
                }
                for c in chunks
            ]

            UPSERT_BATCH = 100
            for b in range(0, len(chunks), UPSERT_BATCH):
                collection.upsert(
                    ids=ids[b : b + UPSERT_BATCH],
                    embeddings=embeddings[b : b + UPSERT_BATCH],
                    documents=texts[b : b + UPSERT_BATCH],
                    metadatas=metadatas[b : b + UPSERT_BATCH],
                )

    except Exception as e:
        # Background task — log and swallow, never crash the server
        print(f"[kanoon_tool] background ingest error: {e}")
