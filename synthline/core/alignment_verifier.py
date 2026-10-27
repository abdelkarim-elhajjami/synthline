"""
Alignment Verifier (AV) for Synthline.
Post-generation step that verifies, with the Alignment Scorer, that each text expresses its request.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from synthline.core.alignment_scorer import AlignmentScorer
from synthline.errors import AlignmentVerificationError
from synthline.types import ScoredText
from synthline.utils.logger import Logger


class AlignmentVerifier:
    """Score generated texts and split them into accepted and rejected texts at the threshold."""

    RETRY_BUDGET = 3

    def __init__(self, alignment_scorer: AlignmentScorer, logger: Logger) -> None:
        self._alignment_scorer = alignment_scorer
        self._logger = logger

    def verify(
        self,
        texts: List[Dict[str, Any]],
        threshold: float,
    ) -> Tuple[List[ScoredText], List[ScoredText]]:
        """Score and split generated texts into (accepted, rejected).

        Each item must have 'text' and 'request' keys.
        The request must contain '__configuration__' for NLI scoring.

        Accepted list is sorted by score descending (best first).
        """
        if not texts:
            return [], []

        scored = self._score_all(texts)

        accepted: List[ScoredText] = []
        rejected: List[ScoredText] = []

        for scored_text in scored:
            if scored_text[1] >= threshold:
                accepted.append(scored_text)
            else:
                rejected.append(scored_text)

        accepted.sort(key=lambda s: s[1], reverse=True)

        return accepted, rejected

    def _score_all(self, texts: List[Dict[str, Any]]) -> List[ScoredText]:
        """Score all texts, grouping them by configuration for efficient batched NLI."""
        groups: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}

        for idx, item in enumerate(texts):
            request = item.get("request", {})
            configuration = request.get("__configuration__", [])
            group_key = json.dumps(configuration, sort_keys=True, ensure_ascii=True)
            groups.setdefault(group_key, []).append((idx, item))

        scored: List[ScoredText] = [None] * len(texts)  # type: ignore[list-item]

        for _group_key, group_items in groups.items():
            group_texts = [item[1]["text"] for item in group_items]
            request = group_items[0][1].get("request", {})

            try:
                scores = self._alignment_scorer.score_texts(group_texts, request)
            except Exception as exc:
                self._logger.log_error(
                    f"Alignment Verifier scoring failed: {exc}",
                    "alignment_verifier",
                )
                raise AlignmentVerificationError(
                    "Alignment verification could not score the generated texts. "
                    "Check the NLI model installation and runtime resources, then try again."
                ) from exc

            if len(scores) != len(group_texts):
                raise AlignmentVerificationError(
                    "Alignment verification returned an unexpected number of scores."
                )

            for i, (orig_idx, item) in enumerate(group_items):
                scored[orig_idx] = (item, scores[i])

        return scored
