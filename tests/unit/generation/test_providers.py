"""Tests for providers/ollama.py — coverage for the providers subpackage."""

from __future__ import annotations

import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.providers.ollama import OllamaProvider


def _mock_response(body: bytes):
    resp = MagicMock()
    resp.read.return_value = body
    resp.status = 200
    resp.__enter__ = MagicMock(return_value=resp)
    resp.__exit__ = MagicMock(return_value=False)
    return resp


def _tags_body(model: str = "qwen3:4b") -> bytes:
    return json.dumps({"models": [{"name": model}]}).encode()


def test_provider_loopback_accepted():
    """Loopback URL is accepted."""
    provider = OllamaProvider(skip_health_check=True)
    assert "127.0.0.1" in provider._base_url


def test_provider_non_loopback_rejected():
    """Non-loopback URL raises ValueError."""
    with pytest.raises(ValueError):
        OllamaProvider(base_url="http://10.0.0.1:11434", skip_health_check=True)


def test_provider_health_check_ok():
    """health() returns dict with reachable=True when Ollama available."""
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(_tags_body())
    ):
        provider = OllamaProvider(skip_health_check=True)
        result = provider.health()
    assert result["reachable"] is True
    assert result["model_found"] is True


def test_provider_health_check_model_not_found():
    """health() returns model_found=False when model absent from tags."""
    with patch(
        "urllib.request.OpenerDirector.open",
        return_value=_mock_response(_tags_body("other:model")),
    ):
        provider = OllamaProvider(skip_health_check=True)
        result = provider.health()
    assert result["reachable"] is True
    assert result["model_found"] is False


def test_provider_health_unavailable():
    """health() raises ERR-GEN-001 when Ollama not reachable."""
    provider = OllamaProvider(skip_health_check=True)
    with patch("urllib.request.OpenerDirector.open", side_effect=OSError()):
        with pytest.raises(GenerationError) as exc_info:
            provider.health()
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


def test_provider_model_info_ok():
    """model_info() returns parsed dict on success."""
    info_body = json.dumps({"modelfile": "FROM qwen3:4b", "parameters": {}}).encode()
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(info_body)
    ):
        provider = OllamaProvider(skip_health_check=True)
        result = provider.model_info()
    assert "modelfile" in result


def test_provider_model_info_404():
    """model_info() raises ERR-GEN-002 on 404."""
    exc = urllib.error.HTTPError(
        url=None, code=404, msg="Not Found", hdrs=None, fp=None
    )  # type: ignore
    with patch("urllib.request.OpenerDirector.open", side_effect=exc):
        provider = OllamaProvider(skip_health_check=True)
        with pytest.raises(GenerationError) as exc_info:
            provider.model_info()
    assert exc_info.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value


def test_provider_generate_timeout():
    """generate() raises ERR-GEN-004 on timeout."""
    provider = OllamaProvider(skip_health_check=True)
    with patch("urllib.request.OpenerDirector.open", side_effect=TimeoutError()):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.INFERENCE_TIMEOUT.value


def test_provider_generate_http_error():
    """generate() raises ERR-GEN-002 on HTTP error."""
    provider = OllamaProvider(skip_health_check=True)
    exc = urllib.error.HTTPError(url=None, code=503, msg="SU", hdrs=None, fp=None)  # type: ignore
    with patch("urllib.request.OpenerDirector.open", side_effect=exc):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value


def test_provider_generate_invalid_json():
    """generate() raises ERR-GEN-003 on invalid JSON response."""
    provider = OllamaProvider(skip_health_check=True)
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(b"bad json")
    ):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


def test_provider_generate_urlerror():
    """generate() raises ERR-GEN-001 on URLError."""
    import urllib.error

    provider = OllamaProvider(skip_health_check=True)
    err = urllib.error.URLError("connection refused")
    with patch("urllib.request.OpenerDirector.open", side_effect=err):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


def test_provider_generate_oserror():
    """generate() raises ERR-GEN-001 on generic OSError."""
    provider = OllamaProvider(skip_health_check=True)
    with patch("urllib.request.OpenerDirector.open", side_effect=OSError("fail")):
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


def test_provider_generate_valid():
    """generate() returns parsed dict on success."""
    chat_resp = json.dumps(
        {
            "response": '{"answer": "test", "citations": []}',
            "done": True,
            "done_reason": "stop",
            "eval_count": 5,
        }
    ).encode()
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(chat_resp)
    ):
        provider = OllamaProvider(skip_health_check=True)
        result = provider.generate("test")
    assert "response" in result


def test_provider_model_info_oserror():
    """model_info() raises ERR-GEN-001 on OSError."""
    provider = OllamaProvider(skip_health_check=True)
    with patch("urllib.request.OpenerDirector.open", side_effect=OSError()):
        with pytest.raises(GenerationError) as exc_info:
            provider.model_info()
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


def test_provider_model_info_http_non_404():
    """model_info() raises ERR-GEN-002 on non-404 HTTP error."""
    provider = OllamaProvider(skip_health_check=True)
    exc = urllib.error.HTTPError(
        url=None, code=500, msg="Server Error", hdrs=None, fp=None
    )  # type: ignore
    with patch("urllib.request.OpenerDirector.open", side_effect=exc):
        with pytest.raises(GenerationError) as exc_info:
            provider.model_info()
    assert exc_info.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value


def test_base_provider_protocol():
    """GenerationProvider protocol is importable and functional."""
    from nrg_nexus.generation.providers.base import GenerationProvider

    # Protocol check — just verify it's importable and is a Protocol
    assert hasattr(GenerationProvider, "health")
    assert hasattr(GenerationProvider, "model_info")
    assert hasattr(GenerationProvider, "generate")
