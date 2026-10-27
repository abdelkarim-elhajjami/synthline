"""Shared constants and helpers for Synthline core modules."""
from typing import Any, Dict, List, Tuple

# ---------------------------------------------------------------------------
# PACE event types — used by pace.py and logger.py
# ---------------------------------------------------------------------------

PACE_EVENT_NEW_BEST = "NEW BEST PROMPT"
PACE_EVENT_FINAL = "FINAL OPTIMIZED PROMPT"
PACE_EVENTS = frozenset({PACE_EVENT_NEW_BEST, PACE_EVENT_FINAL})

# ---------------------------------------------------------------------------
# Semantic field groups — each frozenset collects run-parameter keys that
# belong to a single concern.  OPERATING_FIELDS is the union of all groups
# and is the only set that downstream code (Promptline, Dataset, Logger)
# should use to filter out keys that are not FM-derived attributes.
# ---------------------------------------------------------------------------

LLM_FIELDS = frozenset({
    "llm",
    "temperature",
    "top_p",
})

GENERATION_FIELDS = frozenset({
    "samples_per_prompt",
    "target_texts",
})

PACE_FIELDS = frozenset({
    "optimize_prompts",
    "pace_iterations",
    "pace_actor_critic_calls",
    "pace_candidates",
    "pace_alpha",
})

ALIGNMENT_FIELDS = frozenset({
    "verify_alignment",
    "verify_threshold",
})

LABEL_FIELDS = frozenset({
    "classification_label",
    "classification_label_def",
})

SESSION_FIELDS = frozenset({
    "connection_id",
    "operation_id",
})

INTERNAL_FIELDS = frozenset({
    "optimized_prompt",
    "optimized_prompts",
    "pace_score",
    "coverage_selection",
    "prompt",
    "__configuration__",
})

# Union of all groups — used by Promptline, Dataset, and Logger to separate
# operational concerns from FM-derived attributes.
OPERATING_FIELDS = (
    LLM_FIELDS
    | GENERATION_FIELDS
    | PACE_FIELDS
    | ALIGNMENT_FIELDS
    | LABEL_FIELDS
    | SESSION_FIELDS
    | INTERNAL_FIELDS
)


def configuration_values(request: Dict[str, Any]) -> List[Tuple[str, Any]]:
    """Extract (feature, value) pairs from a request's ``__configuration__``, skipping empty entries.

    Shared by Promptline, PACE, and the Alignment Scorer to ensure consistent
    filtering of the configuration values.
    """
    raw_configuration = request.get("__configuration__", [])
    if not isinstance(raw_configuration, list):
        return []
    results: List[Tuple[str, Any]] = []
    for item in raw_configuration:
        if not isinstance(item, dict):
            continue
        feature = str(item.get("feature") or item.get("id") or "")
        value = item.get("value")
        if not feature or value in (None, "", [], False):
            continue
        results.append((feature, value))
    return results
