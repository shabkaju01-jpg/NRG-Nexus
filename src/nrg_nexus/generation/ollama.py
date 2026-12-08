"""Ollama provider — loopback HTTP client using urllib.request only.

Uses NO extra dependencies (no httpx, requests, or aiohttp).
Base URL is the IPv4 loopback constant; any other value raises ValueError.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from threading import BoundedSemaphore
from typing import Any

from .config import OLLAMA_BASE_URL, GenerationConfig
from .exceptions import ErrorCode, GenerationError

_INFERENCE_SLOT = BoundedSemaphore(1)
_MAX_RESPONSE_BYTES = 64 * 1024
_ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": ["string", "null"]},
        "citations": {"type": "array", "items": {"type": "integer"}},
    },
    "required": ["answer", "citations"],
    "additionalProperties": False,
}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


class OllamaProvider:
    """Loopback Ollama HTTP client.

    Sends requests exclusively to http://127.0.0.1:11434.
    Any attempt to pass a non-loopback base_url raises ValueError (AC-05-002,
    ERR-GEN-016).

    Verifies Ollama reachability in __init__ (FR-05-003). Raises
    GenerationError(ERR-GEN-001) if not reachable within 5 seconds.
    """

    def __init__(
        self,
        config: GenerationConfig | None = None,
        base_url: str = OLLAMA_BASE_URL,
        *,
        skip_health_check: bool = False,
    ) -> None:
        """Args:
        config: GenerationConfig; defaults to GenerationConfig().
        base_url: Must be a loopback URL; raises ValueError otherwise.
        skip_health_check: If True, skip the __init__ reachability check
            (for unit tests that want to avoid the network call).
        """
        if base_url != OLLAMA_BASE_URL:
            raise ValueError(
                "OllamaProvider base_url must be a loopback address;"
                "ERR-GEN-016: provider config invalid."
            )
        self._base_url = OLLAMA_BASE_URL
        self._config = config or GenerationConfig()
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect()
        )

        if not skip_health_check:
            self._check_reachability()
            self._verify_tokenizer()

    def _verify_tokenizer(self) -> None:
        try:
            metadata = self.model_info()["model_info"]
            if (
                metadata["general.architecture"] != "qwen3"
                or metadata["tokenizer.ggml.model"] != "gpt2"
                or metadata["tokenizer.ggml.pre"] != "qwen2"
                or metadata["qwen3.context_length"] < self._config.num_ctx
            ):
                raise ValueError("Unexpected model metadata")
        except (GenerationError, ValueError, TypeError, KeyError):
            raise GenerationError(
                ErrorCode.PROVIDER_CONFIG_INVALID,
                "Qwen3 token accounting could not be verified",
            ) from None

    def model_info(self) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{OLLAMA_BASE_URL}/api/show",
            data=json.dumps({"model": self._config.model}).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with self._opener.open(
                request, timeout=self._config.connect_timeout_s
            ) as response:
                body = response.read(1024 * 1024 + 1)
            if len(body) > 1024 * 1024:
                raise ValueError("Oversized model metadata")
            info: dict[str, Any] = json.loads(body)
            if not isinstance(info, dict):
                raise ValueError("Unexpected model metadata")
            return info
        except urllib.error.HTTPError as exc:
            raise GenerationError(
                ErrorCode.OLLAMA_HTTP_ERROR, f"Ollama returned HTTP {exc.code}"
            ) from None
        except OSError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE, "Ollama unavailable"
            ) from None
        except (ValueError, RecursionError):
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR, "Invalid Ollama model metadata"
            ) from None

    def health(self) -> dict[str, Any]:
        request = urllib.request.Request(f"{OLLAMA_BASE_URL}/api/tags")
        try:
            with self._opener.open(
                request, timeout=self._config.connect_timeout_s
            ) as response:
                body = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(body) > _MAX_RESPONSE_BYTES:
                raise ValueError("Oversized Ollama tags response")
            models = json.loads(body)["models"]
            found = any(model.get("name") == self._config.model for model in models)
        except OSError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE, "Ollama unavailable"
            ) from None
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR, "Invalid Ollama tags response"
            ) from None
        return {"reachable": True, "model_found": found, "models": models}

    def _check_reachability(self) -> None:
        """Verify Ollama is reachable within connect_timeout_s (FR-05-003)."""
        url = f"{self._base_url}/api/tags"
        req = urllib.request.Request(url, method="GET")
        try:
            with self._opener.open(req, timeout=self._config.connect_timeout_s):
                pass
        except OSError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE,
                f"Ollama not reachable at {self._base_url} within "
                f"{self._config.connect_timeout_s}s",
            )

    def generate(self, prompt: str) -> dict[str, Any]:
        """Call POST /api/generate and return parsed JSON response.

        Args:
            prompt: Full prompt string built by PromptBuilder.

        Returns:
            Parsed JSON dict from Ollama response.

        Raises:
            GenerationError: ERR-GEN-001 (connect refused), ERR-GEN-002
                (HTTP error), ERR-GEN-003 (invalid JSON), ERR-GEN-004 (timeout).
        """
        url = f"{self._base_url}/api/generate"
        payload: dict[str, Any] = {
            "model": self._config.model,
            "prompt": prompt,
            "stream": False,
            "raw": True,
            "think": self._config.think,
            "format": _ANSWER_SCHEMA,
            "options": {
                "num_ctx": self._config.num_ctx,
                "num_predict": self._config.num_predict,
                "temperature": self._config.temperature,
            },
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with _INFERENCE_SLOT:
                with self._opener.open(
                    req, timeout=self._config.inference_timeout_s
                ) as resp:
                    if resp.status != 200:
                        raise GenerationError(
                            ErrorCode.OLLAMA_HTTP_ERROR,
                            f"Ollama returned HTTP {resp.status}",
                        )
                    raw = resp.read(_MAX_RESPONSE_BYTES + 1)
        except TimeoutError:
            raise GenerationError(
                ErrorCode.INFERENCE_TIMEOUT,
                f"Ollama inference exceeded"
                f" {self._config.inference_timeout_s}s timeout",
            )
        except urllib.error.HTTPError as exc:
            raise GenerationError(
                ErrorCode.OLLAMA_HTTP_ERROR,
                f"Ollama returned HTTP {exc.code}",
                {"http_status": exc.code},
            )
        except urllib.error.URLError as exc:
            # URLError wraps socket errors and connection refused
            reason = type(exc.reason).__name__ if exc.reason else "URLError"
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE,
                f"Ollama connection failed: {reason}",
            )
        except OSError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE,
                "Ollama connection failed",
            )

        if len(raw) > _MAX_RESPONSE_BYTES:
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR, "Ollama response too large"
            )
        try:
            parsed: dict[str, Any] = json.loads(raw)
        except (ValueError, RecursionError):
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR,
                "Ollama response body is not valid JSON",
            )

        if (
            not isinstance(parsed, dict)
            or parsed.get("done") is not True
            or parsed.get("done_reason") != "stop"
            or not isinstance(parsed.get("response"), str)
            or parsed.get("thinking") not in (None, "")
            or type(parsed.get("eval_count")) is not int
            or not 0 <= parsed["eval_count"] <= self._config.num_predict
        ):
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR,
                "Invalid or incomplete Ollama completion",
            )
        return parsed
