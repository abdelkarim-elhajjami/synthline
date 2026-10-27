import pytest
from unittest.mock import AsyncMock, MagicMock
from synthline.core.generator import Generator
from synthline.errors import StructuredOutputCompatibilityError, StructuredOutputResponseError

@pytest.fixture
def mock_llm():
    return AsyncMock()

@pytest.fixture
def mock_promptline():
    return MagicMock()

@pytest.fixture
def mock_logger():
    return MagicMock()

@pytest.fixture
def generator(mock_llm, mock_promptline, mock_logger):
    return Generator(mock_llm, mock_promptline, mock_logger)

def test_generate_success(generator, mock_llm, mock_promptline):
    """Test standard generation flow."""
    import asyncio
    async def run():
        parameters = {
            "llm": "gpt-4",
            "temperature": 0.7,
            "top_p": 1.0,
            "target_texts": 2,
            "samples_per_prompt": 2,
            "classification_label": "User Story",
            "classification_label_def": "A user story requirement",
            "requirement_type": "Functional",
            "requirement_subtype": "FunctionalPerspective",
            "domain": "Healthcare",
            "language": "English",
            "stakeholder_viewpoint": "Patient",
            "context": "Usage",
            "abstraction_level": "DetailedLevel"
        }

        # Mock promptline to return one request
        request = parameters.copy()
        mock_promptline.build_requests.return_value = [request]
        mock_promptline.instantiate.return_value = "Generate detailed user stories for a healthcare system..."

        mock_response = '{"samples": ["As a patient, I want to view my medical records so that I can track my health history.", "As a patient, I want to book an appointment online to save time."]}'
        mock_llm.get_batch_completions.return_value = [mock_response]

        # Act
        result = await generator.generate(parameters)

        # Assert
        assert len(result.texts) == 2
        assert result.texts[0]["text"] == "As a patient, I want to view my medical records so that I can track my health history."
        assert result.texts[0]["request"]["classification_label"] == "User Story"
        mock_llm.get_batch_completions.assert_called_once()

    asyncio.run(run())

def test_generate_raises_on_llm_failure(generator, mock_llm, mock_logger, mock_promptline):
    """LLM errors abort generation instead of returning a partial dataset."""
    import asyncio
    async def run():
        parameters = {
            "llm": "gpt-4",
            "temperature": 0.7,
            "top_p": 1.0,
            "target_texts": 1,
            "samples_per_prompt": 1
        }
        full_parameters = {
            **parameters,
            "classification_label": "Requirement",
            "classification_label_def": "A system requirement",
            "requirement_type": "Functional",
            "requirement_subtype": "DataPerspective",
            "domain": "Fintech",
            "language": "English",
            "stakeholder_viewpoint": "Product Owner",
            "context": "Business",
            "abstraction_level": "HighLevel"
        }
        mock_promptline.build_requests.return_value = [full_parameters]
        mock_promptline.instantiate.return_value = "Generate requirements..."

        class FakeProviderError(Exception):
            def __init__(self):
                super().__init__("API request rejected")
                self.status_code = 429
                self.body = {"error": {"type": "rate_limit"}}

        mock_llm.get_batch_completions.side_effect = FakeProviderError()

        with pytest.raises(FakeProviderError, match="API request rejected"):
            await generator.generate(parameters)

    asyncio.run(run())

def test_progress_reporting(generator, mock_llm, mock_promptline):
    """Test progress callback is invoked with realistic data."""
    import asyncio
    async def run():
        parameters = {
            "llm": "gpt-4",
            "temperature": 0.7,
            "top_p": 1.0,
            "target_texts": 2,
            "samples_per_prompt": 2,
            "classification_label": "Use Case",
            "classification_label_def": "A use case description",
            "requirement_type": "Functional",
            "requirement_subtype": "BehavioralPerspective",
            "domain": "E-commerce",
            "language": "English",
            "stakeholder_viewpoint": "Shopper",
            "context": "Usage",
            "abstraction_level": "DetailedLevel",
        }
        mock_promptline.build_requests.return_value = [parameters.copy()]
        mock_promptline.instantiate.return_value = "Generate use cases..."

        mock_response = '{"samples": ["Use Case: Checkout as Guest", "Use Case: Filter Products by Price"]}'
        mock_llm.get_batch_completions.return_value = [mock_response]

        mock_callback = AsyncMock()

        # Act
        await generator.generate(parameters, progress_callback=mock_callback)

        # Assert
        assert mock_callback.call_count >= 1
        mock_callback.assert_called_with(100, "Generation complete")

    asyncio.run(run())

def test_generate_raises_when_structured_output_has_wrong_count(
    generator, mock_llm, mock_promptline, mock_logger
):
    """Valid JSON that violates the requested schema aborts generation."""
    import asyncio
    async def run():
        parameters = {
            "llm": "gpt-4",
            "temperature": 0.7,
            "top_p": 1.0,
            "target_texts": 2,
            "samples_per_prompt": 2,
            "classification_label": "Requirement",
            "classification_label_def": "A cloud requirement",
            "requirement_type": "Quality",
            "requirement_subtype": "PerformanceEfficiency",
            "domain": "Cloud Infrastructure",
            "language": "English",
            "stakeholder_viewpoint": "DevOps Engineer",
            "context": "Technical",
            "abstraction_level": "DetailedLevel"
        }
        mock_promptline.build_requests.return_value = [parameters.copy()]
        mock_promptline.instantiate.return_value = "Generate requirements..."

        mock_llm.get_batch_completions.return_value = [
            '{"samples": ["The system must auto-scale based on CPU usage."]}'
        ]

        with pytest.raises(
            StructuredOutputResponseError,
            match=(
                "The selected model or serving endpoint for 'gpt-4' did not return.*"
                'Expected exactly 2 texts in "samples"'
            ),
        ):
            await generator.generate(parameters)

        assert mock_llm.get_batch_completions.call_count == 1

    asyncio.run(run())


def test_generate_preserves_llm_structured_response_error(
    generator, mock_llm, mock_promptline
):
    import asyncio

    async def run():
        error = StructuredOutputResponseError("Provider returned no completion choice.")
        mock_llm.get_batch_completions.side_effect = error
        mock_promptline.build_requests.return_value = [{
            "llm": "gpt-4",
            "temperature": 0.7,
            "top_p": 1.0,
        }]
        mock_promptline.instantiate.return_value = "Generate requirements..."

        with pytest.raises(StructuredOutputResponseError) as exc_info:
            await generator.generate({
                "llm": "gpt-4",
                "temperature": 0.7,
                "top_p": 1.0,
                "target_texts": 1,
                "samples_per_prompt": 1,
            })

        assert exc_info.value is error

    asyncio.run(run())


def test_generate_rejects_invalid_samples_per_prompt(generator, mock_llm):
    import asyncio

    async def run():
        with pytest.raises(ValueError, match="samples_per_prompt must be at least 1"):
            await generator.generate({
                "llm": "gpt-4",
                "temperature": 0.7,
                "top_p": 1.0,
                "target_texts": 1,
                "samples_per_prompt": 0,
            })

        mock_llm.get_batch_completions.assert_not_called()

    asyncio.run(run())


def test_generate_rejects_invalid_target_texts(generator, mock_llm):
    import asyncio

    async def run():
        with pytest.raises(ValueError, match="target_texts must be at least 1"):
            await generator.generate({
                "llm": "gpt-4",
                "temperature": 0.7,
                "top_p": 1.0,
                "target_texts": 0,
                "samples_per_prompt": 1,
            })

        mock_llm.get_batch_completions.assert_not_called()

    asyncio.run(run())


def test_generate_rejects_missing_requests(
    generator, mock_llm, mock_promptline
):
    import asyncio

    async def run():
        mock_promptline.build_requests.return_value = []

        with pytest.raises(ValueError, match="at least one request"):
            await generator.generate({
                "llm": "gpt-4",
                "temperature": 0.7,
                "top_p": 1.0,
                "target_texts": 1,
                "samples_per_prompt": 1,
            })

        mock_llm.get_batch_completions.assert_not_called()

    asyncio.run(run())


# ======================================================================
# generate_for_requests tests
# ======================================================================

def _make_request(request_id: str, *, optimized: bool = False) -> dict:
    """Helper to build a distinct request for testing."""
    request = {
        "llm": "test-model",
        "temperature": 0.7,
        "top_p": 1.0,
        "__configuration__": [{"feature": f"Feature_{request_id}", "value": request_id}],
        "classification_label": "Test",
        "classification_label_def": "A test label",
        "prompt": f"Generate test data for request {request_id}",
    }
    if optimized:
        request["optimized_prompt"] = f"Optimized prompt for request {request_id}"
    return request


def test_generate_for_requests_single_request(generator, mock_llm):
    """Single request, 2 texts needed."""
    import asyncio

    async def run():
        request = _make_request("A")
        mock_llm.get_batch_completions.return_value = [
            '{"samples": ["Text 1", "Text 2"]}'
        ]

        result = await generator.generate_for_requests(
            request_counts=[(request, 2)],
            samples_per_prompt=2,
        )

        assert len(result.texts) == 2
        assert result.texts[0]["text"] == "Text 1"
        mock_llm.get_batch_completions.assert_called_once()

    asyncio.run(run())


def test_generate_for_requests_multi_request(generator, mock_llm):
    """Two requests with different counts, each gets its own LLM call."""
    import asyncio

    async def run():
        request_a = _make_request("A")
        request_b = _make_request("B")

        mock_llm.get_batch_completions.side_effect = [
            ['{"samples": ["A1", "A2"]}'],
            ['{"samples": ["B1", "B2"]}'],
        ]

        result = await generator.generate_for_requests(
            request_counts=[(request_a, 1), (request_b, 2)],
            samples_per_prompt=2,
        )

        assert len(result.texts) == 3
        assert result.texts[0]["text"] == "A1"
        assert result.texts[1]["text"] == "B1"
        assert mock_llm.get_batch_completions.call_count == 2

    asyncio.run(run())


def test_generate_for_requests_uses_optimized_prompt(generator, mock_llm):
    """A request with optimized_prompt should use it instead of promptline.instantiate."""
    import asyncio

    async def run():
        request = _make_request("A", optimized=True)

        mock_llm.get_batch_completions.return_value = [
            '{"samples": ["Text 1"]}'
        ]

        result = await generator.generate_for_requests(
            request_counts=[(request, 1)],
            samples_per_prompt=1,
        )

        assert len(result.texts) == 1
        # The prompt in the text's request should be the optimized one
        text_request = result.texts[0]["request"]
        assert text_request["prompt"] == "Optimized prompt for request A"

    asyncio.run(run())


def test_generate_for_requests_sets_optimized_prompt_from_stored(
    generator, mock_llm, mock_promptline
):
    """Request without PACE: optimized_prompt is set from the stored prompt to bypass
    promptline.instantiate and reuse the exact same prompt."""
    import asyncio

    async def run():
        request = _make_request("A")  # No optimized_prompt
        assert "optimized_prompt" not in request

        mock_llm.get_batch_completions.return_value = [
            '{"samples": ["Text 1"]}'
        ]

        result = await generator.generate_for_requests(
            request_counts=[(request, 1)],
            samples_per_prompt=1,
        )

        assert len(result.texts) == 1
        # promptline.instantiate should NOT have been called
        mock_promptline.instantiate.assert_not_called()

    asyncio.run(run())


def test_generate_for_requests_raises_on_llm_failure(generator, mock_llm, mock_logger):
    """Regeneration errors abort instead of returning partial results."""
    import asyncio

    async def run():
        request_a = _make_request("A")
        request_b = _make_request("B")

        mock_llm.get_batch_completions.side_effect = [
            RuntimeError("Provider failed"),
            ['{"samples": ["B1"]}'],
        ]

        with pytest.raises(RuntimeError, match="Provider failed"):
            await generator.generate_for_requests(
                request_counts=[(request_a, 1), (request_b, 1)],
                samples_per_prompt=1,
            )

        assert mock_llm.get_batch_completions.call_count == 1

    asyncio.run(run())


def test_generate_for_requests_multi_call_per_request(generator, mock_llm):
    """A request needs 4 texts with spp=2 → 2 LLM calls."""
    import asyncio

    async def run():
        request = _make_request("A")

        mock_llm.get_batch_completions.side_effect = [
            ['{"samples": ["S1", "S2"]}'],
            ['{"samples": ["S3", "S4"]}'],
        ]

        result = await generator.generate_for_requests(
            request_counts=[(request, 4)],
            samples_per_prompt=2,
        )

        assert len(result.texts) == 4
        assert mock_llm.get_batch_completions.call_count == 2

    asyncio.run(run())


def test_generate_for_requests_empty_request(generator):
    """Empty request_counts → empty result."""
    import asyncio

    async def run():
        result = await generator.generate_for_requests(
            request_counts=[],
            samples_per_prompt=2,
        )

        assert result.texts == []

    asyncio.run(run())


def test_generate_for_requests_rejects_negative_target(generator, mock_llm):
    import asyncio

    async def run():
        with pytest.raises(ValueError, match="cannot be negative"):
            await generator.generate_for_requests(
                request_counts=[(_make_request("A"), -1)],
                samples_per_prompt=1,
            )

        mock_llm.get_batch_completions.assert_not_called()

    asyncio.run(run())
