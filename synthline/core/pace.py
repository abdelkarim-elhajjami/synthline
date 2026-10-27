"""
Implementation of PACE (Prompt Actor-Critic Editing) for Synthline.
https://aclanthology.org/2024.findings-acl.436/
"""
import asyncio
from typing import Any, Dict, List, Optional, Tuple

from synthline.core.alignment_scorer import AlignmentScorer
from synthline.core.constants import PACE_EVENT_FINAL, PACE_EVENT_NEW_BEST, configuration_values
from synthline.core.llm import LLMClient
from synthline.core.schemas import structured_output_schema
from synthline.errors import (
    StructuredOutputCompatibilityError,
    StructuredOutputError,
    StructuredOutputResponseError,
    structured_output_response_error,
)
from synthline.types import (
    OptimizedPrompt,
    ProgressCallback,
    PromptUpdateCallback,
    PromptUpdateEvent,
    StepCallback,
)
from synthline.utils.logger import Logger
from synthline.utils.parsing import parse_completion
from synthline.utils.progress import report_progress


class PACE:
    def __init__(
        self,
        llm_client: LLMClient,
        logger: Logger,
        alignment_scorer: Optional[AlignmentScorer] = None,
    ) -> None:
        self._llm = llm_client
        self._logger = logger
        self._alignment_scorer = alignment_scorer
        self._sbert_model = None
        self._sbert_load_attempted = False

    def set_alignment_scorer(self, alignment_scorer: Optional[AlignmentScorer]) -> None:
        """Set the Alignment Scorer used to score candidate prompts (Align(B))."""
        self._alignment_scorer = alignment_scorer

    async def optimize_prompts(
        self,
        requests: List[Dict[str, Any]],
        parameters: Dict[str, Any],
        *,
        n_iterations: int,
        n_actor_critic_calls: int,
        n_candidates: int,
        progress_callback: ProgressCallback = None,
        prompt_update_callback: PromptUpdateCallback = None,
        api_keys: Optional[Dict[str, str]] = None
    ) -> List[OptimizedPrompt]:
        """Optimize the prompts of several requests in parallel, one PACE run per request."""
        for name, value in (
            ("n_iterations", n_iterations),
            ("n_actor_critic_calls", n_actor_critic_calls),
            ("n_candidates", n_candidates),
        ):
            if value < 1:
                raise ValueError(f"{name} must be at least 1.")

        samples_per_prompt = int(parameters.get("samples_per_prompt", 0))
        if samples_per_prompt < 1:
            raise ValueError("samples_per_prompt must be at least 1.")
        normalized_parameters = {**parameters, "samples_per_prompt": samples_per_prompt}
        self._resolve_alpha(normalized_parameters)
        if not requests:
            raise ValueError("PACE optimization requires at least one request.")

        semaphore = asyncio.Semaphore(LLMClient.MAX_CONCURRENCY)
        tasks: List[asyncio.Task] = []
        total_requests = len(requests)

        completed_iterations = 0
        total_iterations = total_requests * n_iterations

        async def update_progress():
            nonlocal completed_iterations
            completed_iterations += 1
            progress = (completed_iterations / total_iterations) * 100
            await report_progress(progress_callback, progress, "Optimizing prompts")

        async def _run_request(
            request_idx: int,
            request: Dict[str, Any],
        ) -> Tuple[int, OptimizedPrompt]:
            async with semaphore:
                request_parameters = {**normalized_parameters, **request}
                request_parameters["samples_per_prompt"] = samples_per_prompt
                initial_prompt = request.get('prompt', None)
                prompt, score = await self._optimize_prompt(
                    request=request_parameters,
                    progress_callback=update_progress,
                    initial_prompt=initial_prompt,
                    n_iterations=n_iterations,
                    n_actor_critic_calls=n_actor_critic_calls,
                    n_candidates=n_candidates,
                    prompt_update_callback=prompt_update_callback,
                    request_index=request_idx,
                    total_requests=total_requests,
                    api_keys=api_keys,
                )
                return request_idx, OptimizedPrompt(
                    prompt=prompt, score=score, request=request,
                )

        for i, request in enumerate(requests):
            tasks.append(asyncio.create_task(_run_request(i, request)))

        indexed_results: Dict[int, OptimizedPrompt] = {}
        for task in asyncio.as_completed(tasks):
            try:
                idx, result = await task
                indexed_results[idx] = result
            except Exception as e:
                self._logger.log_error(
                    f"PACE optimization failed: {str(e)}",
                    "pace_batch",
                    {},
                )
                for pending_task in tasks:
                    if not pending_task.done():
                        pending_task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                raise

        results: List[OptimizedPrompt] = [
            indexed_results[idx] for idx in sorted(indexed_results)
        ]

        # Ensure progress reaches 100% when finished
        await report_progress(progress_callback, 100, "Optimization complete")

        return results

    async def _optimize_prompt(
        self,
        *,
        request: Dict[str, Any],
        n_iterations: int,
        n_actor_critic_calls: int,
        n_candidates: int,
        progress_callback: StepCallback = None,
        initial_prompt: Optional[str] = None,
        prompt_update_callback: PromptUpdateCallback = None,
        request_index: Optional[int] = None,
        total_requests: Optional[int] = None,
        api_keys: Optional[Dict[str, str]] = None
    ) -> Tuple[str, float]:
        """Optimize the prompt of a single request; the request stays fixed."""
        current_prompt = initial_prompt
        best_prompt = current_prompt
        best_score = 0.0

        # Repeat until convergence or max iterations
        for t in range(n_iterations):
            async def _actor_critic_pair():
                actor_output = await self._run_actor(prompt=current_prompt, request=request, api_keys=api_keys)
                feedback = await self._run_critic(
                    prompt=current_prompt, actor_output=actor_output, request=request, api_keys=api_keys,
                )
                return actor_output, feedback

            pairs = await asyncio.gather(*[_actor_critic_pair() for _ in range(n_actor_critic_calls)])
            all_feedback = [f for _, f in pairs]

            async def _score_candidate():
                candidate_prompt = await self._rewrite_prompt(
                    current_prompt, all_feedback, request,
                    initial_prompt=initial_prompt, api_keys=api_keys,
                )
                candidate_outputs = list(await asyncio.gather(*[
                    self._run_actor(prompt=candidate_prompt, request=request, api_keys=api_keys)
                    for _ in range(n_actor_critic_calls)
                ]))
                score = self._score(
                    actor_outputs=candidate_outputs,
                    samples_per_prompt=request["samples_per_prompt"],
                    request=request,
                )
                return candidate_prompt, score

            results = await asyncio.gather(*[_score_candidate() for _ in range(n_candidates)])
            all_candidate_prompts = [p for p, _ in results]
            all_candidate_scores = [s for _, s in results]

            if all_candidate_prompts:
                best_idx = all_candidate_scores.index(max(all_candidate_scores))
                candidate_prompt = all_candidate_prompts[best_idx]
                candidate_score = all_candidate_scores[best_idx]

                if candidate_score > best_score:
                    best_prompt = candidate_prompt
                    best_score = candidate_score

                    self._logger.log_prompt(
                        prompt=best_prompt,
                        score=best_score,
                        event=PACE_EVENT_NEW_BEST,
                        request=request
                    )

                current_prompt = candidate_prompt

                if prompt_update_callback:
                    await prompt_update_callback(PromptUpdateEvent(
                        prompt=best_prompt,
                        score=best_score,
                        iteration=t + 1,
                        total_iterations=n_iterations,
                        request_index=request_index,
                        total_requests=total_requests,
                    ))

            if progress_callback:
                await progress_callback()

        # Log final results
        self._logger.log_prompt(
            prompt=best_prompt,
            score=best_score,
            event=PACE_EVENT_FINAL,
            request=request
        )

        return best_prompt, best_score

    async def _run_actor(
        self,
        prompt: str,
        request: Dict[str, Any],
        api_keys: Optional[Dict[str, str]] = None
    ) -> str:
        """Run an Actor call: generate temporary texts from the current prompt."""
        samples_per_prompt = int(request["samples_per_prompt"])
        try:
            completions = await self._llm.get_batch_completions(
                prompts=[prompt],
                settings=request,
                api_keys=api_keys,
                response_format=structured_output_schema(samples_per_prompt),
            )
            parse_completion(completions[0], samples_per_prompt)
            return completions[0]

        except StructuredOutputCompatibilityError:
            raise
        except StructuredOutputResponseError:
            raise
        except StructuredOutputError as e:
            model = request.get("llm", "unknown")
            error = structured_output_response_error(str(model), e)
            self._logger.log_error(
                f"Actor error: {error}",
                "pace",
                {"prompt": prompt},
            )
            raise error from e
        except Exception as e:
            self._logger.log_error(
                f"Actor error: {str(e)}",
                "pace",
                {"prompt": prompt},
            )
            raise

    async def _run_critic(
        self,
        prompt: str,
        actor_output: str,
        request: Dict[str, Any],
        api_keys: Optional[Dict[str, str]] = None
    ) -> str:
        """Run a Critic call: textual feedback on the temporary texts of the current prompt."""
        constraints_text = self._configuration_text(request)
        samples_per_prompt = request.get("samples_per_prompt", 1)

        critique_prompt = f"""Instruction:
"{prompt}"

Output ({samples_per_prompt} items):
{actor_output}

Verify that:
1. Each item satisfies:
{constraints_text}
2. The items are semantically diverse to support downstream classifier generalization.

If the output falls short on any point, describe specifically how."""

        critic_settings: Dict[str, Any] = {
            'llm': request['llm'],
            'temperature': request['temperature'],
            'top_p': request['top_p'],
        }

        try:
            completions = await self._llm.get_batch_completions(
                prompts=[critique_prompt],
                settings=critic_settings,
                api_keys=api_keys
            )
            return completions[0] if completions else ""

        except Exception as e:
            self._logger.log_error(
                f"Critic error: {str(e)}",
                "pace",
                {"prompt": prompt, "actor_output": actor_output},
            )
            raise

    async def _rewrite_prompt(
        self,
        current_prompt: str,
        feedback_list: List[str],
        request: Dict[str, Any],
        initial_prompt: str,
        api_keys: Optional[Dict[str, str]] = None
    ) -> str:
        """Rewriting call: propose a candidate prompt from the feedback, preserving the initial instructions."""

        combined_feedback = "\n\n".join([f"Feedback {i+1}:\n{fb}" for i, fb in enumerate(feedback_list)])
        update_prompt = f"""Current Instruction:
"{current_prompt}"

Reference Instruction:
"{initial_prompt}"

Critiques:
{combined_feedback}

Rewrite the Current Instruction to address the Critiques, preserving from the Reference Instruction:
- The sample count and artefact type
- All constraints exactly as stated

Return only the rewritten instruction."""

        update_settings: Dict[str, Any] = {
            'llm': request['llm'],
            'temperature': request['temperature'],
            'top_p': request['top_p'],
        }

        try:
            completions = await self._llm.get_batch_completions(
                prompts=[update_prompt],
                settings=update_settings,
                api_keys=api_keys
            )
            updated_prompt = completions[0].strip() if completions and completions[0] else current_prompt
            # Strip surrounding quotes if the LLM added them
            if len(updated_prompt) >= 2 and updated_prompt.startswith('"') and updated_prompt.endswith('"'):
                updated_prompt = updated_prompt[1:-1].strip()
            return updated_prompt

        except Exception as e:
            self._logger.log_error(
                f"Rewriting error: {str(e)}",
                "pace",
                {"current_prompt": current_prompt},
            )
            raise

    def _configuration_text(self, request: Dict[str, Any]) -> str:
        """List the configuration values of the request for the Critic."""
        lines = []
        for feature, value in configuration_values(request):
            if isinstance(value, list):
                value_str = ", ".join(str(v) for v in value if str(v).strip())
            else:
                value_str = str(value)
            if not value_str.strip():
                continue
            lines.append(f"- Satisfy {feature}: {value_str}.")
        return "\n".join(lines)

    def _score(
        self,
        actor_outputs: List[str],
        samples_per_prompt: int,
        request: Dict[str, Any],
    ) -> float:
        """Score(B) = alpha * Align(B) + (1 - alpha) * Div(B) on the temporary texts of a candidate."""
        texts = []

        for actor_output in actor_outputs:
            parsed = parse_completion(actor_output, samples_per_prompt)
            texts.extend(parsed)

        # Need at least two texts to calculate pairwise distance
        if len(texts) <= 1:
            return 0.0

        alpha = self._resolve_alpha(request)
        if alpha == 0.0:
            return self._diversity(texts)

        if self._alignment_scorer is None:
            raise ValueError(
                "PACE requires the Alignment Scorer when pace_alpha is greater than 0.0."
            )

        try:
            alignment = self._alignment_scorer.score_batch(
                texts=texts,
                request=request,
            )
        except Exception as e:
            self._logger.log_error(
                f"Alignment scoring failed: {str(e)}",
                "pace_eval",
            )
            raise

        if alpha == 1.0:
            return alignment

        diversity = self._diversity(texts)
        return (alpha * alignment) + ((1.0 - alpha) * diversity)

    def _resolve_alpha(self, parameters: Dict[str, Any]) -> float:
        raw_alpha = parameters.get("pace_alpha", 0.5)
        try:
            alpha = float(raw_alpha)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid pace_alpha value: {raw_alpha}") from exc

        if not 0.0 <= alpha <= 1.0:
            raise ValueError(f"pace_alpha must be between 0.0 and 1.0. Received: {alpha}")
        return alpha

    def _diversity(self, texts: List[str]) -> float:
        """Div(B): mean pairwise cosine distance between the embeddings of the texts."""
        import numpy as np
        from sklearn.metrics.pairwise import cosine_distances

        model = self._get_sbert_model()
        embeddings = model.encode(texts)
        distances = cosine_distances(embeddings)
        avg_distance = np.mean(distances[np.triu_indices(len(texts), k=1)])
        return float(avg_distance)

    def _get_sbert_model(self):
        if self._sbert_load_attempted:
            if self._sbert_model is None:
                raise RuntimeError("SBERT model is not available after initialization failure.")
            return self._sbert_model

        self._sbert_load_attempted = True
        try:
            from sentence_transformers import SentenceTransformer

            self._sbert_model = SentenceTransformer("all-mpnet-base-v2")
            return self._sbert_model
        except Exception as exc:
            self._sbert_model = None
            raise RuntimeError(
                f"Failed to initialize SBERT model for diversity scoring: {exc}"
            ) from exc
