"""Tests for ResponseParser — AC-05-021..025."""
from __future__ import annotations

import pytest

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.parser import ResponseParser


@pytest.fixture
def parser() -> ResponseParser:
    return ResponseParser()


def test_parse_valid_json(parser):
    """AC-05-021: valid JSON object extracted correctly."""
    raw = '{"answer": "Cedar Solar is 150 MW.", "citations": [1]}'
    answer, citations, abstention, warnings = parser.parse(raw)
    assert answer == "Cedar Solar is 150 MW."
    assert citations == [1]
    assert abstention is None
    assert warnings == []


def test_parse_strips_markdown_fences(parser):
    """AC-05-022: markdown code fences are stripped."""
    raw = '```json\n{"answer": "test", "citations": [1, 2]}\n```'
    answer, citations, abstention, warnings = parser.parse(raw)
    assert answer == "test"
    assert citations == [1, 2]


def test_parse_null_answer(parser):
    """AC-05-023: answer=null returns answer=None."""
    raw = '{"answer": null, "citations": []}'
    answer, citations, abstention, warnings = parser.parse(raw)
    assert answer is None
    assert citations == []
    assert abstention == "ABSTAIN_MODEL_ABSTAINED"


def test_parse_empty_string_abstains(parser):
    """AC-05-024: answer="" triggers abstention (ABSTAIN_MODEL_ABSTAINED)."""
    raw = '{"answer": "", "citations": []}'
    answer, citations, abstention, warnings = parser.parse(raw)
    assert answer is None
    assert abstention == "ABSTAIN_MODEL_ABSTAINED"


def test_parse_missing_answer_key_raises(parser):
    """AC-05-025: missing 'answer' key raises ERR-GEN-005."""
    raw = '{"citations": [1]}'
    with pytest.raises(GenerationError) as exc_info:
        parser.parse(raw)
    assert exc_info.value.code == ErrorCode.SCHEMA_VALIDATION_FAILURE.value


def test_parse_missing_citations_key_raises(parser):
    """AC-05-026: missing 'citations' key raises ERR-GEN-005."""
    raw = '{"answer": "test"}'
    with pytest.raises(GenerationError) as exc_info:
        parser.parse(raw)
    assert exc_info.value.code == ErrorCode.SCHEMA_VALIDATION_FAILURE.value


def test_parse_non_integer_citations_discarded(parser):
    """Non-integer citation values are discarded with ERR-GEN-009 warning."""
    raw = '{"answer": "test", "citations": [1, "abc", 2.5]}'
    answer, citations, abstention, warnings = parser.parse(raw)
    assert citations == [1]  # 2.5 is float == int(2.5) so it converts; "abc" discarded
    assert any("ERR-GEN-009" in w for w in warnings)


def test_parse_no_json_raises(parser):
    """No JSON object at all raises ERR-GEN-003."""
    with pytest.raises(GenerationError) as exc_info:
        parser.parse("There is no JSON here")
    assert exc_info.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


def test_parse_extra_keys_warns(parser):
    """Extra JSON keys emit ERR-GEN-015 warning."""
    raw = '{"answer": "test", "citations": [1], "extra_key": "value"}'
    _, _, _, warnings = parser.parse(raw)
    assert any("ERR-GEN-015" in w for w in warnings)


def test_parse_nested_json_extracts_first(parser):
    """Extracts first valid JSON object from text with extra content."""
    raw = 'Here is my answer: {"answer": "result", "citations": [1]} done.'
    answer, citations, _, _ = parser.parse(raw)
    assert answer == "result"
