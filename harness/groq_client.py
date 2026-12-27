"""Groq OpenAI-compatible client with $0 AGENT_MODE=mock dry-run support."""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"


class GroqClient:
    """Minimal Groq API client supporting mock mode for $0 CI and local testing."""

    def __init__(self, mode: str | None = None, model: str | None = None) -> None:
        self.mode = (mode or os.environ.get("AGENT_MODE", "mock")).strip().lower()
        self.model = model or os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL)
        self.api_key = os.environ.get("GROQ_API_KEY", "").strip()

    def chat(self, prompt: str) -> dict[str, Any]:
        """Send a chat completion request or return a deterministic mock response."""
        if self.mode == "mock":
            return {
                "mode": "mock",
                "model": self.model,
                "content": f"[mock-groq] Benign response for: {prompt}",
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            }

        if not self.api_key:
            raise RuntimeError("GROQ_API_KEY is not set; inject via `sbx secret set GROQ_API_KEY` or use AGENT_MODE=mock.")

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }
        req = urllib.request.Request(
            GROQ_CHAT_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "Project-Ironcage/0.1",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        return {
            "mode": "live",
            "model": self.model,
            "content": content,
            "usage": data.get("usage", {}),
        }
