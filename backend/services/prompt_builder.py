"""
YAML preset loader and prompt assembly.
"""
import yaml
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"
HISTORY_LIMIT = 6  # max turns passed to LLM (keep context window manageable)


def load_preset(preset_name: str) -> dict:
    """
    Load a YAML prompt preset. Falls back to base_system.yaml if not found.

    Returns dict with keys: system_prompt, collections_to_query, output_structure
    """
    preset_file = PROMPTS_DIR / f"{preset_name}.yaml"
    if not preset_file.exists():
        preset_file = PROMPTS_DIR / "base_system.yaml"

    with open(preset_file, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _format_chunk(index: int, chunk: dict) -> str:
    """Format a single retrieved chunk for the context block."""
    meta = chunk.get("metadata", {})
    collection = chunk.get("collection", "")

    # Build a human-readable source label
    if collection == "legal_corpus":
        act = meta.get("act_name", meta.get("source", "Legal Corpus"))
        section = meta.get("section_title", "")
        label = f"{act} — {section}".strip(" —") if section else act
    elif collection == "case_precedents":
        case = meta.get("case_name", "Unknown Case")
        court = meta.get("court", "")
        year = meta.get("year", "")
        label = f"{case} ({court} {year})".strip()
    else:
        filename = meta.get("source_file", meta.get("filename", "Uploaded Document"))
        label = filename

    return f"[{index}] Source: {label} | {collection}\n{chunk['text'].strip()}"


def build_prompt(
    preset_name: str,
    chunks: list[dict],
    query: str,
    history: list[dict],
) -> tuple[str, str]:
    """
    Assemble system and user prompts.

    Args:
        preset_name: YAML file stem (e.g. "bail_application")
        chunks:      reranked list of retrieved chunks
        query:       current user question
        history:     conversation history [{"role": "user"|"assistant", "content": str}]

    Returns:
        (system_prompt, user_prompt)
    """
    preset = load_preset(preset_name)
    system_prompt: str = preset.get("system_prompt", "").strip()

    # Build numbered context block
    context_lines = []
    for i, chunk in enumerate(chunks, start=1):
        context_lines.append(_format_chunk(i, chunk))
        context_lines.append("")  # blank line between chunks

    context_block = "\n".join(context_lines).strip()

    # Trim history to last HISTORY_LIMIT turns
    recent_history = history[-(HISTORY_LIMIT * 2):]  # each turn = user + assistant

    history_block = ""
    if recent_history:
        parts = []
        for msg in recent_history:
            role = msg.get("role", "user").capitalize()
            content = msg.get("content", "").strip()
            parts.append(f"{role}: {content}")
        history_block = "\n\n".join(parts)

    # Assemble user prompt
    user_prompt_parts = [
        "=== RETRIEVED LEGAL CONTEXT ===",
        context_block,
        "",
        "=== CONVERSATION HISTORY ===",
        history_block if history_block else "(No prior conversation)",
        "",
        "=== CURRENT QUESTION ===",
        query,
        "",
        "Provide your legal analysis based strictly on the context above.",
    ]

    user_prompt = "\n".join(user_prompt_parts)

    return system_prompt, user_prompt
