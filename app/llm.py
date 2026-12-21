"""One place for all LLM calls, so the provider can be swapped later.

Currently uses the Gemini API (free tier). Set GEMINI_API_KEY and, optionally,
GEMINI_MODEL in .env. Use the same model name that works in your TestGen project.
"""
import json
import os
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def _is_retryable(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(k in msg for k in ("429", "quota", "503", "unavailable"))


def ask_json(system: str, user: str, max_tokens: int = 1500) -> dict:
    """Send a prompt and return the reply parsed as a JSON object."""
    for attempt in range(4):
        try:
            response = _client.models.generate_content(
                model=MODEL,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system + "\nReply with a single valid JSON object and nothing else.",
                    response_mime_type="application/json",
                    temperature=0.0,
                    max_output_tokens=max_tokens,
                ),
            )
            text = (response.text or "").strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
            return json.loads(text)
        except Exception as exc:
            if _is_retryable(exc) and attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue
            raise


def embed(texts: list[str]) -> list[list[float]]:
    """Return embedding vectors for a list of strings using Gemini embeddings."""
    if not texts:
        return []
    for attempt in range(4):
        try:
            res = _client.models.embed_content(model=EMBED_MODEL, contents=texts)
            return [list(e.values) for e in res.embeddings]
        except Exception as exc:
            if _is_retryable(exc) and attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue
            raise
