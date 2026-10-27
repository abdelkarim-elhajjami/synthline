"""Alignment verification — verify, then regenerate rejected texts from the same request.

Extracted from :mod:`synthline.client` to keep the SDK client a thin orchestrator
and make the verification logic independently testable.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Dict, List, Optional, Tuple

from synthline.core.alignment_verifier import AlignmentVerifier
from synthline.core.generator import Generator
from synthline.types import Dataset, ScoredText, VerificationCallback, VerificationEvent


# ======================================================================
# Request identity
# ======================================================================

_REQUEST_KEY_EXCLUDE = frozenset({"prompt", "optimized_prompt", "pace_score"})


def request_key(request: Dict[str, Any]) -> str:
    """Stable, hashable identity for the request a text was generated from.

    Excludes derived/meta keys (``prompt``, ``optimized_prompt``,
    ``pace_score``) that do not define the request.
    """
    filtered = {k: v for k, v in request.items() if k not in _REQUEST_KEY_EXCLUDE}
    return json.dumps(filtered, sort_keys=True, ensure_ascii=True)


# ======================================================================
# Generated-text reconstruction (for verify_alignment)
# ======================================================================


def build_prompt_lookup(metadata: Dict[str, Any]) -> Dict[str, str]:
    """Map configurations to prompt text from metadata["prompts"].

    Values are coerced to strings so that lookups still match after a
    CSV round-trip (``Dataset.load`` reads everything as ``str``).
    """
    lookup: Dict[str, str] = {}
    for entry in metadata.get("prompts", []):
        configuration = entry.get("configuration", {})
        key = json.dumps(
            {k: str(v) for k, v in configuration.items()},
            sort_keys=True, ensure_ascii=True,
        )
        lookup[key] = entry.get("prompt", "")
    return lookup


def reconstruct_generated_texts(
    rows: List[Dict[str, Any]],
    prompt_lookup: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Reconstruct generated texts with their requests from dataset rows.

    Inverse of :meth:`Dataset.format_row` — builds the
    ``{"text": ..., "request": {...}}`` dicts that the verifier and
    generator expect.
    """
    generated: List[Dict[str, Any]] = []
    for row in rows:
        configuration = {k: v for k, v in row.items() if k not in ("Text", "Label")}
        key = json.dumps(configuration, sort_keys=True, ensure_ascii=True)
        prompt = prompt_lookup.get(key, "")
        generated.append(Dataset.parse_row(row, prompt))
    return generated


# ======================================================================
# Verification loop
# ======================================================================


def _group_rejected_by_request(
    rejected: List[ScoredText],
) -> Dict[str, Tuple[Dict[str, Any], int]]:
    """Group rejected ``(text, score)`` tuples by the request they were generated from.

    Returns ``{request_key: (representative_request, rejection_count)}``.
    """
    groups: Dict[str, Tuple[Dict[str, Any], int]] = {}
    for item, _score in rejected:
        request = item.get("request", {})
        key = request_key(request)
        if key in groups:
            representative, count = groups[key]
            groups[key] = (representative, count + 1)
        else:
            groups[key] = (request, 1)
    return groups


async def run_alignment_verification(
    generated: List[Dict[str, Any]],
    parameters: Dict[str, Any],
    threshold: float,
    texts_needed: int,
    *,
    verifier: AlignmentVerifier,
    generator: Generator,
    api_keys: Optional[Dict[str, str]] = None,
    on_verification: VerificationCallback = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], List[str]]:
    """Verify texts, regenerating rejected ones within the retry budget.

    Returns ``(accepted_texts, alignment_verification_dict, warnings)``.
    """
    all_accepted: List[Dict[str, Any]] = []
    accepted_scores: List[float] = []
    rejected_scores: List[float] = []
    accepted_per_attempt: List[int] = []
    attempt_trace: List[Dict[str, Any]] = []
    warnings: List[str] = []
    texts_generated = len(generated)
    termination_reason = "retry_budget_exhausted"
    attempts_used = 0
    pending = generated
    total_attempts = AlignmentVerifier.RETRY_BUDGET + 1

    for attempt in range(total_attempts):
        attempts_used = attempt + 1
        started = time.perf_counter()

        if on_verification:
            progress = 80.0 + ((attempt / total_attempts) * 19.0)
            await on_verification(VerificationEvent(
                attempt=attempt + 1,
                max_attempts=total_attempts,
                accepted=len(all_accepted),
                needed=texts_needed,
                progress=progress,
            ))

        accepted, rejected = await asyncio.to_thread(verifier.verify, pending, threshold)
        rejected_scores.extend(score for _, score in rejected)

        slots_remaining = texts_needed - len(all_accepted)
        added = 0
        for item, score in accepted[:slots_remaining]:
            all_accepted.append(item)
            accepted_scores.append(score)
            added += 1

        accepted_per_attempt.append(added)

        if on_verification:
            ratio = len(all_accepted) / texts_needed if texts_needed > 0 else 1.0
            progress = 80.0 + (((attempt + ratio) / total_attempts) * 19.0)
            await on_verification(VerificationEvent(
                attempt=attempt + 1,
                max_attempts=total_attempts,
                accepted=len(all_accepted),
                needed=texts_needed,
                progress=progress,
            ))

        request_groups = _group_rejected_by_request(rejected)

        attempt_trace.append({
            "attempt": attempt + 1,
            "texts_verified": len(pending),
            "accepted": len(accepted),
            "rejected": len(rejected),
            "accepted_added": added,
            "rejected_requests": len(request_groups),
            "duration_ms": int((time.perf_counter() - started) * 1000),
        })

        if len(all_accepted) >= texts_needed:
            termination_reason = "target_reached"
            break
        if not rejected:
            termination_reason = "no_rejected_remaining"
            break
        if attempt == AlignmentVerifier.RETRY_BUDGET:
            break

        # Regenerate rejected texts from the request they were generated from.
        deficit = texts_needed - len(all_accepted)
        samples_per_prompt = int(parameters.get("samples_per_prompt", 1))

        request_counts: List[Tuple[Dict[str, Any], int]] = []
        remaining = deficit
        for _key, (request, rejected_count) in request_groups.items():
            if remaining <= 0:
                break
            count = min(rejected_count, remaining)
            request_counts.append((request, count))
            remaining -= count

        if not request_counts:
            termination_reason = "no_requests_to_regenerate"
            break

        regeneration = await generator.generate_for_requests(
            request_counts=request_counts,
            samples_per_prompt=samples_per_prompt,
            api_keys=api_keys,
        )
        pending = regeneration.texts
        texts_generated += len(pending)

        if not pending:
            termination_reason = "generation_returned_empty"
            break

    deficit = max(texts_needed - len(all_accepted), 0)
    if deficit > 0 and "verification_deficit" not in warnings:
        warnings.append("verification_deficit")

    alignment_verification = _build_alignment_verification(
        texts_requested=texts_needed,
        threshold=threshold,
        retry_budget=AlignmentVerifier.RETRY_BUDGET,
        attempts_used=attempts_used,
        texts_accepted=len(all_accepted),
        deficit=deficit,
        termination_reason=termination_reason,
        accepted_scores=accepted_scores,
        rejected_scores=rejected_scores,
        accepted_per_attempt=accepted_per_attempt,
        attempt_trace=attempt_trace,
        texts_generated=texts_generated,
    )
    return all_accepted, alignment_verification, warnings


# ======================================================================
# Metadata helpers
# ======================================================================


def _build_alignment_verification(
    texts_requested: int,
    *,
    threshold: float,
    retry_budget: int,
    attempts_used: int,
    texts_accepted: int,
    deficit: int,
    termination_reason: str,
    accepted_scores: List[float],
    rejected_scores: List[float],
    accepted_per_attempt: List[int],
    attempt_trace: List[Dict[str, Any]],
    texts_generated: int,
) -> Dict[str, Any]:
    return {
        "threshold": threshold,
        "retry_budget": retry_budget,
        "attempts_used": attempts_used,
        "texts_requested": texts_requested,
        "texts_accepted": texts_accepted,
        "deficit": deficit,
        "termination_reason": termination_reason,
        "scores": {
            "accepted": _score_stats(accepted_scores),
            "rejected": _score_stats(rejected_scores),
        },
        "texts_generated": texts_generated,
        "accepted_per_attempt": accepted_per_attempt,
        "attempt_trace": attempt_trace,
    }


def _score_stats(scores: List[float]) -> Dict[str, Any]:
    if not scores:
        return {"count": 0, "min": None, "mean": None, "max": None}
    return {
        "count": len(scores),
        "min": round(min(scores), 4),
        "mean": round(sum(scores) / len(scores), 4),
        "max": round(max(scores), 4),
    }
