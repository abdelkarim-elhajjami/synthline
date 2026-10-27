"""Public data types for the Synthline SDK."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterator, List, Optional, Tuple

import pandas as pd

from synthline.core.constants import OPERATING_FIELDS


# ---------------------------------------------------------------------------
# Callback event types (public SDK surface)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VerificationEvent:
    """Payload passed to a :data:`VerificationCallback` on each verification step."""

    attempt: int
    max_attempts: int
    accepted: int
    needed: int
    progress: float


@dataclass(frozen=True)
class PromptUpdateEvent:
    """Payload passed to a :data:`PromptUpdateCallback` after each PACE iteration."""

    prompt: str
    score: float
    iteration: int
    total_iterations: int
    request_index: int
    total_requests: int


# ---------------------------------------------------------------------------
# Callback type aliases
# ---------------------------------------------------------------------------

ProgressCallback = Optional[Callable[[float, str], Awaitable[None]]]
"""``async (progress_pct, message) -> None``"""

VerificationCallback = Optional[Callable[[VerificationEvent], Awaitable[None]]]
"""``async (event: VerificationEvent) -> None``"""

PromptUpdateCallback = Optional[Callable[[PromptUpdateEvent], Awaitable[None]]]
"""``async (event: PromptUpdateEvent) -> None``"""

StepCallback = Optional[Callable[[], Awaitable[None]]]
"""``async () -> None`` — lightweight signal that one unit of work completed."""


# ---------------------------------------------------------------------------
# Internal result types
# ---------------------------------------------------------------------------

ScoredText = Tuple[Dict[str, Any], float]
"""A generated text (with its request) paired with its alignment score: ``(item, score)``."""


@dataclass(frozen=True)
class OptimizedPrompt:
    """Result of PACE for a single request: the optimized prompt and its score."""

    prompt: str
    score: float
    request: Dict[str, Any]


@dataclass
class GenerationResult:
    """Generated texts, each with its request, produced by :class:`Generator`."""

    texts: List[Dict[str, Any]]


# ---------------------------------------------------------------------------
# PromptEntry — the prompt of one request inside a PromptSet
# ---------------------------------------------------------------------------

@dataclass
class PromptEntry:
    """The initial or optimized prompt of one generation request (label and valid configuration)."""

    prompt: str
    request: Dict[str, Any]
    score: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {"prompt": self.prompt, "request": self.request}
        if self.score is not None:
            d["score"] = self.score
        return d


# ---------------------------------------------------------------------------
# PromptSet — flows between instantiate_prompts → optimize_prompts → generate_texts
# ---------------------------------------------------------------------------

@dataclass
class PromptSet:
    """Ordered collection of prompts, one per request, produced by :meth:`Synthline.instantiate_prompts`.

    Passes through :meth:`Synthline.optimize_prompts` (which replaces the initial
    prompts with optimized prompts and attaches PACE scores) and into
    :meth:`Synthline.generate_texts`.
    """

    entries: List[PromptEntry]
    label: str = ""
    label_definition: str = ""
    samples_per_prompt: int = 1
    optimized: bool = False
    base_parameters: Dict[str, Any] = field(default_factory=dict, repr=False)

    # -- sequence protocol --------------------------------------------------

    def __len__(self) -> int:
        return len(self.entries)

    def __iter__(self) -> Iterator[PromptEntry]:
        return iter(self.entries)

    def __getitem__(self, index: int) -> PromptEntry:
        return self.entries[index]

    # -- conversion ---------------------------------------------------------

    def to_parameters(
        self,
        target_texts: int,
        llm: str,
        temperature: float,
        top_p: float,
        *,
        api_keys: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Build the run parameters that :class:`Generator` expects.

        If the prompts have been optimized, populates ``optimized_prompts``.
        Otherwise the base parameters keep the ``coverage_selection``, so the
        generator instantiates the initial prompts again.
        """
        base: Dict[str, Any] = {
            **self.base_parameters,
            "llm": llm,
            "temperature": temperature,
            "top_p": top_p,
            "target_texts": target_texts,
            "samples_per_prompt": self.samples_per_prompt,
        }

        if self.optimized:
            base["optimized_prompts"] = [
                {
                    "prompt": e.prompt,
                    "request": e.request,
                    **({"pace_score": e.score} if e.score is not None else {}),
                }
                for e in self.entries
            ]

        return base

    # -- persistence --------------------------------------------------------

    def save(self, path: str) -> None:
        """Serialize to a JSON file."""
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "label": self.label,
            "label_definition": self.label_definition,
            "samples_per_prompt": self.samples_per_prompt,
            "optimized": self.optimized,
            "entries": [e.to_dict() for e in self.entries],
            "base_parameters": self.base_parameters,
        }
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: str) -> "PromptSet":
        """Deserialize from a JSON file previously written by :meth:`save`."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        entries = [
            PromptEntry(
                prompt=e["prompt"],
                request=e["request"],
                score=e.get("score"),
            )
            for e in data["entries"]
        ]
        return cls(
            entries=entries,
            label=data.get("label", ""),
            label_definition=data.get("label_definition", ""),
            samples_per_prompt=data.get("samples_per_prompt", 1),
            optimized=data.get("optimized", False),
            base_parameters=data.get("base_parameters", {}),
        )


# ---------------------------------------------------------------------------
# Dataset — returned by Synthline.generate_texts()
# ---------------------------------------------------------------------------

@dataclass
class Dataset:
    """Retained texts, one row each (text, label, configuration values), with run metadata."""

    texts: List[Dict[str, Any]]
    metadata: Dict[str, Any] = field(default_factory=dict)

    # -- sequence protocol --------------------------------------------------

    def __len__(self) -> int:
        return len(self.texts)

    def __iter__(self) -> Iterator[Dict[str, Any]]:
        return iter(self.texts)

    # -- formatting ---------------------------------------------------------

    @staticmethod
    def format_row(text: str, request: Dict[str, Any]) -> Dict[str, Any]:
        """Format a generated text and its request into a dataset row."""
        row: Dict[str, Any] = {"Text": text}

        label = request.get("classification_label", "")
        if label:
            row["Label"] = label

        for k, v in request.items():
            if k not in OPERATING_FIELDS:
                # Leaf name from dotted FM paths, e.g. "Root.X.Y" → "Y"
                col_name = k.rsplit(".", 1)[-1] if "." in k else k
                row[col_name] = v

        return row

    @staticmethod
    def parse_row(
        row: Dict[str, Any],
        prompt: str = "",
    ) -> Dict[str, Any]:
        """Inverse of :meth:`format_row` — rebuild a generated text with its request.

        Builds the ``{"text": ..., "request": {...}}`` dict that the verifier
        and generator expect from a dataset (CSV) row.
        """
        text = row.get("Text", "")
        label = row.get("Label", "")
        values = {k: v for k, v in row.items() if k not in ("Text", "Label")}
        configuration = [{"feature": k, "value": v} for k, v in values.items()]
        request: Dict[str, Any] = {
            **values,
            "classification_label": label,
            "__configuration__": configuration,
        }
        if prompt:
            request["prompt"] = prompt
        return {"text": text, "request": request}

    # -- export -------------------------------------------------------------

    def to_csv(self) -> str:
        """Return the texts as a CSV string."""
        if not self.texts:
            return ""
        return pd.DataFrame(self.texts).to_csv(index=False, encoding="utf-8")

    def to_dataframe(self) -> pd.DataFrame:
        """Return the texts as a pandas DataFrame."""
        return pd.DataFrame(self.texts)

    def save(self, path: str) -> None:
        """Write ``data.csv`` and ``metadata.json`` to *path*."""
        out = Path(path)
        out.mkdir(parents=True, exist_ok=True)

        csv_text = self.to_csv()
        if csv_text:
            (out / "data.csv").write_text(csv_text, encoding="utf-8")

        if self.metadata:
            (out / "metadata.json").write_text(
                json.dumps(self.metadata, indent=2, ensure_ascii=False), encoding="utf-8"
            )

    @classmethod
    def load(cls, path: str) -> "Dataset":
        """Load a Dataset from a directory written by :meth:`save`."""
        src = Path(path)

        metadata: Dict[str, Any] = {}
        meta_path = src / "metadata.json"
        if meta_path.exists():
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))

        texts: List[Dict[str, Any]] = []
        csv_path = src / "data.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path, encoding="utf-8", dtype=str, keep_default_na=False)
            texts = df.to_dict("records")

        return cls(texts=texts, metadata=metadata)
