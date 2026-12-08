"""Integration tests for OllamaProvider with mocked HTTP — error code paths."""

from __future__ import annotations

import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.ollama import OllamaProvider


def _mock_response(body: bytes):
    resp = MagicMock()
    resp.read.return_value = body
    resp.status = 200
    resp.__enter__ = MagicMock(return_value=resp)
    resp.__exit__ = MagicMock(return_value=False)
    return resp


def _tags_body():
    return json.dumps(
        {
            "models": [{"name": "qwen3:4b"}],
            "model_info": {
                "general.architecture": "qwen3",
                "tokenizer.ggml.model": "gpt2",
                "tokenizer.ggml.pre": "qwen2",
                "qwen3.context_length": 262144,
            },
        }
    ).encode()


def test_err_gen_001_connection_refused():
    """ERR-GEN-001 on connection refused."""
    with patch("urllib.request.OpenerDirector.open", side_effect=OSError("refused")):
        with pytest.raises(GenerationError) as exc_info:
            OllamaProvider()
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


def test_err_gen_002_http_error():
    """ERR-GEN-002 on HTTP error status."""
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(_tags_body())
    ):
        provider = OllamaProvider()

    exc = urllib.error.HTTPError(
        url=None, code=503, msg="Service Unavailable", hdrs=None, fp=None
    )  # type: ignore
    with patch("urllib.request.OpenerDirector.open", side_effect=exc):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test prompt")
    assert exc_info.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value


def test_err_gen_003_invalid_json():
    """ERR-GEN-003 on invalid JSON response body."""
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(_tags_body())
    ):
        provider = OllamaProvider()

    not_json = b"not valid json"
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(not_json)
    ):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test prompt")
    assert exc_info.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


def test_err_gen_004_timeout():
    """ERR-GEN-004 on inference timeout."""
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(_tags_body())
    ):
        provider = OllamaProvider()

    with patch("urllib.request.OpenerDirector.open", side_effect=TimeoutError()):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test prompt")
    assert exc_info.value.code == ErrorCode.INFERENCE_TIMEOUT.value


def test_err_gen_016_non_loopback():
    """ERR-GEN-016 on non-loopback base_url."""
    with pytest.raises(ValueError, match="loopback"):
        OllamaProvider(base_url="http://10.0.0.1:11434", skip_health_check=True)
