"""
Proxy client for Anthropic-compatible endpoints (e.g., proxy gateways).
"""
import os
from typing import List, Any
import requests


class ProxyAnthropic:
    """Minimal Anthropic-like client using HTTP POST to a custom base URL."""

    def __init__(self, model: str, api_key: str, base_url: str, key_header: str = "x-api-key", timeout: int = 180):
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.key_header = key_header or "x-api-key"
        self.timeout = timeout

    def invoke(self, messages: List[Any]):
        """Mimic langchain ChatModel invoke: returns object with .content."""
        # Concatenate message contents in order
        user_content_parts = []
        for m in messages:
            content = getattr(m, "content", "")
            if content:
                user_content_parts.append(content)
        user_content = "\n".join(user_content_parts).strip()

        payload = {
            "model": self.model,
            "max_tokens": 8192,
            "messages": [
                {"role": "user", "content": user_content}
            ],
        }

        headers = {
            "content-type": "application/json",
            "anthropic-version": "2023-06-01",
            self.key_header: self.api_key,
        }

        resp = requests.post(f"{self.base_url}/messages", json=payload, headers=headers, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()

        # Proxy responses may structure content as a list or string.
        content_field = data.get("content")
        if isinstance(content_field, list) and content_field:
            content_text = content_field[0].get("text", "")
        elif isinstance(content_field, str):
            content_text = content_field
        else:
            content_text = ""

        # Build a simple response object with .content attribute to align with existing code paths.
        class _Resp:
            pass

        r = _Resp()
        r.content = content_text
        return r


__all__ = ["ProxyAnthropic"]
