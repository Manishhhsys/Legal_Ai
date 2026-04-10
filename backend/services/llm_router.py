"""
Mode-aware LLM router with SSE streaming support.

Local mode:  Mistral 7B via Ollama (http://localhost:11434)
Online mode: LLaMA 3.1 70B via Groq API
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

    Args:
        prompt: user/context prompt
        system: system instruction string
        mode:   "local" | "online" — defaults to config.MODE
    """
    effective_mode = mode or config.MODE

    if effective_mode == "local":
        async for token in _stream_ollama(prompt, system):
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
