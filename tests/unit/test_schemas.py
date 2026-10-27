import pytest

from synthline.core.schemas import structured_output_schema


def test_structured_output_schema_rejects_non_positive_count():
    with pytest.raises(ValueError, match="at least 1"):
        structured_output_schema(0)
