from typing import Any, Dict, Optional
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Depends

from schemas import GenerationRequest, PromptInstantiationRequest, PromptInstantiationResponse
from dependencies import get_dependencies, Dependencies
from services.generation_service import run_generation
from utils.tasks import create_background_task

router = APIRouter()

@router.post("/instantiate-prompts", response_model=PromptInstantiationResponse)
async def instantiate_prompts(
    request: PromptInstantiationRequest,
    deps: Dependencies = Depends(get_dependencies)
) -> PromptInstantiationResponse:
    """Resolve the valid configurations and instantiate one initial prompt per request."""
    try:
        prompts = deps.promptline.instantiate_prompts(request.parameters)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return PromptInstantiationResponse(prompts=prompts)

@router.post("/generate-texts")
async def start_generation(
    request: GenerationRequest,
    deps: Dependencies = Depends(get_dependencies)
) -> Dict[str, Any]:
    """Generate texts from the run parameters; progress and results go through the WebSocket."""
    try:
        _ = deps.generator
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    if not deps.system_ctx.get_connection(request.connection_id):
        raise HTTPException(status_code=400, detail="WebSocket connection not found")

    parameters = request.parameters
    verify_alignment = _check_generation_parameters(parameters)

    operation_id = request.operation_id or str(uuid4())
    if not deps.system_ctx.start_operation(request.connection_id, "generation", operation_id):
        raise HTTPException(
            status_code=409,
            detail="A generation operation is already in progress for this connection.",
        )

    create_background_task(
        run_generation(
            parameters,
            request.connection_id,
            operation_id,
            deps,
            verify_alignment=verify_alignment,
            api_keys=request.api_keys,
        )
    )

    return {
        "status": "generation_started",
        "connection_id": request.connection_id,
        "operation_id": operation_id,
    }


def _check_generation_parameters(parameters: Dict[str, Any]) -> bool:
    """Check the generation parameters and return whether to verify alignment."""
    target_texts = _require_int(parameters, "target_texts", minimum=1)
    samples_per_prompt = _require_int(parameters, "samples_per_prompt", minimum=1)
    if samples_per_prompt > target_texts:
        raise HTTPException(
            status_code=422,
            detail="Samples per prompt (n) cannot be greater than the target number of texts (N_y).",
        )

    verify_alignment = _resolve_bool(parameters, "verify_alignment", default=False)
    if verify_alignment:
        _require_float(parameters, "verify_threshold", minimum=0.0, maximum=1.0)

    if _resolve_bool(parameters, "optimize_prompts", default=False):
        _require_int(parameters, "pace_iterations", minimum=1)
        _require_int(parameters, "pace_actor_critic_calls", minimum=1)
        _require_int(parameters, "pace_candidates", minimum=1)
        _require_float(parameters, "pace_alpha", minimum=0.0, maximum=1.0)

    return verify_alignment


def _require_int(parameters: Dict[str, Any], key: str, minimum: Optional[int] = None) -> int:
    raw_value = parameters.get(key)
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail=f"'{key}' must be an integer.")

    if minimum is not None and value < minimum:
        raise HTTPException(status_code=422, detail=f"'{key}' must be >= {minimum}.")
    return value


def _require_float(
    parameters: Dict[str, Any],
    key: str,
    minimum: Optional[float] = None,
    maximum: Optional[float] = None,
) -> float:
    raw_value = parameters.get(key)
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail=f"'{key}' must be numeric.")

    if minimum is not None and value < minimum:
        raise HTTPException(status_code=422, detail=f"'{key}' must be >= {minimum}.")
    if maximum is not None and value > maximum:
        raise HTTPException(status_code=422, detail=f"'{key}' must be <= {maximum}.")
    return value


def _resolve_bool(parameters: Dict[str, Any], key: str, default: bool = False) -> bool:
    raw_value = parameters.get(key, default)
    if isinstance(raw_value, bool):
        return raw_value
    raise HTTPException(status_code=422, detail=f"'{key}' must be a boolean.")
