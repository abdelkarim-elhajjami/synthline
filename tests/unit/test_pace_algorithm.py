import pytest
from unittest.mock import AsyncMock, MagicMock

from synthline.core.pace import PACE
from synthline.errors import (
    StructuredOutputCompatibilityError,
    StructuredOutputError,
    StructuredOutputResponseError,
)


@pytest.fixture
def mock_llm():
    llm = AsyncMock()
    llm._max_concurrency = 10
    return llm


@pytest.fixture
def mock_logger():
    return MagicMock()


@pytest.fixture
def pace_instance(mock_llm, mock_logger):
    return PACE(mock_llm, mock_logger)


def test_optimize_prompts_flow(pace_instance, mock_llm):
    """Test the high-level batch optimization flow."""
    import asyncio

    async def run():
        requests = [{"prompt": "Write a user story for login", "classification_label": "Security"}]
        parameters = {
            "domain": "Cybersecurity",
            "classification_label": "Security",
            "classification_label_def": "A security constraint",
            "language": "English",
            "stakeholder_viewpoint": "Security Engineer",
            "requirement_type": "Quality",
            "requirement_subtype": "Security",
            "context": "Technical",
            "abstraction_level": "DetailedLevel",
            "samples_per_prompt": 2,
            "pace_alpha": 0.0,
            "llm": "gpt-4",
            "temperature": 1.0,
            "top_p": 1.0,
        }

        actor_response = '{"samples": ["As a user, I want 2FA enabled to secure my account.", "As an admin, I want to enforce password complexity."]}'
        critic_response = "Critique: The stories lack acceptance criteria."
        update_response = "Write a user story for login including acceptance criteria"

        mock_llm.get_batch_completions.side_effect = [
            [actor_response],
            [critic_response],
            [update_response],
            [actor_response],
        ]

        results = await pace_instance.optimize_prompts(
            requests,
            parameters,
            n_iterations=1,
            n_actor_critic_calls=1,
            n_candidates=1,
        )

        assert len(results) == 1
        assert results[0].prompt == "Write a user story for login including acceptance criteria"
        assert isinstance(results[0].score, float)
        assert results[0].score > 0.0
        assert mock_llm.get_batch_completions.call_count >= 4

    asyncio.run(run())


def test_optimize_prompts_normalizes_string_samples_per_prompt(pace_instance):
    import asyncio

    async def run():
        pace_instance._optimize_prompt = AsyncMock(return_value=("prompt", 0.5))

        await pace_instance.optimize_prompts(
            requests=[{"prompt": "Initial prompt"}],
            parameters={"samples_per_prompt": "2", "pace_alpha": 0.0},
            n_iterations=1,
            n_actor_critic_calls=1,
            n_candidates=1,
        )

        sent_request = pace_instance._optimize_prompt.call_args.kwargs["request"]
        assert sent_request["samples_per_prompt"] == 2

    asyncio.run(run())


def test_score_logic(pace_instance):
    pace_instance._diversity = MagicMock(return_value=0.65)

    request = {"pace_alpha": 0.0}
    actor_output = '{"samples": ["Requirement 1", "Requirement 2"]}'
    score = pace_instance._score([actor_output], samples_per_prompt=2, request=request)
    assert score == pytest.approx(0.65)

    with pytest.raises(StructuredOutputError, match="invalid JSON"):
        pace_instance._score(
            ["Invalid JSON"], samples_per_prompt=2, request=request
        )


def test_rewrite_prompt_handles_failure(pace_instance, mock_llm, mock_logger):
    import asyncio

    async def run():
        mock_llm.get_batch_completions.side_effect = Exception("Rewriting failed")

        with pytest.raises(Exception, match="Rewriting failed"):
            await pace_instance._rewrite_prompt("Initial Prompt", ["Feedback"], {"llm": "gpt-4", "temperature": 1.0, "top_p": 1.0}, initial_prompt="Initial Prompt")
        mock_logger.log_error.assert_called()

    asyncio.run(run())


def test_optimize_prompts_raises_when_a_request_fails(pace_instance):
    import asyncio

    async def run():
        pace_instance._optimize_prompt = AsyncMock(
            side_effect=[
                RuntimeError("Provider failed"),
                ("prompt_ok", 0.2),
            ]
        )

        requests = [{"prompt": "p1"}, {"prompt": "p2"}]
        parameters = {"samples_per_prompt": 1, "llm": "gpt-4"}

        with pytest.raises(RuntimeError, match="Provider failed"):
            await pace_instance.optimize_prompts(
                requests=requests,
                parameters=parameters,
                n_iterations=1,
                n_actor_critic_calls=1,
                n_candidates=1,
            )

    asyncio.run(run())


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"n_iterations": 0, "n_actor_critic_calls": 1, "n_candidates": 1}, "n_iterations"),
        ({"n_iterations": 1, "n_actor_critic_calls": 0, "n_candidates": 1}, "n_actor_critic_calls"),
        ({"n_iterations": 1, "n_actor_critic_calls": 1, "n_candidates": 0}, "n_candidates"),
    ],
)
def test_optimize_prompts_rejects_invalid_work_counts(pace_instance, kwargs, message):
    import asyncio

    async def run():
        with pytest.raises(ValueError, match=message):
            await pace_instance.optimize_prompts(
                requests=[{"prompt": "p1"}],
                parameters={"samples_per_prompt": 1, "pace_alpha": 0.0},
                **kwargs,
            )

    asyncio.run(run())


def test_optimize_prompts_rejects_empty_requests(pace_instance):
    import asyncio

    async def run():
        with pytest.raises(ValueError, match="at least one request"):
            await pace_instance.optimize_prompts(
                requests=[],
                parameters={"samples_per_prompt": 1, "pace_alpha": 0.0},
                n_iterations=1,
                n_actor_critic_calls=1,
                n_candidates=1,
            )

    asyncio.run(run())


def test_actor_reports_schema_violation_as_response_error(pace_instance, mock_llm):
    import asyncio

    async def run():
        mock_llm.get_batch_completions.return_value = ["plain text"]

        with pytest.raises(
            StructuredOutputResponseError,
            match="response may have been truncated",
        ):
            await pace_instance._run_actor(
                "Generate a requirement",
                {
                    "llm": "ollama/test-model",
                    "temperature": 0.0,
                    "top_p": 1.0,
                    "samples_per_prompt": 1,
                },
            )
        assert mock_llm.get_batch_completions.call_count == 1

    asyncio.run(run())


def test_actor_preserves_llm_structured_response_error(pace_instance, mock_llm):
    import asyncio

    async def run():
        error = StructuredOutputResponseError("Provider returned no completion choice.")
        mock_llm.get_batch_completions.side_effect = error

        with pytest.raises(StructuredOutputResponseError) as exc_info:
            await pace_instance._run_actor(
                "Generate a requirement",
                {
                    "llm": "openai/gpt-4.1-mini",
                    "temperature": 0.0,
                    "top_p": 1.0,
                    "samples_per_prompt": 1,
                },
            )

        assert exc_info.value is error

    asyncio.run(run())


def test_prompt_update_callback_failure_aborts_optimization(pace_instance):
    import asyncio

    async def run():
        pace_instance._run_actor = AsyncMock(return_value='{"samples": ["A", "B"]}')
        pace_instance._run_critic = AsyncMock(return_value="Improve clarity")
        pace_instance._rewrite_prompt = AsyncMock(return_value="Improved prompt")
        pace_instance._score = MagicMock(return_value=0.8)
        callback = AsyncMock(side_effect=RuntimeError("WebSocket send failed"))

        with pytest.raises(RuntimeError, match="WebSocket send failed"):
            await pace_instance._optimize_prompt(
                request={"samples_per_prompt": 2, "pace_alpha": 0.0},
                n_iterations=1,
                n_actor_critic_calls=1,
                n_candidates=1,
                initial_prompt="Initial prompt",
                prompt_update_callback=callback,
                request_index=0,
                total_requests=1,
            )

    asyncio.run(run())


def test_score_uses_weighted_diversity_and_alignment(mock_llm, mock_logger):
    alignment_scorer = MagicMock()
    alignment_scorer.score_batch.return_value = 0.8
    pace = PACE(mock_llm, mock_logger, alignment_scorer=alignment_scorer)
    pace._diversity = MagicMock(return_value=0.6)

    actor_output = '{"samples": ["A short requirement", "A different requirement"]}'
    request = {
        "pace_alpha": 0.25,
        "__configuration__": [{"feature": "Language", "value": "English"}],
    }

    score = pace._score([actor_output], samples_per_prompt=2, request=request)

    assert score == pytest.approx((0.25 * 0.8) + (0.75 * 0.6))
    alignment_scorer.score_batch.assert_called_once()
    pace._diversity.assert_called_once()


def test_score_requires_alignment_scorer_for_non_diversity_only(mock_llm, mock_logger):
    pace = PACE(mock_llm, mock_logger)
    request = {
        "pace_alpha": 0.5,
        "__configuration__": [{"feature": "Language", "value": "English"}],
    }

    with pytest.raises(ValueError, match="requires the Alignment Scorer"):
        pace._score(
            actor_outputs=['{"samples": ["Requirement A", "Requirement B"]}'],
            samples_per_prompt=2,
            request=request,
        )


def test_score_skips_alignment_when_alpha_zero(mock_llm, mock_logger):
    alignment_scorer = MagicMock()
    alignment_scorer.score_batch = MagicMock(side_effect=AssertionError("Alignment should not be computed"))
    pace = PACE(mock_llm, mock_logger, alignment_scorer=alignment_scorer)
    pace._diversity = MagicMock(return_value=0.61)

    request = {
        "pace_alpha": 0.0,
        "__configuration__": [{"feature": "Language", "value": "English"}],
    }

    score = pace._score(
        actor_outputs=['{"samples": ["Requirement A", "Requirement B"]}'],
        samples_per_prompt=2,
        request=request,
    )

    assert score == pytest.approx(0.61)
    alignment_scorer.score_batch.assert_not_called()


def test_score_skips_diversity_when_alpha_one(mock_llm, mock_logger):
    alignment_scorer = MagicMock()
    alignment_scorer.score_batch.return_value = 0.74
    pace = PACE(mock_llm, mock_logger, alignment_scorer=alignment_scorer)
    pace._diversity = MagicMock(side_effect=AssertionError("Diversity should not be computed"))

    request = {
        "pace_alpha": 1.0,
        "__configuration__": [{"feature": "Language", "value": "English"}],
    }

    score = pace._score(
        actor_outputs=['{"samples": ["Requirement A", "Requirement B"]}'],
        samples_per_prompt=2,
        request=request,
    )

    assert score == pytest.approx(0.74)
    alignment_scorer.score_batch.assert_called_once()
