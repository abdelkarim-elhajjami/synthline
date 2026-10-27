"""Tests for the shared-base workflow (verify_alignment + Dataset persistence)."""

import asyncio
import json
import os
import tempfile

import pytest
from unittest.mock import AsyncMock, MagicMock

from synthline.client import Synthline
from synthline.types import Dataset, GenerationResult


# ======================================================================
# Helpers
# ======================================================================


def _make_request(request_id: str) -> dict:
    return {
        "llm": "test-model",
        "temperature": 0.7,
        "top_p": 1.0,
        "__configuration__": [{"feature": f"Feat_{request_id}", "value": request_id}],
        "classification_label": "Test",
        "classification_label_def": "A test label",
        "prompt": f"Generate data for request {request_id}",
        # Top-level feature keys (as real requests have — format_row uses these)
        f"Feat_{request_id}": request_id,
    }


def _make_generated_text(text: str, request: dict) -> dict:
    return {"text": text, "request": request}


def _scored(item, score):
    return (item, score)


def _make_dataset_with_metadata(generated, request_id="A"):
    """Build a Dataset with formatted rows and prompts metadata."""
    request = _make_request(request_id)
    formatted = [
        Dataset.format_row(s["text"], s["request"])
        for s in generated
    ]
    configuration = {k: v for k, v in formatted[0].items() if k not in ("Text", "Label")} if formatted else {}
    prompts_meta = [{
        "prompt": request["prompt"],
        "configuration": configuration,
        "texts_retained": len(formatted),
        "optimized": False,
    }]
    metadata = {
        "run_id": "test-run",
        "samples_per_prompt": 20,
        "prompts": prompts_meta,
    }
    return Dataset(texts=formatted, metadata=metadata)


class _FakeClient:
    """Minimal stand-in for Synthline to call verify_alignment directly."""

    def __init__(self, verifier, generator, api_keys=None):
        self._runtime = MagicMock()
        self._runtime.alignment_verifier = verifier
        self._runtime.generator = generator
        self._llm = "test-model"
        self._temperature = 0.7
        self._top_p = 1.0
        self._api_keys = api_keys or {}

    async def run_verify(self, dataset, threshold=0.5, samples_per_prompt=20):
        return await Synthline.verify_alignment(self, dataset, threshold=threshold, samples_per_prompt=samples_per_prompt)


# ======================================================================
# Dataset persistence tests
# ======================================================================


class TestDatasetPersistence:
    def test_save_writes_csv_and_metadata(self):
        """Dataset.save() writes data.csv and metadata.json (no raw_samples.json)."""
        ds = Dataset(
            texts=[{"Text": "hello", "Label": "Test"}],
            metadata={"run_id": "test-123"},
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            ds.save(tmpdir)
            assert os.path.exists(os.path.join(tmpdir, "data.csv"))
            assert os.path.exists(os.path.join(tmpdir, "metadata.json"))
            assert not os.path.exists(os.path.join(tmpdir, "raw_samples.json"))

    def test_load_round_trips(self):
        """Dataset.load() restores texts and metadata."""
        original = Dataset(
            texts=[{"Text": "a text", "Label": "Test"}],
            metadata={"run_id": "rt-789", "samples_per_prompt": 20},
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            original.save(tmpdir)
            loaded = Dataset.load(tmpdir)

            assert len(loaded.texts) == 1
            assert loaded.texts[0]["Text"] == "a text"
            assert loaded.metadata["run_id"] == "rt-789"
            assert loaded.metadata["samples_per_prompt"] == 20


# ======================================================================
# parse_row tests
# ======================================================================


class TestParseRow:
    def test_round_trip(self):
        """format_row → parse_row preserves text, label, and configuration values."""
        request = _make_request("A")
        formatted = Dataset.format_row("hello world", request)
        raw = Dataset.parse_row(formatted, prompt="Generate data for request A")

        assert raw["text"] == "hello world"
        assert raw["request"]["classification_label"] == "Test"
        assert raw["request"]["prompt"] == "Generate data for request A"
        configuration = raw["request"]["__configuration__"]
        features = {c["feature"] for c in configuration}
        assert "Feat_A" in features

    def test_without_prompt(self):
        """parse_row works without prompt text."""
        formatted = {"Text": "hi", "Label": "X", "Domain": "D1"}
        raw = Dataset.parse_row(formatted)

        assert raw["text"] == "hi"
        assert raw["request"]["classification_label"] == "X"
        assert "prompt" not in raw["request"]
        assert raw["request"]["Domain"] == "D1"

    def test_features_as_top_level_request_keys(self):
        """Feature columns are preserved as top-level request keys."""
        formatted = {"Text": "t", "Label": "L", "Domain": "D", "Context": "C"}
        raw = Dataset.parse_row(formatted)

        assert raw["request"]["Domain"] == "D"
        assert raw["request"]["Context"] == "C"
        configuration = {c["feature"]: c["value"] for c in raw["request"]["__configuration__"]}
        assert configuration == {"Domain": "D", "Context": "C"}


# ======================================================================
# verify_alignment tests
# ======================================================================


class TestVerify:
    def test_verify_all_accepted(self):
        """All texts pass verification → returned as-is."""

        async def run():
            request = _make_request("A")
            raw = [
                _make_generated_text("s1", request),
                _make_generated_text("s2", request),
            ]
            ds = _make_dataset_with_metadata(raw, "A")

            reconstructed = [
                Dataset.parse_row(s, request["prompt"])
                for s in ds.texts
            ]

            verifier = MagicMock()
            verifier.verify.return_value = (
                [_scored(s, 0.9) for s in reconstructed],
                [],
            )
            generator = AsyncMock()
            client = _FakeClient(verifier, generator)

            dataset = await client.run_verify(ds, threshold=0.6)

            assert len(dataset.texts) == 2
            assert dataset.metadata["verify"] is True
            assert dataset.metadata["source_run_id"] == "test-run"
            assert dataset.metadata["alignment_verification"]["termination_reason"] == "target_reached"
            generator.generate_for_requests.assert_not_called()

        asyncio.run(run())

    def test_verify_with_regeneration(self):
        """Some texts rejected → regenerated from the same request."""

        async def run():
            request = _make_request("A")
            raw = [
                _make_generated_text("good", request),
                _make_generated_text("bad", request),
            ]
            ds = _make_dataset_with_metadata(raw, "A")

            recon_good = Dataset.parse_row(ds.texts[0], request["prompt"])
            recon_bad = Dataset.parse_row(ds.texts[1], request["prompt"])
            regen = _make_generated_text("regen", request)

            verifier = MagicMock()
            verifier.verify.side_effect = [
                ([_scored(recon_good, 0.8)], [_scored(recon_bad, 0.3)]),
                ([_scored(regen, 0.9)], []),
            ]

            generator = AsyncMock()
            generator.generate_for_requests.return_value = GenerationResult(
                texts=[regen]
            )

            client = _FakeClient(verifier, generator)
            dataset = await client.run_verify(ds, threshold=0.6)

            assert len(dataset.texts) == 2
            generator.generate_for_requests.assert_called_once()
            call_kwargs = generator.generate_for_requests.call_args.kwargs
            assert call_kwargs["samples_per_prompt"] == 20

        asyncio.run(run())

    def test_verify_preserves_original_metadata(self):
        """Original metadata fields are preserved in the output."""

        async def run():
            request = _make_request("A")
            raw = [_make_generated_text("s1", request)]
            ds = _make_dataset_with_metadata(raw, "A")
            ds.metadata["llm"] = "test-model"
            ds.metadata["optimized"] = False

            reconstructed = Dataset.parse_row(ds.texts[0], request["prompt"])

            verifier = MagicMock()
            verifier.verify.return_value = ([_scored(reconstructed, 0.9)], [])
            generator = AsyncMock()
            client = _FakeClient(verifier, generator)

            dataset = await client.run_verify(ds, threshold=0.6)

            assert dataset.metadata["llm"] == "test-model"
            assert dataset.metadata["optimized"] is False
            assert dataset.metadata["verify"] is True
            assert dataset.metadata["source_run_id"] == "test-run"
            assert dataset.metadata["run_id"] != "test-run"

        asyncio.run(run())

    def test_verify_full_round_trip(self):
        """Generate → save → load → verify_alignment → save → load: end-to-end."""

        async def run():
            request = _make_request("A")
            raw = [
                _make_generated_text("good", request),
                _make_generated_text("bad", request),
            ]

            c1 = _make_dataset_with_metadata(raw, "A")
            c1.metadata["run_id"] = "c1-run"

            with tempfile.TemporaryDirectory() as tmpdir:
                c1_path = os.path.join(tmpdir, "c1")
                c1.save(c1_path)

                loaded_c1 = Dataset.load(c1_path)
                assert len(loaded_c1.texts) == 2

                recon_good = Dataset.parse_row(loaded_c1.texts[0], request["prompt"])
                recon_bad = Dataset.parse_row(loaded_c1.texts[1], request["prompt"])
                regen = _make_generated_text("regen", request)

                verifier = MagicMock()
                verifier.verify.side_effect = [
                    ([_scored(recon_good, 0.8)], [_scored(recon_bad, 0.3)]),
                    ([_scored(regen, 0.9)], []),
                ]
                generator = AsyncMock()
                generator.generate_for_requests.return_value = GenerationResult(
                    texts=[regen]
                )
                client = _FakeClient(verifier, generator)

                c3 = await client.run_verify(loaded_c1, threshold=0.6)

                c3_path = os.path.join(tmpdir, "c3")
                c3.save(c3_path)

                loaded_c3 = Dataset.load(c3_path)
                assert len(loaded_c3.texts) == 2
                assert loaded_c3.metadata["source_run_id"] == "c1-run"
                assert not os.path.exists(os.path.join(c3_path, "raw_samples.json"))

        asyncio.run(run())

    def test_verify_empty_dataset(self):
        """verify_alignment() handles empty datasets gracefully."""

        async def run():
            ds = Dataset(
                texts=[],
                metadata={"samples_per_prompt": 1, "prompts": []},
            )

            verifier = MagicMock()
            verifier.verify.return_value = ([], [])
            generator = AsyncMock()
            client = _FakeClient(verifier, generator)

            dataset = await client.run_verify(ds, threshold=0.6)
            assert len(dataset.texts) == 0

        asyncio.run(run())

    def test_verify_after_csv_round_trip(self):
        """save → load → verify_alignment works correctly despite CSV string coercion."""

        async def run():
            request = _make_request("A")
            raw = [
                _make_generated_text("s1", request),
                _make_generated_text("s2", request),
            ]
            ds = _make_dataset_with_metadata(raw, "A")

            with tempfile.TemporaryDirectory() as tmpdir:
                ds.save(tmpdir)
                loaded = Dataset.load(tmpdir)

                # After CSV round-trip, all values are strings
                assert all(isinstance(v, str) for v in loaded.texts[0].values())

                reconstructed = [
                    Dataset.parse_row(s, request["prompt"])
                    for s in loaded.texts
                ]

                verifier = MagicMock()
                verifier.verify.return_value = (
                    [_scored(s, 0.9) for s in reconstructed],
                    [],
                )
                generator = AsyncMock()
                client = _FakeClient(verifier, generator)

                dataset = await client.run_verify(loaded, threshold=0.6)

                assert len(dataset.texts) == 2
                assert dataset.metadata["verify"] is True
                # Prompt lookup should still work after string coercion
                assert dataset.metadata["alignment_verification"]["termination_reason"] == "target_reached"

        asyncio.run(run())
