"""
Mode-aware LLM router with SSE streaming support.

Local mode:  Ollama (Mistral / Gemma on-device)
Online mode: E2E Networks inference endpoint (preferred) → Groq (fallback)
"""
import json
import sys
import os
from typing import AsyncGenerator

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

OLLAMA_URL = "http://localhost:11434/api/generate"


async def generate_stream(
    prompt: str,
    system: str,
    mode: str | None = None,
) -> AsyncGenerator[str, None]:
    """
    Stream LLM response tokens.

    Yields string chunks as they arrive.
    Caller is responsible for SSE formatting.

    Priority:
      local  → Ollama
      online → E2E Networks (if E2E_API_URL + E2E_API_KEY configured)
             → Groq (fallback when E2E not configured)
    """
    effective_mode = mode or config.MODE

    if effective_mode == "local":
        async for token in _stream_ollama(prompt, system):
            yield token
    elif config.E2E_API_URL and config.E2E_API_KEY:
        async for token in _stream_e2e(prompt, system):
            yield token
    else:
        async for token in _stream_groq(prompt, system):
            yield token


async def _stream_ollama(prompt: str, system: str) -> AsyncGenerator[str, None]:
    import httpx

    payload = {
        "model": config.LOCAL_LLM_MODEL,
        "prompt": prompt,
        "system": system,
        "stream": True,
        "options": {
            "temperature": 0.2,
            "num_ctx": 8192,
        },
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream("POST", OLLAMA_URL, json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    token = data.get("response", "")
                    if token:
                        yield token
                    if data.get("done"):
                        break
                except json.JSONDecodeError:
                    continue


async def _stream_e2e(prompt: str, system: str) -> AsyncGenerator[str, None]:
    """
    Stream from E2E Networks inference endpoint.
    The endpoint follows the OpenAI /v1/chat/completions SSE format.
    """
    import httpx

    base = config.E2E_API_URL.rstrip("/")
    url  = f"{base}/v1/chat/completions"

    payload: dict = {
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": prompt},
        ],
        "stream": True,
        "temperature": 0.2,
        "max_tokens": 4096,
    }
    # Some endpoints require an explicit model name; skip if blank
    if config.E2E_MODEL:
        payload["model"] = config.E2E_MODEL

    headers = {
        "Authorization": f"Bearer {config.E2E_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream("POST", url, json=payload, headers=headers) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                line = line.strip()
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    token = delta.get("content", "")
                    if token:
                        yield token
                except (json.JSONDecodeError, IndexError, KeyError):
                    continue


async def _stream_groq(prompt: str, system: str) -> AsyncGenerator[str, None]:
    if not config.GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set. Cannot use online mode.")

    from groq import AsyncGroq

    client = AsyncGroq(api_key=config.GROQ_API_KEY)
    stream = await client.chat.completions.create(
        model=config.GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": prompt},
        ],
        stream=True,
        temperature=0.2,
        max_tokens=4096,
    )

    async for chunk in stream:
        delta = chunk.choices[0].delta
        if delta and delta.content:
            yield delta.content
