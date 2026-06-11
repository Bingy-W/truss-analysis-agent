"""
Helpers for extracting structured JSON from LLM responses.
"""
from __future__ import annotations

import json
from typing import Any, Optional


def extract_json_object(text: str) -> Any:
    """Extract the first JSON object from a plain or fenced LLM response."""
    content = (text or "").strip()
    candidates = []

    if "```json" in content:
        start = content.find("```json") + 7
        end = content.find("```", start)
        if end != -1:
            candidates.append(content[start:end].strip())
    if "```" in content:
        start = content.find("```") + 3
        end = content.find("```", start)
        if end != -1:
            candidates.append(content[start:end].strip())

    candidates.append(content)

    first_brace = content.find("{")
    last_brace = content.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidates.append(content[first_brace : last_brace + 1])

    last_error: Optional[Exception] = None
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as exc:
            last_error = exc

    if last_error:
        raise last_error
    raise ValueError("未找到可解析JSON内容")
