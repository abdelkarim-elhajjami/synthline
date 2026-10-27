from unittest.mock import MagicMock, patch

import pytest

from synthline.core.alignment_scorer import AlignmentScorer


def test_build_hypothesis_from_configuration():
    scorer = AlignmentScorer(
        logger=MagicMock(),
        model_name="MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    )
    request = {
        "__configuration__": [
            {"feature": "Language", "value": "English"},
            {"feature": "Stakeholder", "value": ["Patient", "Clinician"]},
        ]
    }

    hypothesis = scorer._hypothesis(request)

    assert "Language is English" in hypothesis
    assert "Stakeholder is Patient, Clinician" in hypothesis


def test_build_hypothesis_rejects_empty_request():
    scorer = AlignmentScorer(
        logger=MagicMock(),
        model_name="MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    )

    with pytest.raises(ValueError, match="requires a request with a label or configuration values"):
        scorer._hypothesis({})


def test_default_model_and_entailment_index_are_explicit():
    assert AlignmentScorer.DEFAULT_MODEL_NAME == "MoritzLaurer/deberta-v3-base-zeroshot-v2.0"
    assert AlignmentScorer.ENTAILMENT_CLASS_INDEX == 0


def test_hypothesis_cache_key_is_order_stable():
    scorer = AlignmentScorer(
        logger=MagicMock(),
        model_name="MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    )

    request_a = {
        "__configuration__": [
            {"feature": "Language", "value": "English"},
            {"feature": "Stakeholder", "value": ["Patient", "Clinician"]},
        ]
    }
    request_b = {
        "__configuration__": [
            {"feature": "Stakeholder", "value": ["Patient", "Clinician"]},
            {"feature": "Language", "value": "English"},
        ]
    }

    statements_a = scorer._verbalize_request(request_a)
    statements_b = scorer._verbalize_request(request_b)
    key_a = scorer._build_hypothesis_cache_key(statements_a)
    key_b = scorer._build_hypothesis_cache_key(statements_b)
    assert key_a == key_b


def test_score_texts_returns_individual_scores():
    """score_texts() must return a list with one float per text."""
    import numpy as np

    scorer = AlignmentScorer(
        logger=MagicMock(),
        model_name="MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    )

    fake_logits_np = np.array([[2.0, 0.5, 0.1], [0.3, 1.8, 0.2]])

    class FakeOutputs:
        pass

    with patch.object(scorer, "_get_runtime_components") as mock_components:
        import torch

        fake_logits = torch.tensor(fake_logits_np, dtype=torch.float32)
        fake_outputs = FakeOutputs()
        fake_outputs.logits = fake_logits

        mock_model = MagicMock(return_value=fake_outputs)
        mock_tokenizer = MagicMock(return_value={"input_ids": torch.zeros(2, 10, dtype=torch.long)})
        mock_components.return_value = (mock_model, mock_tokenizer, 0)

        request = {
            "__configuration__": [{"feature": "Language", "value": "English"}]
        }
        scores = scorer.score_texts(["Text A", "Text B"], request)

        assert isinstance(scores, list)
        assert len(scores) == 2
        assert all(isinstance(s, float) for s in scores)
        # First text has high logit at index 0 → high entailment prob
        assert scores[0] > scores[1]


def test_score_batch_delegates_to_score_texts():
    """score_batch() should return the mean of score_texts(), that is, Align(B)."""
    scorer = AlignmentScorer(
        logger=MagicMock(),
        model_name="MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    )
    fake_scores = [0.8, 0.6, 0.4]

    with patch.object(scorer, "score_texts", return_value=fake_scores) as mock_scores:
        request = {
            "__configuration__": [{"feature": "Tone", "value": "Formal"}]
        }
        result = scorer.score_batch(["a", "b", "c"], request)

        mock_scores.assert_called_once_with(["a", "b", "c"], request)
        assert abs(result - 0.6) < 1e-9


def test_score_texts_rejects_empty_batch():
    scorer = AlignmentScorer(
        logger=MagicMock(),
        model_name="MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    )
    with pytest.raises(ValueError, match="empty batch of texts"):
        scorer.score_texts([], {})
