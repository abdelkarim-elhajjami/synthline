import pytest
from unittest.mock import MagicMock, AsyncMock
from services.generation_service import _ws_verification_callback, run_generation
from services.optimization_service import run_optimization
from synthline.errors import StructuredOutputCompatibilityError
from synthline.types import (
    GenerationResult,
    OptimizedPrompt,
    PromptUpdateEvent,
    VerificationEvent,
)

@pytest.fixture
def mock_deps():
    deps = MagicMock()
    deps.system_ctx = MagicMock()
    deps.generator = MagicMock()
    deps.promptline = MagicMock()
    deps.logger = MagicMock()

    # Setup Generator to return a GenerationResult
    deps.generator.generate = AsyncMock(return_value=GenerationResult(
        texts=[{"text": "A text", "request": {}}],
    ))

    deps.promptline.instantiate_prompts.return_value = [{"request": {}, "prompt": "Initial"}]
    deps.pace = MagicMock()
    deps.pace.optimize_prompts = AsyncMock(return_value=[
        OptimizedPrompt(prompt="Improved", score=0.8, request={"prompt": "Initial"})
    ])

    active_operations = {}

    def start_operation(connection_id, operation, operation_id):
        connection_ops = active_operations.setdefault(connection_id, {})
        if operation in connection_ops:
            return False
        connection_ops[operation] = operation_id
        return True

    def get_active_operation_id(connection_id, operation):
        return active_operations.get(connection_id, {}).get(operation)

    def finish_operation(connection_id, operation, operation_id=None):
        connection_ops = active_operations.get(connection_id, {})
        active_operation_id = connection_ops.get(operation)
        if active_operation_id is None:
            return
        if operation_id is not None and active_operation_id != operation_id:
            return
        connection_ops.pop(operation, None)
        if not connection_ops and connection_id in active_operations:
            active_operations.pop(connection_id)

    deps.system_ctx.start_operation.side_effect = start_operation
    deps.system_ctx.get_active_operation_id.side_effect = get_active_operation_id
    deps.system_ctx.finish_operation.side_effect = finish_operation
    
    return deps

def test_run_generation_flow(mock_deps):
    """Test full background generation flow."""
    import asyncio
    async def run():
        # Arrange
        connection_id = "test-ws-123"
        parameters = {"target_texts": 10}
        
        # Mock WebSocket
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws

        # Register the operation as active (mimics what the HTTP route does)
        mock_deps.system_ctx.start_operation(connection_id, "generation", "op-1")

        # Act
        await run_generation(parameters, connection_id, "op-1", mock_deps)
        
        # Assert
        # 1. Check Generator called
        mock_deps.generator.generate.assert_called_once()

        # 2. Check WebSocket sequence
        # Expect calls: progress(es) -> generation_complete -> complete
        assert mock_ws.send_json.call_count >= 2

        # Check the structure of the completion message
        completion_call = mock_ws.send_json.call_args_list[-2] # Second to last should be results
        args = completion_call[0][0]
        assert args["type"] == "generation_complete"
        assert "output_content" in args

        # Check the final complete message
        final_call = mock_ws.send_json.call_args_list[-1]
        assert final_call[0][0]["type"] == "complete"

    asyncio.run(run())


def test_verification_event_is_forwarded_to_websocket(mock_deps):
    import asyncio

    async def run():
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws
        mock_deps.system_ctx.start_operation("id", "generation", "op-verify")
        callback = _ws_verification_callback(mock_deps, "id", "op-verify")

        await callback(VerificationEvent(
            attempt=2,
            max_attempts=4,
            accepted=7,
            needed=10,
            progress=88.0,
        ))

        payload = mock_ws.send_json.call_args[0][0]
        assert payload["type"] == "verification_progress"
        assert payload["attempt"] == 2
        assert payload["max_attempts"] == 4
        assert payload["accepted_so_far"] == 7
        assert payload["texts_needed"] == 10
        assert payload["progress"] == 88.0

    asyncio.run(run())

def test_run_generation_no_ws(mock_deps):
    """Test runs gracefully when WS is missing/disconnected."""
    import asyncio
    async def run():
        mock_deps.system_ctx.get_connection.return_value = None
        
        await run_generation({}, "id", "op-2", mock_deps)
        
        mock_deps.logger.log_error.assert_called()
        # Should NOT attempt generation if WS is gone immediately
        mock_deps.generator.generate.assert_not_called()

    asyncio.run(run())

def test_run_generation_error_propagation(mock_deps):
    """Test exceptions are sent to client."""
    import asyncio
    async def run():
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws
        
        # Generator raises error
        mock_deps.generator.generate.side_effect = Exception("Gen Failed")
        
        await run_generation({}, "id", "op-3", mock_deps)
        
        # Check that the error is sent to the WebSocket
        assert mock_ws.send_json.call_count >= 1
        payload = mock_ws.send_json.call_args[0][0]
        assert payload["type"] == "error"
        assert payload["message"] == "Generation error: Gen Failed"
        assert payload["operation"] == "generation"
        assert isinstance(payload.get("operation_id"), str)

    asyncio.run(run())


def test_run_generation_llm_error_payload(mock_deps):
    """Test typed LLM errors are sent with machine-readable fields."""
    import asyncio

    async def run():
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws
        mock_deps.generator.generate.side_effect = Exception("LLM rate-limited: 429 Too Many Requests")

        await run_generation({}, "id", "op-4", mock_deps)

        assert mock_ws.send_json.call_count >= 1
        payload = mock_ws.send_json.call_args[0][0]
        assert payload["type"] == "error"
        assert payload["message"] == "Generation error: LLM rate-limited: 429 Too Many Requests"
        assert payload["operation"] == "generation"
        assert isinstance(payload.get("operation_id"), str)

    asyncio.run(run())


def test_run_generation_structured_output_error_is_user_facing(mock_deps):
    """Structured-output incompatibility is explained without leaking SDK details."""
    import asyncio

    async def run():
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws
        mock_deps.generator.generate.side_effect = StructuredOutputCompatibilityError(
            "The selected model or serving endpoint for 'ollama/test-model' cannot provide "
            "the structured outputs Synthline requires. Choose a compatible model and endpoint "
            "with strict JSON Schema support, then try again."
        )

        await run_generation({}, "id", "op-structured", mock_deps)

        payload = mock_ws.send_json.call_args[0][0]
        assert payload["type"] == "error"
        assert not payload["message"].startswith("Generation error:")
        assert "unexpected keyword argument" not in payload["message"]
        assert "Choose a compatible model and endpoint" in payload["message"]

    asyncio.run(run())


def test_run_optimization_llm_error_payload(mock_deps):
    """Test optimization reports typed LLM errors over websocket."""
    import asyncio

    async def run():
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws
        mock_deps.pace.optimize_prompts.side_effect = Exception(
            "LLM rate-limited: 429 Too Many Requests"
        )

        parameters = {
            "coverage_selection": {},
            "pace_iterations": 1,
            "pace_actor_critic_calls": 1,
            "pace_candidates": 1,
        }
        await run_optimization(parameters, "id", mock_deps, operation_id="op-5")

        assert mock_ws.send_json.call_count >= 1
        payload = mock_ws.send_json.call_args[0][0]
        assert payload["type"] == "error"
        assert payload["message"] == "Optimization error: LLM rate-limited: 429 Too Many Requests"
        assert payload["operation"] == "optimization"
        assert isinstance(payload.get("operation_id"), str)

    asyncio.run(run())


def test_prompt_update_event_is_forwarded_to_websocket(mock_deps):
    import asyncio

    async def run():
        mock_ws = AsyncMock()
        mock_deps.system_ctx.get_connection.return_value = mock_ws

        async def optimize_with_update(**kwargs):
            await kwargs["prompt_update_callback"](PromptUpdateEvent(
                prompt="Improved",
                score=0.8,
                iteration=1,
                total_iterations=2,
                request_index=0,
                total_requests=1,
            ))
            return [OptimizedPrompt(
                prompt="Improved",
                score=0.8,
                request={"prompt": "Initial"},
            )]

        mock_deps.pace.optimize_prompts.side_effect = optimize_with_update
        await run_optimization(
            {
                "coverage_selection": {},
                "samples_per_prompt": 1,
                "pace_iterations": 2,
                "pace_actor_critic_calls": 1,
                "pace_candidates": 1,
            },
            "id",
            mock_deps,
            operation_id="op-update",
        )

        payloads = [call.args[0] for call in mock_ws.send_json.call_args_list]
        update = next(payload for payload in payloads if payload["type"] == "prompt_update")
        assert update["prompt"] == "Improved"
        assert update["score"] == 0.8
        assert update["iteration"] == 1
        assert update["request_index"] == 0
        assert update["total_requests"] == 1
        assert "iteration 1/2" in update["detail"]

    asyncio.run(run())
