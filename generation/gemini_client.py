"""Groq inference client - used in the hosted Space (CPU, no Ollama).

Requires GROQ_API_KEY environment variable (free at console.groq.com).
"""

import os

import httpx

from generation.llm_client import LLMClient

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "llama-3.3-70b-versatile"


class GeminiClient(LLMClient):
    """Calls Groq (llama-3.1-8b-instant) via OpenAI-compatible REST."""

    text_model = MODEL
    vision_model = MODEL

    def __init__(self) -> None:
        self._api_key = os.environ["GROQ_API_KEY"]

    def generate(self, text: str, images=None, json_schema=None) -> str:
        resp = httpx.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": text}],
                "temperature": 0.1,
                "max_tokens": 1024,
            },
            timeout=60,
        )
        if not resp.is_success:
            raise RuntimeError(f"Groq {resp.status_code}: {resp.text}")
        return resp.json()["choices"][0]["message"]["content"]
