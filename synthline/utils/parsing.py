"""
Parsing utilities for structured LLM outputs.
"""
import json
from typing import List

from synthline.errors import StructuredOutputError


def parse_completion(text: str, expected_count: int) -> List[str]:
    """Parse the generated texts from an LLM completion.

    Args:
        text: LLM completion text (structured JSON with a ``samples`` field).
        expected_count: Expected number of texts.

    Returns:
        List of generated texts.
    """
    requirement = "Synthline requires strict JSON Schema structured outputs."
    if not isinstance(text, str) or not text.strip():
        raise StructuredOutputError(f"The model returned no text. {requirement}")

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StructuredOutputError(
            f"The model returned invalid JSON instead of the required schema. {requirement}"
        ) from exc

    if not isinstance(data, dict) or set(data) != {"samples"}:
        raise StructuredOutputError(
            'Expected exactly one top-level "samples" field. '
            f"{requirement}"
        )

    items = data["samples"]
    if not isinstance(items, list):
        raise StructuredOutputError(
            'Expected "samples" to be an array of strings. '
            f"{requirement}"
        )

    if len(items) != expected_count:
        raise StructuredOutputError(
            f'Expected exactly {expected_count} texts in "samples", received {len(items)}. '
            f"{requirement}"
        )

    if any(not isinstance(item, str) or not item.strip() for item in items):
        raise StructuredOutputError(
            'Expected every item in "samples" to be a non-empty string. '
            f"{requirement}"
        )

    return [item.strip() for item in items]
