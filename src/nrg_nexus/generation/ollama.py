"""Ollama provider — loopback HTTP client using urllib.request only.

Uses NO extra dependencies (no httpx, requests, or aiohttp).
Base URL is the IPv4 loopback constant; any other value raises ValueError.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .config import OLLAMA_BASE_URL, GenerationConfig
from .exceptions import ErrorCode, GenerationError

# Allowed loopback prefixes (security: no configurable base URL, FR-05-012)
_LOOPBACK_PREFIXES = (
    "http://127.0.0.1:",
    "http://localhost:",
    "http://[::1]:",
)


def _is_loopback(url: str) -> bool:
    return any(url.startswith(p) for p in _LOOPBACK_PREFIXES)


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
        if not _is_loopback(base_url):
            raise ValueError(
                f"OllamaProvider base_url must be a loopback address;"
                f" got {base_url!r}. "
                "ERR-GEN-016: provider config invalid."
            )
        self._base_url = base_url.rstrip("/")
        self._config = config or GenerationConfig()

        if not skip_health_check:
            self._check_reachability()

    def _check_reachability(self) -> None:
        """Verify Ollama is reachable within connect_timeout_s (FR-05-003)."""
        url = f"{self._base_url}/api/tags"
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self._config.connect_timeout_s):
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
            "options": {
                "num_ctx": self._config.num_ctx,
                "num_predict": self._config.num_predict,
                "temperature": self._config.temperature,
                "think": self._config.think,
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
            with urllib.request.urlopen(
                req, timeout=self._config.inference_timeout_s
            ) as resp:
                raw = resp.read()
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

        try:
            parsed: dict[str, Any] = json.loads(raw)
        except json.JSONDecodeError:
            raise GenerationError(
                ErrorCode.RESPONSE_PARSE_ERROR,
                "Ollama response body is not valid JSON",
            )

        return parsed
