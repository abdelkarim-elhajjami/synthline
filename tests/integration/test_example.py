"""The example is active until a session uploads its own feature model."""
from pathlib import Path

import pytest

from dependencies import Dependencies

SERVER = Path(__file__).resolve().parents[2] / "server"
OTHER_FM = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<extendedFeatureModel><struct><and name="Other"/></struct></extendedFeatureModel>'
)


@pytest.fixture
def session(tmp_path, monkeypatch) -> Dependencies:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "example").symlink_to(SERVER / "example")
    return Dependencies(session_id="visitor")


def test_new_session_uses_the_example(session):
    assert session.fm_document["source_path"].endswith("example/fm.xml")
    assert "Usage" in session.glossary


def test_uploaded_feature_model_does_not_inherit_the_example_glossary(session):
    session.update_feature_model(OTHER_FM)
    assert session.fm_document["root"]["name"] == "Other"
    assert session.glossary == {}
