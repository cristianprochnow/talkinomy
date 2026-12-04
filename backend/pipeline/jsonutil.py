"""Extrai JSON mesmo quando o modelo envolve a resposta em texto."""

from __future__ import annotations

import json
import re


def parse_json_object(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("A resposta não contém um objeto JSON.")
    loaded = json.loads(cleaned[start : end + 1])
    if not isinstance(loaded, dict):
        raise ValueError("O JSON precisa ser um objeto.")
    return loaded
