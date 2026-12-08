"""Tests for OllamaProvider — AC-05-001..006."""

from __future__ import annotations

import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest

from nrg_nexus.generation.config import OLLAMA_BASE_URL
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.ollama import OllamaProvider


def _make_http_response(body: bytes, status: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.read.return_value = body
    resp.status = status
    resp.__enter__ = MagicMock(return_value=resp)
    resp.__exit__ = MagicMock(return_value=False)
    return resp


def _valid_tags_response() -> bytes:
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


def _make_provider_with_mocked_health(urlopen_mock: MagicMock) -> OllamaProvider:
    urlopen_mock.return_value = _make_http_response(_valid_tags_response())
    return OllamaProvider()


def test_non_loopback_url_raises_value_error():
    """AC-05-002: non-loopback base_url raises ValueError (ERR-GEN-016)."""
    with pytest.raises(ValueError, match="loopback"):
        OllamaProvider(base_url="http://example.com:11434", skip_health_check=True)


def test_loopback_url_accepted():
    """Loopback URL is accepted without ValueError."""
    provider = OllamaProvider(base_url=OLLAMA_BASE_URL, skip_health_check=True)
    assert provider._base_url == "http://127.0.0.1:11434"


def test_init_with_ollama_unavailable():
    """AC-05-001: __init__ with Ollama not reachable raises ERR-GEN-001."""
    with patch("urllib.request.OpenerDirector.open", side_effect=OSError("refused")):
        with pytest.raises(GenerationError) as exc_info:
            OllamaProvider()
    assert exc_info.value.code == ErrorCode.OLLAMA_UNAVAILABLE.value


def test_generate_includes_required_params():
    """AC-05-003: generate() request includes model, num_ctx, num_predict,
    temperature, think, stream=False."""
    with patch("urllib.request.OpenerDirector.open") as mock_urlopen:
        mock_urlopen.return_value = _make_http_response(_valid_tags_response())
        provider = OllamaProvider()

        # Set up generate response
        gen_resp_body = {
            "response": '{"answer": "test", "citations": [1]}',
            "eval_count": 10,
            "done": True,
            "done_reason": "stop",
        }
        gen_resp = json.dumps(gen_resp_body).encode()
        mock_urlopen.return_value = _make_http_response(gen_resp)

        # Capture the request body
        captured_body: list[bytes] = []
        original_urlopen = __builtins__  # noqa

        def capture_urlopen(req, timeout=None):
            captured_body.append(req.data)
            return _make_http_response(gen_resp)

        with patch("urllib.request.OpenerDirector.open", side_effect=capture_urlopen):
            provider.generate("test prompt")

        body = json.loads(captured_body[0])
        assert body["model"] == "qwen3:4b"
        assert body["stream"] is False
        opts = body["options"]
        assert opts["num_ctx"] == 4096
        assert opts["num_predict"] == 512
        assert opts["temperature"] == 0.0
        assert body["think"] is False
        assert "think" not in opts


def test_generate_http_503_raises_err_gen_002():
    """AC-05-004: HTTP 503 raises ERR-GEN-002."""
    with patch("urllib.request.OpenerDirector.open") as mock_urlopen:
        mock_urlopen.return_value = _make_http_response(_valid_tags_response())
        provider = OllamaProvider()

        exc = urllib.error.HTTPError(
            url=None, code=503, msg="Service Unavailable", hdrs=None, fp=None
        )  # type: ignore[arg-type]
        mock_urlopen.side_effect = exc
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value


def test_generate_invalid_json_raises_err_gen_003():
    """AC-05-005: response body 'not json' raises ERR-GEN-003."""
    with patch("urllib.request.OpenerDirector.open") as mock_urlopen:
        mock_urlopen.return_value = _make_http_response(_valid_tags_response())
        provider = OllamaProvider()

        mock_urlopen.return_value = _make_http_response(b"not json")
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.RESPONSE_PARSE_ERROR.value


def test_generate_timeout_raises_err_gen_004():
    """AC-05-006: timeout raises ERR-GEN-004."""
    with patch("urllib.request.OpenerDirector.open") as mock_urlopen:
        mock_urlopen.return_value = _make_http_response(_valid_tags_response())
        provider = OllamaProvider()

        mock_urlopen.side_effect = TimeoutError()
        with pytest.raises(GenerationError) as exc_info:
            provider.generate("test")
    assert exc_info.value.code == ErrorCode.INFERENCE_TIMEOUT.value


def test_base_url_stored():
    """OllamaProvider stores the loopback base_url."""
    provider = OllamaProvider(skip_health_check=True)
    assert provider._base_url == "http://127.0.0.1:11434"
