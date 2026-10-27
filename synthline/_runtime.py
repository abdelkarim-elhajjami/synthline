"""Headless wiring of Synthline core modules — no FastAPI, no WebSocket, no sessions."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

from synthline.core.alignment_scorer import AlignmentScorer
from synthline.core.alignment_verifier import AlignmentVerifier
from synthline.core.fm_parser import FM
from synthline.core.generator import Generator
from synthline.core.llm import LLMClient
from synthline.core.pace import PACE
from synthline.core.promptline import Promptline
from synthline.utils.logger import Logger


@dataclass(frozen=True)
class Runtime:
    """All wired core objects needed to run Synthline operations."""

    fm: FM
    glossary: Dict[str, str]
    llm_client: LLMClient
    promptline: Promptline
    generator: Generator
    pace: PACE
    alignment_scorer: AlignmentScorer
    alignment_verifier: AlignmentVerifier
    logger: Logger


def create_runtime(
    fm_path: str,
    glossary_path: Optional[str] = None,
    api_keys: Optional[Dict[str, str]] = None,
    *,
    debug: bool = False,
) -> Runtime:
    """Create a fully wired Runtime from file paths and optional API keys.

    API keys are resolved in order:
      1. Explicit *api_keys* dict (``{"openrouter": "sk-..."}``).
      2. Environment variables (``OPENROUTER_API_KEY``, ``OPENAI_API_KEY``,
         ``OLLAMA_BASE_URL``).
    """
    logger = Logger(debug_mode=debug)

    # --- FM ---
    fm = FM(str(fm_path))

    # --- Glossary ---
    glossary = _load_glossary(glossary_path) if glossary_path else {}

    # --- LLM client ---
    keys = api_keys or {}
    llm_client = LLMClient(
        logger=logger,
        openai_key=keys.get("openai") or os.environ.get("OPENAI_API_KEY"),
        openrouter_key=keys.get("openrouter") or os.environ.get("OPENROUTER_API_KEY"),
        ollama_base_url=keys.get("ollama_base_url") or os.environ.get("OLLAMA_BASE_URL"),
    )

    # --- Alignment Scorer & Alignment Verifier ---
    alignment_scorer = AlignmentScorer(
        logger=logger,
        model_name=AlignmentScorer.DEFAULT_MODEL_NAME,
    )
    alignment_verifier = AlignmentVerifier(
        alignment_scorer=alignment_scorer,
        logger=logger,
    )

    # --- Promptline, PACE & Generator ---
    promptline = Promptline(fm=fm, glossary=glossary)
    pace = PACE(llm_client=llm_client, logger=logger)
    generator = Generator(
        llm=llm_client,
        promptline=promptline,
        logger=logger,
    )

    return Runtime(
        fm=fm,
        glossary=glossary,
        llm_client=llm_client,
        promptline=promptline,
        generator=generator,
        pace=pace,
        alignment_scorer=alignment_scorer,
        alignment_verifier=alignment_verifier,
        logger=logger,
    )


def runtime_from_deps(deps: Any) -> Runtime:
    """Create a Runtime by reusing objects from a Dependencies container.

    Used by web interface service adapters to avoid re-initializing heavy objects
    (FM parser, NLI model, LLM clients) that already live in the DI container.
    """
    return Runtime(
        fm=deps.fm,
        glossary=deps.glossary,
        llm_client=deps.llm_client,
        promptline=deps.promptline,
        generator=deps.generator,
        pace=deps.pace,
        alignment_scorer=deps.alignment_scorer,
        alignment_verifier=deps.alignment_verifier,
        logger=deps.logger,
    )


def _load_glossary(glossary_path: str) -> Dict[str, str]:
    path = Path(glossary_path)
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if v is not None}
