"""Integration tests for OllamaProvider timeout handling."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.ollama import OllamaProvider


def test_inference_timeout_raises_err_gen_004():
    """ERR-GEN-004 raised when inference times out."""
    provider = OllamaProvider(skip_health_check=True)
    with patch(
        "urllib.request.OpenerDirector.open", side_effect=TimeoutError("timed out")
    ):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test prompt")
    assert exc_info.value.code == ErrorCode.INFERENCE_TIMEOUT.value


def test_connect_timeout_raises_err_gen_001():
    """ERR-GEN-001 raised when connection refused (connect timeout)."""
    with patch(
        "urllib.request.OpenerDirector.open", side_effect=OSError("connection refused")
    ):
        with pytest.raises(GenerationError) as exc_info:
            OllamaProvider()
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value
