"""Shared structured output schemas for LLM calls."""
from typing import Any, Dict

def structured_output_schema(count: int) -> Dict[str, Any]:
    """Build a structured output schema that enforces exactly *count* texts.

    The LLM returns the texts in a JSON field named ``samples``.
    """
    if count < 1:
        raise ValueError("The number of requested texts must be at least 1.")

    return {
        "type": "json_schema",
        "json_schema": {
            "name": "samples",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "samples": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": count,
                        "maxItems": count,
                    }
                },
                "required": ["samples"],
                "additionalProperties": False,
            },
        },
    }
