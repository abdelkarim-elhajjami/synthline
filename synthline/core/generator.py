"""Text generation: one LLM call per prompt, distributed over the requests."""

import math
import random
from typing import Any, Dict, List, Optional, Tuple

from synthline.core.llm import LLMClient
from synthline.core.promptline import Promptline
from synthline.core.schemas import structured_output_schema
from synthline.errors import (
    StructuredOutputCompatibilityError,
    StructuredOutputError,
    StructuredOutputResponseError,
    structured_output_response_error,
)
from synthline.types import GenerationResult, ProgressCallback
from synthline.utils.logger import Logger
from synthline.utils.parsing import parse_completion
from synthline.utils.progress import report_progress


class Generator:
    """Orchestrates LLM calls to produce structured synthetic texts."""

    def __init__(
        self,
        llm: LLMClient,
        promptline: Promptline,
        logger: Logger
    ) -> None:
        self._llm = llm
        self._promptline = promptline
        self._logger = logger

    async def generate(
        self,
        parameters: Dict[str, Any],
        progress_callback: ProgressCallback = None,
        api_keys: Optional[Dict[str, str]] = None
    ) -> GenerationResult:
        all_texts = []

        target_texts = int(parameters['target_texts'])
        samples_per_prompt = int(parameters['samples_per_prompt'])
        if target_texts < 1:
            raise ValueError("target_texts must be at least 1.")
        if samples_per_prompt < 1:
            raise ValueError("samples_per_prompt must be at least 1.")

        llm_settings = {k: parameters[k] for k in ['llm', 'temperature', 'top_p']}

        if 'optimized_prompts' in parameters:
            requests = []
            for optimized in parameters['optimized_prompts']:
                request = {**llm_settings, **optimized['request']}
                request['optimized_prompt'] = optimized['prompt']
                if 'pace_score' in optimized:
                    request['pace_score'] = optimized['pace_score']
                requests.append(request)
        else:
            requests = self._promptline.build_requests(parameters)

            for request in requests:
                request.update(llm_settings)

        if not requests:
            raise ValueError("Generation requires at least one request.")

        n_requests = len(requests)
        active_requests, text_counts = self._distribute_samples(
            target_texts, n_requests, samples_per_prompt, requests
        )

        generated_so_far = 0

        for i, request in enumerate(active_requests):
            texts_for_request = text_counts[i]

            request_texts = []
            while len(request_texts) < texts_for_request:
                texts_needed = texts_for_request - len(request_texts)
                count = min(texts_needed, samples_per_prompt)

                generated = await self._generate_texts(
                    request=request,
                    count=count,
                    api_keys=api_keys,
                )

                request_texts.extend(generated)
                generated_so_far += len(generated)
                if progress_callback and target_texts > 0:
                    progress = min(100.0, (generated_so_far / target_texts) * 100.0)
                    await report_progress(progress_callback, progress, "Generating texts")

            all_texts.extend(request_texts)

        all_texts = all_texts[:target_texts]

        if progress_callback:
            await report_progress(progress_callback, 100, "Generation complete")

        return GenerationResult(
            texts=all_texts,
        )

    async def generate_for_requests(
        self,
        request_counts: List[Tuple[Dict[str, Any], int]],
        samples_per_prompt: int,
        api_keys: Optional[Dict[str, str]] = None,
    ) -> GenerationResult:
        """Generate texts for explicit (request, count) pairs.

        Unlike :meth:`generate`, this method does **not** distribute
        texts via ``_distribute_samples``.  Each ``(request, count)``
        pair is fulfilled independently using the exact request provided.

        Used by alignment verification so that rejected texts are
        regenerated from the *same* request and prompt.
        """
        all_texts: List[Dict[str, Any]] = []
        if samples_per_prompt < 1:
            raise ValueError("samples_per_prompt must be at least 1.")

        for request, target_count in request_counts:
            if target_count < 0:
                raise ValueError("Target text counts cannot be negative.")

            # Ensure the exact same prompt is reused (bypass promptline.instantiate).
            regeneration_request = {k: v for k, v in request.items() if k != "prompt"}
            if "optimized_prompt" not in regeneration_request and "prompt" in request:
                regeneration_request["optimized_prompt"] = request["prompt"]

            request_texts: List[Dict[str, Any]] = []

            while len(request_texts) < target_count:
                # Always request samples_per_prompt texts to keep generation
                # conditions identical to the original run (same prompt
                # text, same JSON schema).  Excess texts are trimmed.
                count = samples_per_prompt

                generated = await self._generate_texts(
                    request=regeneration_request,
                    count=count,
                    api_keys=api_keys,
                )

                request_texts.extend(generated)

            all_texts.extend(request_texts[:target_count])

        return GenerationResult(
            texts=all_texts,
        )

    async def _generate_texts(
        self,
        request: Dict[str, Any],
        count: int,
        api_keys: Optional[Dict[str, str]] = None
    ) -> List[Dict[str, Any]]:
        """Generate texts from a single LLM call."""
        response_format = structured_output_schema(count)

        if 'optimized_prompt' in request:
            prompt = request['optimized_prompt']
        else:
            prompt = self._promptline.instantiate(request, samples_per_prompt=count)

        try:
            completion_list = await self._llm.get_batch_completions(
                prompts=[prompt],
                settings=request,
                api_keys=api_keys,
                response_format=response_format,
            )
            completion = completion_list[0]

            texts = parse_completion(completion, count)
            return [
                {
                    "text": text,
                    "request": {**request, "prompt": prompt},
                }
                for text in texts
            ]

        except StructuredOutputCompatibilityError:
            raise
        except StructuredOutputResponseError:
            raise
        except StructuredOutputError as e:
            model = request.get("llm", "unknown")
            error = structured_output_response_error(str(model), e)
            self._logger.log_error(
                f"Generation error: {error}",
                "generator",
                {"request": request},
            )
            raise error from e
        except Exception as e:
            self._logger.log_error(
                f"Generation error: {e}",
                "generator",
                {"request": request},
            )
            raise

    def _distribute_samples(
        self,
        target_texts: int,
        n_requests: int,
        samples_per_prompt: int,
        requests: List[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], List[int]]:
        """Select requests and distribute the target texts across them (DistributeSamples).

        The number of required calls is ``k = ceil(target_texts / samples_per_prompt)``.

        * When *k <= n_requests*, a random subset of *k* requests is
          selected (one call per request).
        * When *k > n_requests*, all requests are used and extra calls
          are distributed evenly across them.

        Returns ``(selected_requests, text_counts)`` aligned by index.
        """
        if n_requests == 0:
            return [], []

        k = math.ceil(target_texts / samples_per_prompt)

        if k <= n_requests:
            indices = random.sample(range(n_requests), k)
            selected = [requests[i] for i in indices]
            counts = [samples_per_prompt] * k
            return selected, counts
        else:
            calls_base = k // n_requests
            calls_remainder = k % n_requests
            counts = []
            for i in range(n_requests):
                calls = calls_base + (1 if i < calls_remainder else 0)
                counts.append(calls * samples_per_prompt)
            return list(requests), counts
