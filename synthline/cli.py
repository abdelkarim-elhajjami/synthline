"""Synthline CLI — the steps of Constrained Generation from the command line."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


def _progress_bar(progress: float, message: str, *, width: int = 30) -> str:
    """Format a single-line progress bar: [████████░░░░░░] 54% message."""
    pct = max(0.0, min(100.0, progress))
    filled = int(width * pct / 100)
    bar = "█" * filled + "░" * (width - filled)
    return f"\r  [{bar}] {pct:3.0f}% {message}"


def main(argv: Optional[list] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="synthline",
        description="Synthline — constraint-driven synthetic data generation for text classification",
    )
    sub = parser.add_subparsers(dest="command")

    # -- instantiate-prompts ------------------------------------------------
    ip = sub.add_parser(
        "instantiate-prompts",
        help="Resolve the valid configurations and instantiate the initial prompts (no LLM call)",
    )
    _add_common_args(ip)

    # -- optimize-prompts ---------------------------------------------------
    opt = sub.add_parser("optimize-prompts", help="Optimize prompts with PACE")
    _add_common_args(opt)
    opt.add_argument(
        "--llm",
        required=True,
        help="LLM model identifier (must support strict JSON Schema structured outputs)",
    )
    opt.add_argument("--temperature", type=float, help="Sampling temperature (default: 1.0)")
    opt.add_argument("--top-p", type=float, help="Nucleus sampling probability (default: 1.0)")
    opt.add_argument("--alpha", type=float, help="PACE weight α of alignment in the objective (default: 0.5)")
    opt.add_argument("--iterations", type=int, help="PACE iterations (default: 1)")
    opt.add_argument(
        "--actor-critic-calls", type=int, help="Actor and Critic calls per iteration (default: 4)"
    )
    opt.add_argument("--candidates", type=int, help="Candidates per iteration (default: 2)")
    opt.add_argument("--output", "-o", required=True, help="Output directory")

    # -- generate-texts -----------------------------------------------------
    gen = sub.add_parser("generate-texts", help="Generate texts, optionally verifying alignment")
    _add_common_args(gen)
    gen.add_argument("--prompts", help="Path to a saved PromptSet JSON (skip prompt instantiation)")
    gen.add_argument(
        "--llm",
        help="LLM model identifier (must support strict JSON Schema structured outputs)",
    )
    gen.add_argument("--temperature", type=float, help="Sampling temperature (default: 1.0)")
    gen.add_argument("--top-p", type=float, help="Nucleus sampling probability (default: 1.0)")
    gen.add_argument(
        "--target-texts",
        type=int,
        help="Target number of texts N_y for the label (required unless --verify-input)",
    )
    gen.add_argument(
        "--verify", action="store_true", default=None, help="Verify alignment with the Alignment Verifier (AV)"
    )
    gen.add_argument("--verify-threshold", type=float, help="AV threshold τ (default: 0.5)")
    gen.add_argument("--verify-input", help="Path to an existing dataset to verify (skip generation)")
    gen.add_argument("--output", "-o", required=True, help="Output directory")

    # -- check --------------------------------------------------------------
    sub.add_parser("check", help="Check a feature model").add_argument(
        "--fm", required=True, help="Path to fm.xml"
    )

    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        sys.exit(1)

    from synthline.errors import SynthlineError

    try:
        if args.command == "check":
            _cmd_check(args)
        elif args.command == "instantiate-prompts":
            _cmd_instantiate_prompts(args)
        elif args.command == "optimize-prompts":
            _cmd_optimize_prompts(args)
        elif args.command == "generate-texts":
            _cmd_generate_texts(args)
    except SynthlineError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


# ---------------------------------------------------------------------------
# Common arguments
# ---------------------------------------------------------------------------

def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--fm", help="Path to fm.xml")
    parser.add_argument("--glossary", help="Path to the contextual glossary (YAML)")
    parser.add_argument("--label", help="Label y")
    parser.add_argument("--label-definition", help="Label definition (default: empty)")
    parser.add_argument(
        "--coverage-selection",
        help="Path to a coverage selection YAML (values to cover for each FM feature)",
    )
    parser.add_argument("--samples-per-prompt", type=int, help="Samples per prompt n (default: 50)")
    parser.add_argument(
        "--parameters",
        help="Path to a YAML file bundling the run parameters; options given on the command line override it",
    )
    parser.add_argument("--debug", action="store_true", default=None)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def _cmd_check(args: argparse.Namespace) -> None:
    from synthline.core.fm_parser import FM

    try:
        fm = FM(args.fm)
        index = fm.to_dict()["index"]
        print(f"Feature model checked: target data type {fm.data_type}")
        print(f"  Nodes: {len(index)}")
        print(f"  Cross-tree constraints: {len(fm.constraints)}")
    except Exception as exc:
        print(f"Feature model check failed: {exc}", file=sys.stderr)
        sys.exit(1)


def _cmd_instantiate_prompts(args: argparse.Namespace) -> None:
    parameters = _resolve_parameters(args)
    sl = _create_client(parameters)
    prompts = sl.instantiate_prompts(
        label=parameters["label"],
        label_definition=parameters.get("label_definition", ""),
        samples_per_prompt=parameters.get("samples_per_prompt", 50),
        coverage_selection=parameters["coverage_selection"],
    )

    print(f"Instantiated {len(prompts)} initial prompt(s), one per request:")
    for i, entry in enumerate(prompts):
        print(f"\n--- Request {i + 1} ---")
        print(entry.prompt[:200] + ("..." if len(entry.prompt) > 200 else ""))

    output = parameters.get("output")
    if output:
        path = str(Path(output) / "prompts.json")
        prompts.save(path)
        print(f"\nSaved to {path}")


def _cmd_optimize_prompts(args: argparse.Namespace) -> None:
    parameters = _resolve_parameters(args)
    sl = _create_client(parameters)

    prompts = sl.instantiate_prompts(
        label=parameters["label"],
        label_definition=parameters.get("label_definition", ""),
        samples_per_prompt=parameters.get("samples_per_prompt", 50),
        coverage_selection=parameters["coverage_selection"],
    )
    print(f"Instantiated {len(prompts)} initial prompt(s). Optimizing with PACE...")

    last_pct = [-1]

    async def _on_progress(progress: float, message: str) -> None:
        pct = int(progress)
        if pct == last_pct[0]:
            return
        last_pct[0] = pct
        print(_progress_bar(progress, message), end="", flush=True)

    optimized = asyncio.run(
        sl.optimize_prompts(
            prompts,
            alpha=parameters.get("alpha", 0.5),
            iterations=parameters.get("iterations", 1),
            actor_critic_calls=parameters.get("actor_critic_calls", 4),
            candidates=parameters.get("candidates", 2),
            on_progress=_on_progress,
        )
    )
    print()

    out = Path(parameters["output"])
    out.mkdir(parents=True, exist_ok=True)
    optimized.save(str(out / "prompts.json"))
    print(f"Saved {len(optimized)} optimized prompt(s) to {out / 'prompts.json'}")
    for i, entry in enumerate(optimized):
        score_str = f" (score: {entry.score:.4f})" if entry.score is not None else ""
        print(f"  Request {i + 1}{score_str}")


def _cmd_generate_texts(args: argparse.Namespace) -> None:
    parameters = _resolve_parameters(args)

    last_pct = [-1]

    async def _on_progress(progress: float, message: str) -> None:
        pct = int(progress)
        if pct == last_pct[0]:
            return
        last_pct[0] = pct
        print(_progress_bar(progress, message), end="", flush=True)

    # -- verify-input: shared-base workflow (skip generation) ---------------
    if parameters.get("verify_input"):
        from synthline.types import Dataset

        dataset = Dataset.load(parameters["verify_input"])
        print(f"Loaded {len(dataset)} texts from {parameters['verify_input']}")

        sl = _create_client(parameters)
        output = asyncio.run(
            sl.verify_alignment(
                dataset,
                threshold=parameters.get("verify_threshold", 0.5),
                samples_per_prompt=parameters.get("samples_per_prompt", 50),
                on_progress=_on_progress,
            )
        )
        print()

        out = Path(parameters["output"])
        output.save(str(out))
        print(f"Retained {len(output)} texts after alignment verification → {out}/")
        return

    # -- standard generation path ------------------------------------------
    if not parameters.get("target_texts"):
        print("Error: --target-texts is required to generate texts", file=sys.stderr)
        sys.exit(1)

    if parameters.get("prompts"):
        from synthline.types import PromptSet

        prompts = PromptSet.load(parameters["prompts"])
        print(f"Loaded {len(prompts)} prompt(s) from {parameters['prompts']}")
    else:
        sl = _create_client(parameters)
        prompts = sl.instantiate_prompts(
            label=parameters["label"],
            label_definition=parameters.get("label_definition", ""),
            samples_per_prompt=parameters.get("samples_per_prompt", 50),
            coverage_selection=parameters["coverage_selection"],
        )
        print(f"Instantiated {len(prompts)} initial prompt(s)")

    sl = _create_client(parameters)

    output = asyncio.run(
        sl.generate_texts(
            prompts,
            target_texts=parameters["target_texts"],
            verify=parameters.get("verify", False),
            verify_threshold=parameters.get("verify_threshold", 0.5),
            on_progress=_on_progress,
        )
    )
    print()

    out = Path(parameters["output"])
    output.save(str(out))
    print(f"Retained {len(output)} texts → {out}/")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_parameters(args: argparse.Namespace) -> Dict[str, Any]:
    """Merge CLI args with an optional --parameters YAML file.

    Precedence: an option given on the command line, then the value in the file,
    then the default that each command applies when the key is missing.
    """
    parameters: Dict[str, Any] = {}

    if getattr(args, "parameters", None):
        data = yaml.safe_load(Path(args.parameters).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            parameters.update(data)

    # CLI args override YAML
    for key in (
        "fm", "glossary", "label", "label_definition", "coverage_selection",
        "samples_per_prompt", "llm", "temperature", "top_p",
        "target_texts", "verify", "verify_threshold", "verify_input", "output",
        "alpha", "iterations", "actor_critic_calls", "candidates",
        "prompts", "debug",
    ):
        val = getattr(args, key.replace("-", "_"), None)
        if val is not None:
            parameters[key] = val

    # Load the coverage selection YAML if it's a file path
    if isinstance(parameters.get("coverage_selection"), str):
        selection_path = Path(parameters["coverage_selection"])
        if selection_path.exists():
            data = yaml.safe_load(selection_path.read_text(encoding="utf-8"))
            parameters["coverage_selection"] = data if isinstance(data, dict) else {}

    return parameters


def _create_client(parameters: Dict[str, Any]) -> "Synthline":
    from synthline.client import Synthline

    if not parameters.get("fm"):
        print("Error: --fm is required", file=sys.stderr)
        sys.exit(1)

    return Synthline(
        fm=parameters["fm"],
        llm=parameters.get("llm", ""),
        glossary=parameters.get("glossary"),
        temperature=float(parameters.get("temperature", 1.0)),
        top_p=float(parameters.get("top_p", 1.0)),
        debug=parameters.get("debug", False),
    )


if __name__ == "__main__":
    main()
