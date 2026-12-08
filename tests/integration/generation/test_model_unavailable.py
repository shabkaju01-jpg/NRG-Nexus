"""Integration test for OllamaProvider when model not found."""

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


def test_model_not_found_in_model_info():
    """ERR-GEN-002 raised when /api/show returns 404 (model not found)."""
    tags_body = json.dumps({"models": []}).encode()
    with patch(
        "urllib.request.OpenerDirector.open", return_value=_mock_response(tags_body)
    ):
        provider = OllamaProvider(skip_health_check=True)

    exc = urllib.error.HTTPError(
        url=None, code=404, msg="Not Found", hdrs=None, fp=None
    )  # type: ignore
    with patch("urllib.request.OpenerDirector.open", side_effect=exc):
        with pytest.raises(GenerationError) as exc_info:
            provider.model_info()
    assert exc_info.value.code == ErrorCode.OLLAMA_HTTP_ERROR.value
