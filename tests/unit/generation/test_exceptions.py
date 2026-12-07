"""Tests for GenerationError exception class."""
from __future__ import annotations

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError


def test_error_has_code_and_message():
    """GenerationError has code and message attributes."""
    err = GenerationError(ErrorCode.OLLAMA_UNAVAILABLE, "Ollama not running")
    assert err.code == "ERR-GEN-001"
    assert err.message == "Ollama not running"


def test_error_str_format():
    """str(error) returns 'CODE: message'."""
    err = GenerationError(ErrorCode.INFERENCE_TIMEOUT, "timed out")
    assert str(err) == "ERR-GEN-004: timed out"


def test_error_with_string_code():
    """GenerationError accepts a string code directly."""
    err = GenerationError("ERR-GEN-007", "query invalid")
    assert err.code == "ERR-GEN-007"


def test_error_context_dict():
    """GenerationError stores optional context dict."""
    err = GenerationError(
        ErrorCode.OLLAMA_HTTP_ERROR, "503", context={"http_status": 503}
    )
    assert err.context["http_status"] == 503


def test_error_context_default_empty():
    """GenerationError context defaults to empty dict."""
    err = GenerationError(ErrorCode.BUDGET_EXHAUSTED, "no items")
    assert err.context == {}


def test_all_error_codes_have_values():
    """All error codes have correct ERR-GEN-NNN format."""
    for code in ErrorCode:
        assert code.value.startswith("ERR-GEN-")
        # Extract number and verify it's 1-16
        num = int(code.value.split("-")[2])
        assert 1 <= num <= 16
