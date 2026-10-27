"""Tests for alignment verification and regeneration from the same request."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from synthline.core.verification import (
    request_key,
    run_alignment_verification,
    _group_rejected_by_request,
)
from synthline.errors import AlignmentVerificationError
from synthline.types import GenerationResult


# ======================================================================
# Helpers
# ======================================================================


def _make_request(request_id: str, *, optimized: bool = False) -> dict:
    """Distinct request per ID — mirrors what generator.py produces."""
    request = {
        "llm": "test-model",
        "temperature": 0.7,
        "top_p": 1.0,
        "__configuration__": [{"feature": f"Feat_{request_id}", "value": request_id}],
        "classification_label": "Test",
        "classification_label_def": "A test label",
        "prompt": f"Generate data for request {request_id}",
    }
    if optimized:
        request["optimized_prompt"] = f"Optimized prompt for request {request_id}"
    return request


def _make_text(text: str, request: dict) -> dict:
    return {"text": text, "request": request}


def _scored(item: dict, score: float):
    return (item, score)


async def _run_loop(verifier, generator, generated, parameters, threshold, texts_needed):
    return await run_alignment_verification(
        generated=generated,
        parameters=parameters,
        threshold=threshold,
        texts_needed=texts_needed,
        verifier=verifier,
        generator=generator,
    )


# ======================================================================
# _request_key tests
# ======================================================================


class TestRequestKey:
    def test_excludes_prompt(self):
        request = {"llm": "model", "prompt": "hello", "temperature": 0.7}
        key = request_key(request)
        assert "prompt" not in key
        assert "llm" in key

    def test_same_request_same_key(self):
        c1 = {"llm": "model", "temperature": 0.7, "prompt": "a"}
        c2 = {"llm": "model", "temperature": 0.7, "prompt": "b"}
        assert request_key(c1) == request_key(c2)

    def test_different_request_different_key(self):
        c1 = {"llm": "model-a", "temperature": 0.7, "prompt": "x"}
        c2 = {"llm": "model-b", "temperature": 0.7, "prompt": "x"}
        assert request_key(c1) != request_key(c2)

    def test_excludes_optimized_prompt_and_pace_score(self):
        c1 = {"llm": "model", "temperature": 0.7, "prompt": "a"}
        c2 = {
            "llm": "model",
            "temperature": 0.7,
            "prompt": "a",
            "optimized_prompt": "better a",
            "pace_score": 0.85,
        }
        assert request_key(c1) == request_key(c2)


# ======================================================================
# _group_rejected_by_request tests
# ======================================================================


class TestGroupRejectedByRequest:
    def test_single_request_multiple_rejections(self):
        request = _make_request("A")
        rejected = [
            _scored(_make_text("s1", request), 0.3),
            _scored(_make_text("s2", request), 0.4),
        ]
        groups = _group_rejected_by_request(rejected)
        assert len(groups) == 1
        _, count = list(groups.values())[0]
        assert count == 2

    def test_multiple_requests(self):
        request_a = _make_request("A")
        request_b = _make_request("B")
        rejected = [
            _scored(_make_text("a1", request_a), 0.3),
            _scored(_make_text("b1", request_b), 0.2),
            _scored(_make_text("a2", request_a), 0.4),
        ]
        groups = _group_rejected_by_request(rejected)
        assert len(groups) == 2

        key_a = request_key(request_a)
        key_b = request_key(request_b)
        assert groups[key_a][1] == 2
        assert groups[key_b][1] == 1

    def test_empty_rejected(self):
        groups = _group_rejected_by_request([])
        assert groups == {}


# ======================================================================
# _run_alignment_verification tests
# ======================================================================


class TestVerificationLoop:
    """Tests for the verification loop with regeneration from the same request."""

    def _parameters(self, spp=20):
        return {"samples_per_prompt": spp, "llm": "test", "temperature": 0.7, "top_p": 1.0}

    def test_all_accepted_first_attempt(self):
        """All texts pass → no regeneration, target_reached."""

        async def run():
            request = _make_request("A")
            texts = [_make_text(f"s{i}", request) for i in range(3)]

            verifier = MagicMock()
            verifier.verify.return_value = (
                [_scored(s, 0.9) for s in texts],  # all accepted
                [],  # no rejected
            )

            generator = AsyncMock()

            accepted, meta, warnings = await _run_loop(verifier, generator,
                texts, self._parameters(), threshold=0.6, texts_needed=3
            )

            assert len(accepted) == 3
            assert meta["termination_reason"] == "target_reached"
            generator.generate_for_requests.assert_not_called()

        asyncio.run(run())

    def test_verifier_infrastructure_failure_aborts_without_regeneration(self):
        async def run():
            request = _make_request("A")
            item = _make_text("item", request)
            verifier = MagicMock()
            verifier.verify.side_effect = AlignmentVerificationError("NLI unavailable")
            generator = AsyncMock()

            with pytest.raises(AlignmentVerificationError, match="NLI unavailable"):
                await _run_loop(
                    verifier,
                    generator,
                    [item],
                    self._parameters(),
                    threshold=0.6,
                    texts_needed=1,
                )

            generator.generate_for_requests.assert_not_called()

        asyncio.run(run())

    def test_regeneration_from_single_request(self):
        """Rejected texts of one request → regeneration from that request."""

        async def run():
            request = _make_request("A")
            s1 = _make_text("good", request)
            s2 = _make_text("bad", request)

            verifier = MagicMock()
            # Attempt 1: 1 accepted, 1 rejected
            # Attempt 2: 1 accepted (from regen)
            verifier.verify.side_effect = [
                ([_scored(s1, 0.8)], [_scored(s2, 0.3)]),
                ([_scored(_make_text("regen1", request), 0.9)], []),
            ]

            regeneration = GenerationResult(
                texts=[_make_text("regen1", request)],
            )
            generator = AsyncMock()
            generator.generate_for_requests.return_value = regeneration

            accepted, meta, warnings = await _run_loop(verifier, generator,
                [s1, s2], self._parameters(spp=20), threshold=0.6, texts_needed=2
            )

            assert len(accepted) == 2
            # generate_for_requests was called with the right request
            call_args = generator.generate_for_requests.call_args
            request_counts = call_args.kwargs["request_counts"]
            assert len(request_counts) == 1
            regenerated_request, req_count = request_counts[0]
            assert regenerated_request == request
            assert req_count == 1  # 1 rejected → 1 needed

        asyncio.run(run())

    def test_regeneration_from_several_requests(self):
        """Two requests, different rejection counts → both regenerated."""

        async def run():
            request_a = _make_request("A")
            request_b = _make_request("B")

            texts_accepted = [_make_text("a_ok", request_a)]
            rejected_texts = [
                _make_text("a_bad", request_a),
                _make_text("b_bad1", request_b),
                _make_text("b_bad2", request_b),
            ]

            verifier = MagicMock()
            verifier.verify.side_effect = [
                (
                    [_scored(s, 0.8) for s in texts_accepted],
                    [_scored(s, 0.3) for s in rejected_texts],
                ),
                (
                    [
                        _scored(_make_text("a_regen", request_a), 0.9),
                        _scored(_make_text("b_regen1", request_b), 0.8),
                        _scored(_make_text("b_regen2", request_b), 0.7),
                    ],
                    [],
                ),
            ]

            regenerated_texts = [
                _make_text("a_regen", request_a),
                _make_text("b_regen1", request_b),
                _make_text("b_regen2", request_b),
            ]
            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(
                texts=regenerated_texts
            )

            accepted, meta, warnings = await _run_loop(verifier, generator,
                texts_accepted + rejected_texts,
                self._parameters(spp=20),
                threshold=0.6,
                texts_needed=4,
            )

            assert len(accepted) == 4
            # Check request_counts
            call_args = generator.generate_for_requests.call_args
            request_counts = call_args.kwargs["request_counts"]
            counts = {request_key(c): n for c, n in request_counts}
            assert counts[request_key(request_a)] == 1
            assert counts[request_key(request_b)] == 2

        asyncio.run(run())

    def test_retry_budget_exhausted(self):
        """Texts keep failing → terminates with retry_budget_exhausted."""

        async def run():
            request = _make_request("A")
            bad = _make_text("bad", request)

            verifier = MagicMock()
            # All 4 attempts: always rejected
            verifier.verify.return_value = ([], [_scored(bad, 0.2)])

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(
                texts=[_make_text("still_bad", request)]
            )

            accepted, meta, warnings = await _run_loop(verifier, generator,
                [bad], self._parameters(spp=20), threshold=0.6, texts_needed=1
            )

            assert len(accepted) == 0
            assert meta["termination_reason"] == "retry_budget_exhausted"
            assert meta["deficit"] == 1
            assert "verification_deficit" in warnings
            # 3 regeneration calls (attempts 1→2, 2→3, 3→4; attempt 4 is final)
            assert generator.generate_for_requests.call_count == 3

        asyncio.run(run())

    def test_deficit_capped_by_global_need(self):
        """5 rejected across requests, but only 2 more texts needed globally."""

        async def run():
            request_a = _make_request("A")
            request_b = _make_request("B")

            # 8 accepted, 5 rejected, but we only need 10 total
            texts_accepted = [_make_text(f"ok{i}", request_a) for i in range(8)]
            rejected_texts = [
                _make_text("a_bad1", request_a),
                _make_text("a_bad2", request_a),
                _make_text("a_bad3", request_a),
                _make_text("b_bad1", request_b),
                _make_text("b_bad2", request_b),
            ]

            verifier = MagicMock()
            verifier.verify.side_effect = [
                (
                    [_scored(s, 0.9) for s in texts_accepted],
                    [_scored(s, 0.2) for s in rejected_texts],
                ),
                (
                    [
                        _scored(_make_text("regen1", request_a), 0.8),
                        _scored(_make_text("regen2", request_a), 0.8),
                    ],
                    [],
                ),
            ]

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(
                texts=[
                    _make_text("regen1", request_a),
                    _make_text("regen2", request_a),
                ]
            )

            accepted, meta, warnings = await _run_loop(verifier, generator,
                texts_accepted + rejected_texts,
                self._parameters(spp=20),
                threshold=0.6,
                texts_needed=10,
            )

            assert len(accepted) == 10
            # Deficit was 2, not 5 — request_counts should total at most 2
            call_args = generator.generate_for_requests.call_args
            request_counts = call_args.kwargs["request_counts"]
            total_requested = sum(c for _, c in request_counts)
            assert total_requested == 2

        asyncio.run(run())

    def test_empty_regeneration_terminates(self):
        """Generator returns no texts → terminates."""

        async def run():
            request = _make_request("A")
            bad = _make_text("bad", request)

            verifier = MagicMock()
            verifier.verify.return_value = ([], [_scored(bad, 0.2)])

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(texts=[])

            accepted, meta, warnings = await _run_loop(verifier, generator,
                [bad], self._parameters(spp=20), threshold=0.6, texts_needed=1
            )

            assert len(accepted) == 0
            assert meta["termination_reason"] == "generation_returned_empty"

        asyncio.run(run())

    def test_prompt_preserved_in_regen_request(self):
        """The request passed to generate_for_requests includes the original prompt."""

        async def run():
            request = _make_request("A")
            bad = _make_text("bad", request)

            verifier = MagicMock()
            verifier.verify.side_effect = [
                ([], [_scored(bad, 0.2)]),
                ([_scored(_make_text("good", request), 0.9)], []),
            ]

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(
                texts=[_make_text("good", request)]
            )

            await _run_loop(verifier, generator,
                [bad], self._parameters(spp=20), threshold=0.6, texts_needed=1
            )

            call_args = generator.generate_for_requests.call_args
            request_counts = call_args.kwargs["request_counts"]
            regenerated_request, _ = request_counts[0]
            # The original prompt is preserved in the request
            assert regenerated_request["prompt"] == "Generate data for request A"

        asyncio.run(run())

    def test_optimized_prompt_preserved(self):
        """PACE scenario: optimized_prompt flows through to regeneration."""

        async def run():
            request = _make_request("A", optimized=True)
            bad = _make_text("bad", request)

            verifier = MagicMock()
            verifier.verify.side_effect = [
                ([], [_scored(bad, 0.2)]),
                ([_scored(_make_text("good", request), 0.9)], []),
            ]

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(
                texts=[_make_text("good", request)]
            )

            await _run_loop(verifier, generator,
                [bad], self._parameters(spp=20), threshold=0.6, texts_needed=1
            )

            call_args = generator.generate_for_requests.call_args
            request_counts = call_args.kwargs["request_counts"]
            regenerated_request, _ = request_counts[0]
            assert regenerated_request.get("optimized_prompt") == "Optimized prompt for request A"

        asyncio.run(run())

    def test_metadata_structure(self):
        """Check alignment_verification metadata has expected keys."""

        async def run():
            request = _make_request("A")
            texts = [_make_text("s1", request)]

            verifier = MagicMock()
            verifier.verify.return_value = (
                [_scored(texts[0], 0.9)],
                [],
            )

            generator = AsyncMock()
            _, meta, _ = await _run_loop(verifier, generator,
                texts, self._parameters(), threshold=0.6, texts_needed=1
            )

            assert "threshold" in meta
            assert "retry_budget" in meta
            assert "attempts_used" in meta
            assert "texts_requested" in meta
            assert "texts_accepted" in meta
            assert "deficit" in meta
            assert "termination_reason" in meta
            assert "attempt_trace" in meta
            assert "texts_generated" in meta

        asyncio.run(run())

    def test_attempt_trace_includes_rejected_requests(self):
        """attempt_trace should include rejected_requests count."""

        async def run():
            request_a = _make_request("A")
            request_b = _make_request("B")
            texts = [
                _make_text("a1", request_a),
                _make_text("b1", request_b),
            ]

            verifier = MagicMock()
            verifier.verify.return_value = (
                [],
                [_scored(s, 0.2) for s in texts],
            )

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(texts=[])

            _, meta, _ = await _run_loop(verifier, generator,
                texts, self._parameters(spp=20), threshold=0.6, texts_needed=2
            )

            # First attempt should show 2 rejected requests
            trace = meta["attempt_trace"][0]
            assert trace["rejected_requests"] == 2

        asyncio.run(run())
