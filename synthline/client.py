"""Synthline SDK client — the public entry point."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from synthline.core.fm_parser import FM
from synthline.core.model_compatibility import check_model_compatibility
from synthline.core.verification import (
    build_prompt_lookup,
    reconstruct_generated_texts,
    run_alignment_verification,
)

from synthline._runtime import Runtime, create_runtime
from synthline.types import (
    Dataset,
    ProgressCallback,
    PromptEntry,
    PromptSet,
    PromptUpdateCallback,
    VerificationCallback,
)


# ---------------------------------------------------------------------------
# Synthline
# ---------------------------------------------------------------------------

class Synthline:
    """Synthline SDK — the steps of Constrained Generation.

    Instantiate prompts (after resolving the valid configurations of a coverage
    selection), optimize them with PACE (optional), generate texts, and verify
    alignment with the AV (optional).

    Parameters
    ----------
    fm : str
        Path to a FeatureIDE ``fm.xml`` file.
    glossary : str | None
        Path to a YAML contextual glossary (FM feature values → definitions).
    llm : str
        LLM identifier (e.g. ``"openrouter/meta-llama/llama-3.3-70b-instruct"``).
    temperature : float
        Sampling temperature.
    top_p : float
        Nucleus sampling probability.
    api_keys : dict | None
        Provider API keys (``{"openrouter": "sk-..."}``).  Falls back to
        environment variables when omitted.
    debug : bool
        Enable debug logging.
    """

    def __init__(
        self,
        fm: str,
        llm: str,
        *,
        glossary: Optional[str] = None,
        temperature: float = 1.0,
        top_p: float = 1.0,
        api_keys: Optional[Dict[str, str]] = None,
        debug: bool = False,
    ) -> None:
        check_model_compatibility(llm)
        self._runtime = create_runtime(
            fm_path=fm,
            glossary_path=glossary,
            api_keys=api_keys,
            debug=debug,
        )
        self._llm = llm
        self._temperature = temperature
        self._top_p = top_p
        self._api_keys = api_keys

    # -- convenience properties ---------------------------------------------

    @property
    def fm(self) -> FM:
        """The parsed Feature Model."""
        return self._runtime.fm

    # -- alternate constructor (internal) ------------------------------------

    @classmethod
    def _from_runtime(
        cls,
        runtime: Runtime,
        llm: str,
        temperature: float = 1.0,
        top_p: float = 1.0,
        api_keys: Optional[Dict[str, str]] = None,
    ) -> "Synthline":
        """Build a Synthline client that reuses an existing Runtime.

        This is used by web interface service adapters to avoid re-initializing
        heavy objects that already live in the DI container.
        """
        check_model_compatibility(llm)
        client = cls.__new__(cls)
        client._runtime = runtime
        client._llm = llm
        client._temperature = temperature
        client._top_p = top_p
        client._api_keys = api_keys
        return client

    # ======================================================================
    # instantiate_prompts
    # ======================================================================

    def instantiate_prompts(
        self,
        label: str,
        label_definition: str,
        samples_per_prompt: int,
        coverage_selection: Dict[str, List[str]],
        *,
        or_group_mode: Optional[Dict[str, str]] = None,
        _parameters: Optional[Dict[str, Any]] = None,
    ) -> PromptSet:
        """Resolve the valid configurations of a coverage selection and instantiate
        one initial prompt per request (the label paired with a valid configuration).
        No LLM call.

        ``_parameters`` (internal) passes the run parameters of the web interface
        as they are, with the coverage selection already keyed by FM node id.
        """
        if _parameters is not None:
            parameters = dict(_parameters)
        else:
            parameters: Dict[str, Any] = {
                "coverage_selection": _translate_coverage_selection(
                    self._runtime.fm, coverage_selection, or_group_mode
                ),
                "classification_label": label,
                "classification_label_def": label_definition,
                "samples_per_prompt": samples_per_prompt,
                "llm": self._llm,
                "temperature": self._temperature,
                "top_p": self._top_p,
            }

        initial_prompts = self._runtime.promptline.instantiate_prompts(parameters)

        entries = [
            PromptEntry(prompt=item["prompt"], request=item["request"])
            for item in initial_prompts
        ]
        return PromptSet(
            entries=entries,
            label=label,
            label_definition=label_definition,
            samples_per_prompt=samples_per_prompt,
            optimized=False,
            base_parameters=parameters,
        )

    # ======================================================================
    # optimize_prompts
    # ======================================================================

    async def optimize_prompts(
        self,
        prompts: PromptSet,
        *,
        alpha: float = 0.5,
        iterations: int = 1,
        actor_critic_calls: int = 4,
        candidates: int = 2,
        on_progress: ProgressCallback = None,
        on_prompt_update: PromptUpdateCallback = None,
    ) -> PromptSet:
        """Optimize prompts with PACE.  Returns a new PromptSet with the optimized prompts and their scores."""
        # Rebuild the requests with their current prompts
        requests: List[Dict[str, Any]] = []
        for entry in prompts.entries:
            request = dict(entry.request)
            request["prompt"] = entry.prompt
            requests.append(request)

        parameters: Dict[str, Any] = {
            **prompts.base_parameters,
            "llm": self._llm,
            "temperature": self._temperature,
            "top_p": self._top_p,
            "pace_alpha": alpha,
            "pace_iterations": iterations,
            "pace_actor_critic_calls": actor_critic_calls,
            "pace_candidates": candidates,
            "optimize_prompts": True,
        }

        self._runtime.pace.set_alignment_scorer(
            self._runtime.alignment_scorer if alpha > 0.0 else None
        )

        optimized_prompts = await self._runtime.pace.optimize_prompts(
            requests=requests,
            parameters=parameters,
            progress_callback=on_progress,
            n_iterations=iterations,
            n_actor_critic_calls=actor_critic_calls,
            n_candidates=candidates,
            prompt_update_callback=on_prompt_update,
            api_keys=self._api_keys,
        )

        entries = [
            PromptEntry(
                prompt=result.prompt,
                request=result.request,
                score=result.score,
            )
            for result in optimized_prompts
        ]

        return PromptSet(
            entries=entries,
            label=prompts.label,
            label_definition=prompts.label_definition,
            samples_per_prompt=prompts.samples_per_prompt,
            optimized=True,
            base_parameters=prompts.base_parameters,
        )

    # ======================================================================
    # generate_texts
    # ======================================================================

    async def generate_texts(
        self,
        prompts: PromptSet,
        target_texts: int,
        *,
        verify: bool = False,
        verify_threshold: float = 0.5,
        on_progress: ProgressCallback = None,
        on_verification: VerificationCallback = None,
    ) -> Dataset:
        """Generate the target number of texts from a PromptSet; optionally verify alignment."""
        started = time.perf_counter()
        run_id = str(uuid4())

        parameters = prompts.to_parameters(
            target_texts=target_texts,
            llm=self._llm,
            temperature=self._temperature,
            top_p=self._top_p,
            api_keys=self._api_keys,
        )

        # --- progress adapter (scale to 0–80% when verification follows) --------
        gen_progress_cb = on_progress
        if on_progress and verify:
            async def gen_progress_cb(progress: float, message: str) -> None:
                await on_progress(progress * 0.8, message)

        # --- generation --------------------------------------------------------
        result = await self._runtime.generator.generate(
            parameters=parameters,
            progress_callback=gen_progress_cb,
            api_keys=self._api_keys,
        )
        generated = result.texts

        # --- alignment verification (optional) ---------------------------------
        warnings: List[str] = []
        alignment_verification: Any = False

        if verify and generated:
            if on_progress:
                await on_progress(80.0, "Verifying alignment")

            generated, alignment_verification, verification_warnings = (
                await run_alignment_verification(
                    generated=generated,
                    parameters=parameters,
                    threshold=verify_threshold,
                    texts_needed=target_texts,
                    verifier=self._runtime.alignment_verifier,
                    generator=self._runtime.generator,
                    api_keys=self._api_keys,
                    on_verification=on_verification,
                )
            )
            warnings.extend(verification_warnings)
        else:
            deficit = max(target_texts - len(generated), 0)
            if deficit > 0:
                warnings.append("generation_deficit")

        # --- format & assemble -------------------------------------------------
        rows = [
            Dataset.format_row(item["text"], item["request"])
            for item in generated
        ]

        metadata: Dict[str, Any] = {
            "run_id": run_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "llm": self._llm,
            "temperature": self._temperature,
            "top_p": self._top_p,
            "texts_requested": target_texts,
            "texts_retained": len(rows),
            "samples_per_prompt": parameters["samples_per_prompt"],
            "verify": verify,
            "verify_threshold": verify_threshold if verify else None,
            "optimized": prompts.optimized,
            "duration_seconds": round(time.perf_counter() - started, 2),
            "alignment_verification": alignment_verification,
            "prompts": _summarize_prompts(generated, parameters),
        }
        if warnings:
            metadata["warnings"] = list(warnings)

        if on_progress:
            await on_progress(100.0, "Complete")

        return Dataset(texts=rows, metadata=metadata)

    # ======================================================================
    # verify_alignment (shared-base workflow)
    # ======================================================================

    async def verify_alignment(
        self,
        dataset: Dataset,
        *,
        threshold: float = 0.5,
        samples_per_prompt: int,
        on_progress: ProgressCallback = None,
        on_verification: VerificationCallback = None,
    ) -> Dataset:
        """Verify the alignment of a generated Dataset, regenerating rejected texts.

        Rebuilds each text's request from ``dataset.texts`` and
        ``dataset.metadata["prompts"]``, so that no intermediate
        representation needs to be persisted.
        """
        started = time.perf_counter()
        run_id = str(uuid4())

        # Rebuild generated texts from the dataset rows and the metadata prompts.
        # CSV serialisation strips operating fields (llm, temperature, top_p),
        # so we restore them from this client for regeneration.
        prompt_lookup = build_prompt_lookup(dataset.metadata)
        generated = reconstruct_generated_texts(dataset.texts, prompt_lookup)
        llm_settings: Dict[str, Any] = {"llm": self._llm, "temperature": self._temperature, "top_p": self._top_p}
        for item in generated:
            item["request"].update(llm_settings)

        texts_needed = len(generated)
        parameters: Dict[str, Any] = {"samples_per_prompt": samples_per_prompt}

        if on_progress:
            await on_progress(0.0, "Verifying alignment")

        accepted, alignment_verification, verification_warnings = (
            await run_alignment_verification(
                generated=generated,
                parameters=parameters,
                threshold=threshold,
                texts_needed=texts_needed,
                verifier=self._runtime.alignment_verifier,
                generator=self._runtime.generator,
                api_keys=self._api_keys,
                on_verification=on_verification,
            )
        )

        rows = [
            Dataset.format_row(item["text"], item["request"])
            for item in accepted
        ]

        warnings: List[str] = list(verification_warnings)

        metadata: Dict[str, Any] = {
            **dataset.metadata,
            "run_id": run_id,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "verify": True,
            "verify_threshold": threshold,
            "texts_retained": len(rows),
            "samples_per_prompt": samples_per_prompt,
            "alignment_verification": alignment_verification,
            "source_run_id": dataset.metadata.get("run_id"),
            "duration_seconds": round(time.perf_counter() - started, 2),
        }
        if warnings:
            metadata["warnings"] = warnings

        if on_progress:
            await on_progress(100.0, "Complete")

        return Dataset(texts=rows, metadata=metadata)


# ======================================================================
# Coverage selection translation
# ======================================================================

def _translate_coverage_selection(
    fm: FM,
    coverage_selection: Dict[str, List[str]],
    or_group_mode: Optional[Dict[str, str]],
) -> Dict[str, Any]:
    """Translate a coverage selection keyed by feature name (``{name: [values]}``)
    into the internal form keyed by FM node id.

    Resolution strategy for each key in *coverage_selection*:
      1. Look up the node in the FM index by **name** (not path).
      2. Determine placement based on the node's group type:
         - Node is an ``alt`` or ``or`` group → ``selected_values[node.id]``
         - Node has ``is_string_feature=True`` → ``free_entry_values[node.id]``
         - Node is an ``and`` group → each selected child goes to ``selected_features``
         - Node is a leaf ``feature`` → the feature itself goes to ``selected_features``
    """
    index = fm.to_dict()["index"]

    # Build a name→entry lookup (first match wins)
    by_name: Dict[str, Dict[str, Any]] = {}
    for entry in index.values():
        name = entry["name"]
        if name not in by_name:
            by_name[name] = entry

    selected_values: Dict[str, List[str]] = {}
    free_entry_values: Dict[str, List[str]] = {}
    selected_features: List[str] = []

    for feature_name, values in coverage_selection.items():
        entry = by_name.get(feature_name)
        if entry is None:
            raise ValueError(
                f"Unknown feature '{feature_name}'. "
                f"Available features: {sorted(by_name.keys())}"
            )

        group_type = entry["group_type"]

        if group_type in ("alt", "or"):
            # Node IS an alt/or group — values are option names under it
            selected_values[entry["id"]] = list(values)
        elif entry.get("is_string_feature"):
            # Free-entry feature — values supplied for the run
            free_entry_values[entry["id"]] = list(values)
        elif group_type == "and":
            # AND group — each value is the name of a child to select
            for v in values:
                child_entry = by_name.get(v)
                if child_entry and child_entry.get("parent_id") == entry["id"]:
                    selected_features.append(child_entry["id"])
                else:
                    candidate = f"{entry['id']}.{v}"
                    if candidate in index:
                        selected_features.append(candidate)
                    else:
                        raise ValueError(
                            f"'{v}' is not a child of AND-group '{feature_name}'."
                        )
        else:
            # Leaf feature — select the feature itself
            selected_features.append(entry["id"])

    return {
        "selected_values": selected_values,
        "free_entry_values": free_entry_values,
        "selected_features": selected_features,
        "or_group_mode": dict(or_group_mode) if or_group_mode else {},
    }


# ======================================================================
# Metadata helpers
# ======================================================================

def _summarize_prompts(
    generated: List[Dict[str, Any]],
    parameters: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Deduplicate the retained texts by prompt and collect per-prompt metadata."""
    seen: Dict[str, Dict[str, Any]] = {}
    for item in generated:
        request = item.get("request", {})
        prompt = request.get("prompt", "")
        if prompt not in seen:
            optimized = "optimized_prompt" in request
            entry: Dict[str, Any] = {
                "prompt": prompt,
                "configuration": _configuration_of(request),
                "texts_retained": 0,
                "optimized": optimized,
            }
            if optimized:
                pace_score = request.get("pace_score")
                if pace_score is not None:
                    entry["pace_score"] = round(float(pace_score), 4)
                entry["pace"] = {
                    "iterations": int(parameters.get("pace_iterations", 0)),
                    "actor_critic_calls": int(parameters.get("pace_actor_critic_calls", 0)),
                    "candidates": int(parameters.get("pace_candidates", 0)),
                    "alpha": float(parameters.get("pace_alpha", 0.5)),
                }
            seen[prompt] = entry
        seen[prompt]["texts_retained"] += 1
    return list(seen.values())


def _configuration_of(request: Dict[str, Any]) -> Dict[str, Any]:
    configuration = request.get("__configuration__", [])
    result: Dict[str, Any] = {}
    for item in configuration:
        if not isinstance(item, dict):
            continue
        feature = item.get("feature", "")
        value = item.get("value")
        if feature and value not in (None, "", []):
            result[feature] = value
    return result
