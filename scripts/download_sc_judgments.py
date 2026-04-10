"""
Step 1 of 2: Download all landmark SC judgment texts to disk.

Usage:
    python scripts/download_sc_judgments.py

Saves each judgment as a .txt file in ./judgment_texts/
Already-downloaded files are skipped (safe to resume if interrupted).
Run embed_sc_judgments.py after this completes.
"""
import asyncio
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

import httpx
from bs4 import BeautifulSoup
from config import KANOON_ENABLED

RATE_LIMIT_DELAY = 2.5
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LegalAI-Research/1.0)"}
OUTPUT_DIR = REPO_ROOT / "judgment_texts"

LANDMARK_CASES = [
    # (case_name, indiankanoon_url, year, area_of_law)
    # Constitutional
    ("Maneka Gandhi vs Union of India", "https://indiankanoon.org/doc/1766147/", 1978, "constitutional"),
    ("Kesavananda Bharati vs State of Kerala", "https://indiankanoon.org/doc/257876/", 1973, "constitutional"),
    ("Minerva Mills vs Union of India", "https://indiankanoon.org/doc/1939993/", 1980, "constitutional"),
    ("S.R. Bommai vs Union of India", "https://indiankanoon.org/doc/60799/", 1994, "constitutional"),
    ("A.K. Gopalan vs State of Madras", "https://indiankanoon.org/doc/1857950/", 1950, "constitutional"),
    ("Indira Nehru Gandhi vs Raj Narain", "https://indiankanoon.org/doc/1091011/", 1975, "constitutional"),
    ("Vishaka vs State of Rajasthan", "https://indiankanoon.org/doc/1031794/", 1997, "constitutional"),
    ("Puttaswamy vs Union of India (Privacy)", "https://indiankanoon.org/doc/91938676/", 2017, "constitutional"),
    ("Kedar Nath Singh vs State of Bihar", "https://indiankanoon.org/doc/873330/", 1962, "constitutional"),
    ("ADM Jabalpur vs Shivkant Shukla", "https://indiankanoon.org/doc/1735815/", 1976, "constitutional"),
    ("Central Board of Secondary Education vs Aditya Bandopadhyay", "https://indiankanoon.org/doc/1266028/", 2011, "constitutional"),
    # Bail
    ("Arnesh Kumar vs State of Bihar", "https://indiankanoon.org/doc/35170484/", 2014, "bail"),
    ("Sanjay Chandra vs CBI", "https://indiankanoon.org/doc/1233519/", 2011, "bail"),
    ("Satender Kumar Antil vs CBI", "https://indiankanoon.org/doc/103323212/", 2021, "bail"),
    ("Gudikanti Narasimhulu vs Public Prosecutor", "https://indiankanoon.org/doc/1827592/", 1977, "bail"),
    ("Hussainara Khatoon vs State of Bihar", "https://indiankanoon.org/doc/1733004/", 1979, "bail"),
    ("Dataram Singh vs State of Uttar Pradesh", "https://indiankanoon.org/doc/109050123/", 2018, "bail"),
    ("Gurbaksh Singh Sibbia vs State of Punjab", "https://indiankanoon.org/doc/1577972/", 1980, "bail"),
    ("P. Chidambaram vs CBI", "https://indiankanoon.org/doc/130898959/", 2019, "bail"),
    # Criminal
    ("Bachan Singh vs State of Punjab", "https://indiankanoon.org/doc/596436/", 1980, "criminal"),
    ("Machhi Singh vs State of Punjab", "https://indiankanoon.org/doc/760823/", 1983, "criminal"),
    ("K.M. Nanavati vs State of Maharashtra", "https://indiankanoon.org/doc/1873900/", 1961, "criminal"),
    ("Sharad Birdhichand Sarda vs State of Maharashtra", "https://indiankanoon.org/doc/1134484/", 1984, "criminal"),
    ("Lalita Kumari vs Govt of UP", "https://indiankanoon.org/doc/25796478/", 2013, "criminal"),
    ("Sakiri Vasu vs State of UP", "https://indiankanoon.org/doc/1165197/", 2007, "criminal"),
    ("State of Haryana vs Bhajan Lal", "https://indiankanoon.org/doc/198441/", 1992, "criminal"),
    ("Zandu Pharmaceutical vs Mohd. Sharaful Haque", "https://indiankanoon.org/doc/1780416/", 2004, "criminal"),
    ("Alakh Alok Srivastava vs Union of India", "https://indiankanoon.org/doc/117067059/", 2018, "criminal"),
    ("Preeti Gupta vs State of Jharkhand", "https://indiankanoon.org/doc/1245132/", 2010, "criminal"),
    ("Subhash Kashinath Mahajan vs State of Maharashtra", "https://indiankanoon.org/doc/65879960/", 2018, "criminal"),
    ("Union of India vs Mohanlal", "https://indiankanoon.org/doc/150239124/", 2016, "criminal"),
    ("Yogendra Pratap Singh vs Savitri Pandey", "https://indiankanoon.org/doc/132516930/", 2014, "criminal"),
    # Evidence
    ("Tomaso Bruno vs State of UP", "https://indiankanoon.org/doc/8565926/", 2015, "evidence"),
    ("Pakala Narayana Swami vs King Emperor", "https://indiankanoon.org/doc/583784/", 1939, "evidence"),
    ("Rammi vs State of Madhya Pradesh", "https://indiankanoon.org/doc/1308573/", 1999, "evidence"),
    ("Hanumant vs State of Madhya Pradesh", "https://indiankanoon.org/doc/1347451/", 1952, "evidence"),
    ("State of UP vs Deoman Upadhyaya", "https://indiankanoon.org/doc/1630979/", 1960, "evidence"),
    # Contract / Civil
    ("Satyabrata Ghose vs Mugneeram Bangur", "https://indiankanoon.org/doc/533037/", 1954, "contract"),
    ("M.C. Mehta vs Union of India (Oleum Gas)", "https://indiankanoon.org/doc/472190/", 1987, "civil"),
    # Family
    ("Shah Bano vs Mohd. Ahmed Khan", "https://indiankanoon.org/doc/823221/", 1985, "family"),
    ("Sarla Mudgal vs Union of India", "https://indiankanoon.org/doc/498121/", 1995, "family"),
    ("Mary Roy vs State of Kerala", "https://indiankanoon.org/doc/1709578/", 1986, "family"),
    # Commercial / NI Act
    ("Dashrath Rupsingh Rathod vs State of Maharashtra", "https://indiankanoon.org/doc/165419908/", 2014, "commercial"),
    ("Meters and Instruments vs Kanchan Mehta", "https://indiankanoon.org/doc/70908002/", 2017, "commercial"),
]


def safe_filename(case_name: str) -> str:
    return case_name.replace(" ", "_").replace("/", "_").replace(".", "")[:80]


async def fetch_text(url: str, client: httpx.AsyncClient) -> str:
    response = await client.get(url, headers=HEADERS, timeout=30.0)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    judgment_div = (
        soup.find("div", {"id": "judgments"})
        or soup.find("div", class_="judgments")
        or soup.find("div", {"id": "main_related_links"})
    )
    if judgment_div:
        return judgment_div.get_text(separator="\n", strip=True)
    return soup.get_text(separator="\n", strip=True)


async def main():
    if not KANOON_ENABLED:
        print("KANOON_ENABLED=0 in .env — set it to 1 to download.")
        sys.exit(1)

    OUTPUT_DIR.mkdir(exist_ok=True)

    # Save case metadata alongside texts for embed script to read
    meta_path = OUTPUT_DIR / "_metadata.json"
    existing_meta: dict = {}
    if meta_path.exists():
        existing_meta = json.loads(meta_path.read_text())

    downloaded, skipped, failed = 0, 0, []

    async with httpx.AsyncClient() as client:
        for i, (case_name, url, year, area) in enumerate(LANDMARK_CASES):
            fname = safe_filename(case_name) + ".txt"
            out_path = OUTPUT_DIR / fname

            if out_path.exists():
                print(f"[{i+1:02}/{len(LANDMARK_CASES)}] SKIP  {case_name}")
                skipped += 1
                continue

            print(f"[{i+1:02}/{len(LANDMARK_CASES)}] GET   {case_name} ...", end=" ", flush=True)
            try:
                text = await fetch_text(url, client)
                if len(text) < 200:
                    print("too short, skipped")
                    failed.append(case_name)
                else:
                    out_path.write_text(text, encoding="utf-8")
                    existing_meta[fname] = {
                        "case_name": case_name,
                        "url": url,
                        "year": year,
                        "area_of_law": area,
                        "court": "Supreme Court of India",
                        "citation": url.rstrip("/").split("/")[-1],
                    }
                    meta_path.write_text(json.dumps(existing_meta, indent=2), encoding="utf-8")
                    print(f"saved ({len(text):,} chars)")
                    downloaded += 1
            except Exception as e:
                print(f"ERROR: {e}")
                failed.append(case_name)

            await asyncio.sleep(RATE_LIMIT_DELAY)

    print(f"\n── Summary ──────────────────────────────────")
    print(f"  Downloaded : {downloaded}")
    print(f"  Skipped    : {skipped} (already on disk)")
    print(f"  Failed     : {len(failed)}")
    for c in failed:
        print(f"    - {c}")
    print(f"\nNext step: python scripts/embed_sc_judgments.py")
    print("─────────────────────────────────────────────")


if __name__ == "__main__":
    asyncio.run(main())
