"""Gemini 1.5 Flash client - used in the Hugging Face Space (CPU, no Ollama)."""

import os

import httpx

from generation.llm_client import LLMClient

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
)


class GeminiClient(LLMClient):
    """Calls Gemini 1.5 Flash via REST - no SDK dependency needed."""

    text_model = "gemini-1.5-flash"
    vision_model = "gemini-1.5-flash"

    def __init__(self) -> None:
        self._api_key = os.environ["GEMINI_API_KEY"]

    def generate(self, text: str, images=None, json_schema=None) -> str:
        parts: list[dict] = [{"text": text}]

        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 1024},
        }

        resp = httpx.post(
            GEMINI_URL,
            params={"key": self._api_key},
            json=payload,
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
