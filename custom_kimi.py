"""
OpenAI-compatible Kimi API client adapter.

The workflow expects an object with an invoke(messages) method that returns an
object exposing a .content attribute. This adapter keeps that interface while
calling Kimi through Moonshot's OpenAI-compatible Chat Completions API.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from openai import APIConnectionError, APITimeoutError, OpenAI, RateLimitError


class KimiOpenAIChat:
    """Minimal LangChain-like chat wrapper for Kimi K2.6."""

    def __init__(
        self,
        api_key: str,
        model: str = "kimi-k2.6",
        base_url: str = "https://api.moonshot.ai/v1",
        timeout: int = 180,
        max_tokens: int = 8192,
        temperature: Optional[float] = None,
        thinking: Optional[str] = "disabled",
        max_retries: int = 3,
    ):
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.thinking = thinking
        self.max_retries = max_retries
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url.rstrip("/"),
            timeout=timeout,
        )

    def invoke(self, messages: List[Any]):
        request_messages = [self._message_to_dict(message) for message in messages]
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": request_messages,
            "max_tokens": self.max_tokens,
        }
        if self.temperature is not None:
            payload["temperature"] = self.temperature

        extra_body = self._extra_body()
        if extra_body:
            payload["extra_body"] = extra_body

        completion = None
        for attempt in range(self.max_retries):
            try:
                completion = self.client.chat.completions.create(**payload)
                break
            except (APIConnectionError, APITimeoutError, RateLimitError):
                if attempt >= self.max_retries - 1:
                    raise
                time.sleep(2 ** attempt)
        content = completion.choices[0].message.content or ""

        class _Response:
            pass

        response = _Response()
        response.content = content
        return response

    def _extra_body(self) -> Dict[str, Any]:
        if not self.thinking:
            return {}
        thinking = self.thinking.strip().lower()
        if thinking in {"enabled", "disabled"}:
            return {"thinking": {"type": thinking}}
        return {}

    @staticmethod
    def _message_to_dict(message: Any) -> Dict[str, Any]:
        role = getattr(message, "type", None) or getattr(message, "role", None) or "user"
        role_map = {
            "human": "user",
            "ai": "assistant",
            "system": "system",
            "user": "user",
            "assistant": "assistant",
        }
        content = getattr(message, "content", "")
        return {
            "role": role_map.get(str(role).lower(), "user"),
            "content": content if content is not None else "",
        }


__all__ = ["KimiOpenAIChat"]
