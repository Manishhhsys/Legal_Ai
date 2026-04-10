"""
One-time script to scrape landmark SC/HC judgments into the case_precedents collection.

Usage:
    python scripts/scrape_sc_judgments.py

Requires KANOON_ENABLED=1 (or it will exit early).
Rate-limited to 2.5s between requests to respect IndianKanoon.
"""
import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

import httpx
from bs4 import BeautifulSoup

from services import chunker, embedder
from db.chroma_client import get_or_create_collection
from config import COLLECTION_PRECEDENTS, KANOON_ENABLED

RATE_LIMIT_DELAY = 2.5
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LegalAI-Research/1.0)"}

# (case_name, indiankanoon_url, year, area_of_law)
LANDMARK_CASES = [
    # Constitutional
    ("Maneka Gandhi vs Union of India", "https://indiankanoon.org/doc/1766147/", 1978, "constitutional"),
    ("Kesavananda Bharati vs State of Kerala", "https://indiankanoon.org/doc/257876/", 1973, "constitutional"),
    ("Minerva Mills vs Union of India", "https://indiankanoon.org/doc/1939993/", 1980, "constitutional"),
    ("S.R. Bommai vs Union of India", "https://indiankanoon.org/doc/60799/", 1994, "constitutional"),
    ("A.K. Gopalan vs State of Madras", "https://indiankanoon.org/doc/1857950/", 1950, "constitutional"),
    ("Indira Nehru Gandhi vs Raj Narain", "https://indiankanoon.org/doc/1091011/", 1975, "constitutional"),
    ("Vishaka vs State of Rajasthan", "https://indiankanoon.org/doc/1031794/", 1997, "constitutional"),
    ("Puttaswamy vs Union of India (Privacy)", "https://indiankanoon.org/doc/91938676/", 2017, "constitutional"),
    # Bail
    ("Arnesh Kumar vs State of Bihar", "https://indiankanoon.org/doc/35170484/", 2014, "bail"),
    ("Sanjay Chandra vs CBI", "https://indiankanoon.org/doc/1233519/", 2011, "bail"),
    ("Satender Kumar Antil vs CBI", "https://indiankanoon.org/doc/103323212/", 2021, "bail"),
    ("Gudikanti Narasimhulu vs Public Prosecutor", "https://indiankanoon.org/doc/1827592/", 1977, "bail"),
    ("Hussainara Khatoon vs State of Bihar", "https://indiankanoon.org/doc/1733004/", 1979, "bail"),
    ("Dataram Singh vs State of Uttar Pradesh", "https://indiankanoon.org/doc/109050123/", 2018, "bail"),
    # Criminal Law
    ("Bachan Singh vs State of Punjab", "https://indiankanoon.org/doc/596436/", 1980, "criminal"),
    ("Machhi Singh vs State of Punjab", "https://indiankanoon.org/doc/760823/", 1983, "criminal"),
    ("K.M. Nanavati vs State of Maharashtra", "https://indiankanoon.org/doc/1873900/", 1961, "criminal"),
    ("Sharad Birdhichand Sarda vs State of Maharashtra", "https://indiankanoon.org/doc/1134484/", 1984, "criminal"),
    ("State of Maharashtra vs Mahmood", "https://indiankanoon.org/doc/1630044/", 1963, "criminal"),
    ("Yogendra Pratap Singh vs Savitri Pandey", "https://indiankanoon.org/doc/132516930/", 2014, "criminal"),
    ("Lalita Kumari vs Govt of UP", "https://indiankanoon.org/doc/25796478/", 2013, "criminal"),
    ("Sakiri Vasu vs State of UP", "https://indiankanoon.org/doc/1165197/", 2007, "criminal"),
    # Evidence
    ("Tomaso Bruno vs State of UP", "https://indiankanoon.org/doc/8565926/", 2015, "evidence"),
    ("Pakala Narayana Swami vs King Emperor", "https://indiankanoon.org/doc/583784/", 1939, "evidence"),
    ("Rammi vs State of Madhya Pradesh", "https://indiankanoon.org/doc/1308573/", 1999, "evidence"),
    ("Hanumant vs State of Madhya Pradesh", "https://indiankanoon.org/doc/1347451/", 1952, "evidence"),
    ("State of UP vs Deoman Upadhyaya", "https://indiankanoon.org/doc/1630979/", 1960, "evidence"),
    # Contract / Civil
    ("Carlill vs Carbolic Smoke Ball Co", "https://indiankanoon.org/doc/1975902/", 1893, "contract"),
    ("Hadley vs Baxendale", "https://indiankanoon.org/doc/393744/", 1854, "contract"),
    ("Satyabrata Ghose vs Mugneeram Bangur", "https://indiankanoon.org/doc/533037/", 1954, "contract"),
    ("M.C. Mehta vs Union of India (Oleum Gas)", "https://indiankanoon.org/doc/472190/", 1987, "civil"),
    ("Donoghue vs Stevenson (Negligence)", "https://indiankanoon.org/doc/1830041/", 1932, "civil"),
    # Family Law
    ("Shah Bano vs Mohd. Ahmed Khan", "https://indiankanoon.org/doc/823221/", 1985, "family"),
    ("Sarla Mudgal vs Union of India", "https://indiankanoon.org/doc/498121/", 1995, "family"),
    ("Mary Roy vs State of Kerala", "https://indiankanoon.org/doc/1709578/", 1986, "family"),
    # Property
    ("State of Maharashtra vs Sindhi Housing Society", "https://indiankanoon.org/doc/626518/", 1976, "property"),
    # Anticipatory Bail
    ("Gurbaksh Singh Sibbia vs State of Punjab", "https://indiankanoon.org/doc/1577972/", 1980, "bail"),
    ("P. Chidambaram vs CBI", "https://indiankanoon.org/doc/130898959/", 2019, "bail"),
    # Quashing / CrPC 482
    ("State of Haryana vs Bhajan Lal", "https://indiankanoon.org/doc/198441/", 1992, "criminal"),
    ("Zandu Pharmaceutical vs Mohd. Sharaful Haque", "https://indiankanoon.org/doc/1780416/", 2004, "criminal"),
    # Child rights / POCSO
    ("Alakh Alok Srivastava vs Union of India", "https://indiankanoon.org/doc/117067059/", 2018, "criminal"),
    # Sedition / Free Speech
    ("Kedar Nath Singh vs State of Bihar", "https://indiankanoon.org/doc/873330/", 1962, "constitutional"),
    # Dowry
    ("Preeti Gupta vs State of Jharkhand", "https://indiankanoon.org/doc/1245132/", 2010, "criminal"),
    # NI Act cheque bounce
    ("Dashrath Rupsingh Rathod vs State of Maharashtra", "https://indiankanoon.org/doc/165419908/", 2014, "commercial"),
    ("Meters and Instruments vs Kanchan Mehta", "https://indiankanoon.org/doc/70908002/", 2017, "commercial"),
    # SC/ST Act
    ("Subhash Kashinath Mahajan vs State of Maharashtra", "https://indiankanoon.org/doc/65879960/", 2018, "criminal"),
    # Habeas Corpus
    ("ADM Jabalpur vs Shivkant Shukla", "https://indiankanoon.org/doc/1735815/", 1976, "constitutional"),
    # Narcotics
    ("Union of India vs Mohanlal", "https://indiankanoon.org/doc/150239124/", 2016, "criminal"),
    # RTI
    ("Central Board of Secondary Education vs Aditya Bandopadhyay", "https://indiankanoon.org/doc/1266028/", 2011, "constitutional"),
]


async def fetch_judgment_text(url: str, client: httpx.AsyncClient) -> str:
    response = await client.get(url, headers=HEADERS, timeout=30.0)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    # IndianKanoon stores judgment text in <div id="judgments"> or <div class="judgments">
    judgment_div = soup.find("div", {"id": "judgments"}) or soup.find("div", class_="judgments")
    if judgment_div:
        return judgment_div.get_text(separator="\n", strip=True)

    # Fallback: main content area
    main = soup.find("div", {"id": "main_related_links"})
    if main:
        return main.get_text(separator="\n", strip=True)

    return soup.get_text(separator="\n", strip=True)


async def main():
    if not KANOON_ENABLED:
        print("KANOON_ENABLED=0 — set it to 1 in .env to run this script.")
        sys.exit(1)

    collection = get_or_create_collection(COLLECTION_PRECEDENTS)
    total_chunks = 0
    failed = []

    async with httpx.AsyncClient() as client:
        for i, (case_name, url, year, area) in enumerate(LANDMARK_CASES):
            print(f"[{i+1}/{len(LANDMARK_CASES)}] {case_name} ({year})")
            try:
                text = await fetch_judgment_text(url, client)
                if not text or len(text) < 200:
                    print(f"  Skipping — too short or empty")
                    failed.append(case_name)
                    await asyncio.sleep(RATE_LIMIT_DELAY)
                    continue

                # Build a fake parsed dict compatible with chunker
                parsed = {
                    "pages": [{"page_num": 1, "text": text, "headings": []}],
                    "full_text": text,
                    "metadata": {"page_count": 1, "filename": case_name, "is_scanned": False},
                }
                chunks = chunker.chunk(parsed)

                # Embed in batches of 32
                EMBED_BATCH = 32
                UPSERT_BATCH = 100  # ChromaDB max ~166; use 100 to stay safe
                all_embeddings: list[list[float]] = []
                for b in range(0, len(chunks), EMBED_BATCH):
                    batch_texts = [c["text"] for c in chunks[b : b + EMBED_BATCH]]
                    batch_emb = await embedder.embed(batch_texts, mode="local")
                    all_embeddings.extend(batch_emb)

                # Build safe ID prefix
                safe_name = case_name.replace(" ", "_").replace("/", "_")[:60]
                ids = [f"{safe_name}_chunk_{c['metadata']['chunk_index']}" for c in chunks]
                documents = [c["text"] for c in chunks]
                metadatas = [
                    {
                        **c["metadata"],
                        "case_name": case_name,
                        "court": "Supreme Court of India",
                        "year": str(year),
                        "citation": url.rstrip("/").split("/")[-1],
                        "area_of_law": area,
                        "source": "kanoon_scrape",
                        "url": url,
                    }
                    for c in chunks
                ]

                # Upsert in batches (ChromaDB hard limit per call)
                for b in range(0, len(chunks), UPSERT_BATCH):
                    collection.upsert(
                        ids=ids[b : b + UPSERT_BATCH],
                        embeddings=all_embeddings[b : b + UPSERT_BATCH],
                        documents=documents[b : b + UPSERT_BATCH],
                        metadatas=metadatas[b : b + UPSERT_BATCH],
                    )
                total_chunks += len(chunks)
                print(f"  Stored {len(chunks)} chunks")

            except Exception as e:
                print(f"  Error: {e}")
                failed.append(case_name)

            await asyncio.sleep(RATE_LIMIT_DELAY)

    print(f"\n── Summary ──────────────────────────────────")
    print(f"  Total chunks stored : {total_chunks}")
    print(f"  Cases processed     : {len(LANDMARK_CASES) - len(failed)}/{len(LANDMARK_CASES)}")
    if failed:
        print(f"  Failed cases        :")
        for c in failed:
            print(f"    - {c}")
    print("─────────────────────────────────────────────")


if __name__ == "__main__":
    asyncio.run(main())
