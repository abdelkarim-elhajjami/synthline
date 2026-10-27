"""
Alignment Scorer: NLI-based estimate of whether a text expresses its request.
Shared by PACE and the Alignment Verifier.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from synthline.core.constants import configuration_values
from synthline.utils.logger import Logger


class AlignmentScorer:
    """Compute entailment probabilities between texts and their verbalized request."""

    DEFAULT_MODEL_NAME = "MoritzLaurer/deberta-v3-base-zeroshot-v2.0"
    ENTAILMENT_CLASS_INDEX = 0
    BATCH_SIZE = 64

    def __init__(self, logger: Logger, model_name: str) -> None:
        self._logger = logger
        self._model_name = (model_name or "").strip()
        if not self._model_name:
            raise ValueError("The Alignment Scorer requires a non-empty NLI model name.")

        self._model = None
        self._tokenizer = None
        self._entailment_index = None
        self._model_load_attempted = False
        self._hypothesis_cache: Dict[str, str] = {}

    def score_texts(self, texts: List[str], request: Dict[str, Any]) -> List[float]:
        """Return the entailment probability of each text given the request's hypothesis."""
        non_empty_texts = [t for text in texts if (t := str(text).strip())]
        if not non_empty_texts:
            raise ValueError("The Alignment Scorer received an empty batch of texts.")

        hypothesis = self._hypothesis(request)
        pairs: List[Tuple[str, str]] = [
            (text, hypothesis) for text in non_empty_texts
        ]

        model, tokenizer, entailment_index = self._get_runtime_components()

        import torch

        all_probs: List[float] = []
        for i in range(0, len(pairs), self.BATCH_SIZE):
            batch_pairs = pairs[i : i + self.BATCH_SIZE]
            encoded = tokenizer(
                batch_pairs,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512,
            )
            with torch.no_grad():
                probs = torch.softmax(model(**encoded).logits, dim=1)[:, entailment_index]
                all_probs.extend(probs.cpu().tolist())

        return all_probs

    def score_batch(self, texts: List[str], request: Dict[str, Any]) -> float:
        """
        Return Align(B): the mean NLI entailment probability over the batch.

        Each generated text is used as premise. The verbalized request
        is used as hypothesis.
        """
        scores = self.score_texts(texts, request)
        return sum(scores) / len(scores)

    def _build_hypothesis(self, statements: List[str]) -> str:
        statements_text = "; ".join(statements)
        return f"The text satisfies all of the following constraints: {statements_text}."

    def _hypothesis(self, request: Dict[str, Any]) -> str:
        statements = self._verbalize_request(request)
        cache_key = self._build_hypothesis_cache_key(statements)
        cached = self._hypothesis_cache.get(cache_key)
        if cached is not None:
            return cached

        hypothesis = self._build_hypothesis(statements)
        self._hypothesis_cache[cache_key] = hypothesis
        return hypothesis

    def _build_hypothesis_cache_key(self, statements: List[str]) -> str:
        return json.dumps(sorted(statements), ensure_ascii=True)

    def _verbalize_request(
        self,
        request: Dict[str, Any],
    ) -> List[str]:
        if not isinstance(request, dict):
            raise ValueError("The Alignment Scorer expects the request as a dictionary.")

        statements = self._request_statements(request)
        if not statements:
            raise ValueError(
                "The Alignment Scorer requires a request with a label or configuration values to verbalize."
            )
        return statements

    def _request_statements(self, request: Dict[str, Any]) -> List[str]:
        statements: List[str] = []
        # The label comes first when the request has one
        label = request.get("classification_label", "")
        if label:
            statements.append(f"Label is {label}")
        for feature, value in configuration_values(request):
            if isinstance(value, list):
                values = [s for v in value if (s := str(v).strip())]
                if not values:
                    continue
                value_text = ", ".join(values)
            else:
                value_text = str(value).strip()
                if not value_text:
                    continue
            statements.append(f"{feature} is {value_text}")
        return statements

    def _get_runtime_components(self) -> Tuple[Any, Any, int]:
        if self._model_load_attempted:
            if self._model is None or self._tokenizer is None or self._entailment_index is None:
                raise RuntimeError("The Alignment Scorer runtime is not available after initialization failure.")
            return self._model, self._tokenizer, self._entailment_index

        self._model_load_attempted = True
        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            tokenizer = AutoTokenizer.from_pretrained(self._model_name)
            model = AutoModelForSequenceClassification.from_pretrained(self._model_name)
            model = model.eval()

            self._model = model
            self._tokenizer = tokenizer
            self._entailment_index = self.ENTAILMENT_CLASS_INDEX
            return self._model, self._tokenizer, self._entailment_index
        except Exception as exc:
            self._logger.log_error(
                f"Failed to initialize the Alignment Scorer model '{self._model_name}': {exc}",
                "alignment_scorer",
            )
            self._model = None
            self._tokenizer = None
            self._entailment_index = None
            raise RuntimeError(
                f"Alignment Scorer initialization failed for model '{self._model_name}'."
            ) from exc
