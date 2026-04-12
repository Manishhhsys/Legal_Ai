"""
Template-based legal query expansion. Zero LLM calls — instant.
"""
import re

LEGAL_QUERY_TEMPLATES = [
    "{query}",
    "{query} under Indian law IPC CrPC",
    "Supreme Court judgment on {query}",
    "High Court precedent {query} India",
    "relevant sections acts {query} Indian Penal Code",
]

# Used when a case file is uploaded — biases retrieval toward the document itself
# NOTE: Avoid words like "judgment", "summary" — they match procedural CrPC/BNSS section titles
# (e.g., "Judgment in cases tried summarily") and inflate scores for irrelevant corpus chunks
DOCUMENT_QUERY_TEMPLATES = [
    "{query}",
    "facts holdings decided {query}",
    "case details parties court order {query}",
    "legal provisions applied {query}",
    "date incident event alleged {query}",    # retrieves chronological/factual paragraphs
    "amount demanded accused complainant {query}",  # retrieves specific dowry/money facts
    "what happened when where {query}",       # retrieves narrative event descriptions
]

# Act name patterns for keyword extraction
ACT_PATTERNS = [
    r"\bIPC\b", r"\bCrPC\b", r"\bBNS\b", r"\bBNSS\b", r"\bBSA\b",
    r"Indian Penal Code", r"Code of Criminal Procedure",
    r"Evidence Act", r"Constitution of India",
    r"Contract Act", r"Transfer of Property Act",
    r"Specific Relief Act", r"POCSO", r"NDPS", r"IT Act",
]

CASE_TYPE_KEYWORDS = [
    "bail", "anticipatory bail", "murder", "rape", "fraud", "cheating",
    "kidnapping", "robbery", "dacoity", "extortion", "dowry", "harassment",
    "contract", "breach", "negligence", "defamation", "sedition",
    "constitutional", "fundamental rights", "habeas corpus", "mandamus",
    "contempt", "divorce", "maintenance", "custody", "succession",
    "cheque bounce", "dishonour", "insolvency", "arbitration",
]


def expand_query(query: str, has_case_file: bool = False) -> list[str]:
    """
    Return 5 query variants from templates.

    When has_case_file=True, uses document-biased templates so retrieval
    favours the uploaded file over the legal corpus.
    """
    templates = DOCUMENT_QUERY_TEMPLATES if has_case_file else LEGAL_QUERY_TEMPLATES
    return [t.format(query=query) for t in templates]


def extract_keywords(text: str) -> list[str]:
    """
    Extract legal keywords from case text:
    - IPC/CrPC section numbers
    - Act names
    - Case type keywords
    - Party names (first capitalized noun phrases, up to 3)
    """
    keywords: list[str] = []

    # Section numbers: "Section 302", "s. 437", "Sec 161", "u/s 420"
    section_matches = re.findall(
        r"(?:Section|Sec|S\.|u/s)\s*(\d+[A-Za-z]?)",
        text,
        re.IGNORECASE,
    )
    for sec in section_matches[:10]:
        keywords.append(f"Section {sec}")

    # Act names
    for pattern in ACT_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            keywords.append(re.search(pattern, text, re.IGNORECASE).group(0))

    # Case type keywords
    text_lower = text.lower()
    for kw in CASE_TYPE_KEYWORDS:
        if kw in text_lower:
            keywords.append(kw)

    # Party names: sequences of 2-4 capitalised words (e.g. "Ramesh Kumar Singh")
    party_matches = re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b", text)
    # Filter out common non-party capitalized phrases
    stopwords = {"Supreme Court", "High Court", "India", "State", "Union"}
    parties = [p for p in party_matches if p not in stopwords]
    keywords.extend(parties[:3])

    # Deduplicate preserving order
    seen, unique = set(), []
    for kw in keywords:
        kw_lower = kw.lower()
        if kw_lower not in seen:
            seen.add(kw_lower)
            unique.append(kw)

    return unique
