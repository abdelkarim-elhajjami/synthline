"""Thin WebSocket adapter for text generation — delegates to the SDK."""
from typing import Any, Dict, Optional

from dependencies import Dependencies
from synthline._runtime import runtime_from_deps
from synthline.client import Synthline
from synthline.types import PromptEntry, PromptSet, VerificationEvent
from utils.errors import operation_error_message
from utils.websocket import send_to_connection


async def run_generation(
    parameters: Dict[str, Any],
    connection_id: str,
    operation_id: str,
    deps: Dependencies,
    *,
    verify_alignment: bool = False,
    api_keys: Optional[Dict[str, str]] = None,
) -> None:
    """Generate texts in the background and send results via WebSocket."""
    if not deps.system_ctx.get_connection(connection_id):
        deps.logger.log_error(
            f"WebSocket connection lost: {connection_id}",
            "generation_background",
            {"connection_id": connection_id, "operation_id": operation_id},
        )
        deps.system_ctx.finish_operation(connection_id, "generation", operation_id)
        return

    try:
        runtime = runtime_from_deps(deps)
        sl = Synthline._from_runtime(
            runtime=runtime,
            llm=str(parameters.get("llm", "")),
            temperature=float(parameters.get("temperature", 1.0)),
            top_p=float(parameters.get("top_p", 1.0)),
            api_keys=api_keys,
        )

        if parameters.get("optimized_prompts"):
            entries = [
                PromptEntry(
                    prompt=p["prompt"],
                    request=p["request"],
                    score=p.get("pace_score"),
                )
                for p in parameters["optimized_prompts"]
            ]
            prompts = PromptSet(
                entries=entries,
                label=str(parameters.get("classification_label", "")),
                label_definition=str(parameters.get("classification_label_def", "")),
                samples_per_prompt=int(parameters.get("samples_per_prompt", 1)),
                optimized=True,
                base_parameters={
                    "coverage_selection": parameters.get("coverage_selection"),
                    "classification_label": str(parameters.get("classification_label", "")),
                    "classification_label_def": str(parameters.get("classification_label_def", "")),
                    "samples_per_prompt": int(parameters.get("samples_per_prompt", 1)),
                    "llm": str(parameters.get("llm", "")),
                    "temperature": float(parameters.get("temperature", 1.0)),
                    "top_p": float(parameters.get("top_p", 1.0)),
                },
            )
        else:
            prompts = sl.instantiate_prompts(
                label=str(parameters.get("classification_label", "")),
                label_definition=str(parameters.get("classification_label_def", "")),
                samples_per_prompt=int(parameters.get("samples_per_prompt", 1)),
                coverage_selection=parameters.get("coverage_selection") or {},
                _parameters=parameters,
            )

            if parameters.get("optimize_prompts") is True:
                prompts = await sl.optimize_prompts(
                    prompts,
                    alpha=float(parameters.get("pace_alpha", 0.5)),
                    iterations=int(parameters.get("pace_iterations", 1)),
                    actor_critic_calls=int(parameters.get("pace_actor_critic_calls", 4)),
                    candidates=int(parameters.get("pace_candidates", 2)),
                )

        target_texts = int(parameters.get("target_texts", 0))
        dataset = await sl.generate_texts(
            prompts,
            target_texts=target_texts,
            verify=verify_alignment,
            verify_threshold=float(parameters.get("verify_threshold", 0.5)),
            on_progress=_ws_progress_callback(deps, connection_id, operation_id),
            on_verification=_ws_verification_callback(deps, connection_id, operation_id),
        )

        if _is_active(deps, connection_id, operation_id):
            await send_to_connection(
                system_ctx=deps.system_ctx,
                connection_id=connection_id,
                payload={
                    "type": "generation_complete",
                    "texts": dataset.texts,
                    "output_content": dataset.to_csv(),
                    "metadata": dataset.metadata,
                    "operation": "generation",
                    "operation_id": operation_id,
                },
                logger=deps.logger,
                component="websocket",
                failure_message="Failed to send generation results",
            )

            await send_to_connection(
                system_ctx=deps.system_ctx,
                connection_id=connection_id,
                payload={
                    "type": "complete",
                    "progress": 100,
                    "message": "Generation complete",
                    "operation": "generation",
                    "operation_id": operation_id,
                },
                logger=deps.logger,
                component="websocket",
                failure_message="Failed to send completion event",
            )

    except Exception as exc:
        deps.logger.log_error(
            str(exc),
            "generation_background",
            {"connection_id": connection_id, "operation_id": operation_id},
        )
        await send_to_connection(
            system_ctx=deps.system_ctx,
            connection_id=connection_id,
            payload={
                "type": "error",
                "message": operation_error_message("generation", exc),
                "operation": "generation",
                "operation_id": operation_id,
            },
            logger=deps.logger,
            component="websocket",
            failure_message="Failed to send error",
        )
    finally:
        deps.system_ctx.finish_operation(connection_id, "generation", operation_id)


# ---------------------------------------------------------------------------
# WebSocket callback factories
# ---------------------------------------------------------------------------

def _is_active(deps: Dependencies, connection_id: str, operation_id: str) -> bool:
    return deps.system_ctx.get_active_operation_id(connection_id, "generation") == operation_id


def _ws_progress_callback(deps: Dependencies, connection_id: str, operation_id: str):
    async def callback(progress: float, message: str) -> None:
        if not _is_active(deps, connection_id, operation_id):
            return
        await send_to_connection(
            system_ctx=deps.system_ctx,
            connection_id=connection_id,
            payload={
                "type": "progress",
                "progress": max(0.0, min(progress, 100.0)),
                "message": message,
                "operation": "generation",
                "operation_id": operation_id,
            },
            logger=deps.logger,
            component="websocket",
            failure_message="Failed to send progress",
        )
    return callback


def _ws_verification_callback(deps: Dependencies, connection_id: str, operation_id: str):
    async def callback(event: VerificationEvent) -> None:
        if not _is_active(deps, connection_id, operation_id):
            return
        await send_to_connection(
            system_ctx=deps.system_ctx,
            connection_id=connection_id,
            payload={
                "type": "verification_progress",
                "operation": "generation",
                "operation_id": operation_id,
                "attempt": event.attempt,
                "max_attempts": event.max_attempts,
                "accepted_so_far": event.accepted,
                "texts_needed": event.needed,
                "progress": event.progress,
                "message": "Verifying alignment",
            },
            logger=deps.logger,
            component="websocket",
            failure_message="Failed to send verification progress",
        )
    return callback
