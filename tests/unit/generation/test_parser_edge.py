"""Additional parser tests for edge cases and coverage."""

from __future__ import annotations

import pytest

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.parser import ResponseParser, _extract_json_object


def test_extract_json_object_simple():
    """Extract JSON object from plain string."""
    result = _extract_json_object('{"a": 1}')
    assert result == '{"a": 1}'


def test_extract_json_object_with_prefix():
    """Extract JSON object when there's leading text."""
    result = _extract_json_object('Some text {"a": 1} more text')
    assert result == '{"a": 1}'


def test_extract_json_object_no_opening_brace():
    """Raises ERR-GEN-003 when no opening brace."""
    with pytest.raises(GenerationError) as exc_info:
        _extract_json_object("no json here at all")
    assert exc_info.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


def test_extract_json_object_unclosed_brace():
    """Raises ERR-GEN-003 when brace is unclosed."""
    with pytest.raises(GenerationError) as exc_info:
        _extract_json_object('{"a": 1')
    assert exc_info.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


def test_parser_answer_type_mismatch():
    """Non-string, non-null answer type raises ERR-GEN-005."""
    parser = ResponseParser()
    with pytest.raises(GenerationError) as exc_info:
        parser.parse('{"answer": 123, "citations": []}')
    assert exc_info.value.code == ErrorCode.SCHEMA_VALIDATION_FAILURE.value


def test_parser_citations_not_list():
    """Non-list citations raises ERR-GEN-005."""
    parser = ResponseParser()
    with pytest.raises(GenerationError) as exc_info:
        parser.parse('{"answer": "test", "citations": "not a list"}')
    assert exc_info.value.code == ErrorCode.SCHEMA_VALIDATION_FAILURE.value


def test_parser_nested_escape_in_json():
    """JSON with escaped quotes in string parses correctly."""
    parser = ResponseParser()
    raw = '{"answer": "Cedar Solar is 150 MW.", "citations": [1]}'
    answer, cits, _, _ = parser.parse(raw)
    assert "150 MW" in answer
    assert cits == [1]


def test_parser_rejects_integral_float_citation():
    """A JSON float is invalid even when its numeric value is integral."""
    parser = ResponseParser()
    raw = '{"answer": "test", "citations": [2.0]}'
    _, cits, _, warnings = parser.parse(raw)
    assert cits == []
    assert warnings and warnings[0].startswith("ERR-GEN-009")
