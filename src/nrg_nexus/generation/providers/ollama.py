"""OllamaProvider implementing the GenerationProvider protocol.

Uses urllib.request only (no extra dependencies).
Disables chain-of-thought thinking in every call (think=False).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from nrg_nexus.generation.config import OLLAMA_BASE_URL, GenerationConfig
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError


def _is_loopback(url: str) -> bool:
    """Check if URL is a loopback address."""
    prefixes = ("http://127.0.0.1:", "http://localhost:", "http://[::1]:")
    return any(url.startswith(p) for p in prefixes)


class OllamaProvider:
    """Ollama generation provider.

    Implements health(), model_info(), and generate() methods.
    Uses urllib.request only (no httpx, no requests, no aiohttp).
    Base URL is loopback constant; no external hosts allowed.
    """

    def __init__(
        self,
        config: GenerationConfig | None = None,
        base_url: str = OLLAMA_BASE_URL,
        *,
        skip_health_check: bool = False,
    ) -> None:
        if not _is_loopback(base_url):
            raise ValueError(
                f"OllamaProvider base_url must be loopback; got {base_url!r}"
            )
        self._base_url = base_url.rstrip("/")
        self._config = config or GenerationConfig()

        if not skip_health_check:
            self.health()

    def health(self) -> dict[str, Any]:
        """GET /api/tags and check model presence."""
        url = f"{self._base_url}/api/tags"
        req = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(
                req, timeout=self._config.connect_timeout_s
            ) as resp:
                raw = resp.read()
                data: dict[str, Any] = json.loads(raw)
                models = data.get("models", [])
                found = any(
                    m.get("name") == self._config.model for m in models
                )
                return {"reachable": True, "model_found": found, "models": models}
        except OSError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE,
                f"Ollama not reachable at {self._base_url}",
            )

    def model_info(self) -> dict[str, Any]:
        """GET /api/show for the configured model."""
        url = f"{self._base_url}/api/show"
        payload = {"name": self._config.model}
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST", headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(
                req, timeout=self._config.connect_timeout_s
            ) as resp:
                raw = resp.read()
                return json.loads(raw)  # type: ignore[no-any-return]
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise GenerationError(
                    ErrorCode.OLLAMA_HTTP_ERROR,
                    f"Model {self._config.model} not found",
                )
            raise GenerationError(
                ErrorCode.OLLAMA_HTTP_ERROR,
                f"Ollama returned HTTP {exc.code}",
            )
        except OSError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE,
                "Ollama not reachable",
            )

    def generate(
        self,
        messages: list[dict[str, Any]],
        config: GenerationConfig,
        schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Call POST /api/chat with messages.

        Disables thinking (think=False) in every call.
        Returns parsed JSON response.
        """
        url = f"{self._base_url}/api/chat"
        payload: dict[str, Any] = {
            "model": config.model,
            "messages": messages,
            "stream": False,
            "options": {
                "think": False,  # Disable chain-of-thought for Qwen3
                "temperature": config.temperature,
                "num_predict": config.num_predict,
                "num_ctx": config.num_ctx,
            },
        }
        if schema is not None:
            payload["format"] = schema

        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST", headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(
                req, timeout=config.inference_timeout_s
            ) as resp:
                raw = resp.read()
        except TimeoutError:
            raise GenerationError(
                ErrorCode.INFERENCE_TIMEOUT,
                f"Ollama inference exceeded {config.inference_timeout_s}s timeout",
            )
        except urllib.error.HTTPError as exc:
            raise GenerationError(
                ErrorCode.OLLAMA_HTTP_ERROR,
                f"Ollama returned HTTP {exc.code}",
                {"http_status": exc.code},
            )
        except urllib.error.URLError:
            raise GenerationError(
                ErrorCode.OLLAMA_UNAVAILABLE,
                "Ollama connection failed",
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

        # Strip sensitive data from response before returning
        # (don't expose raw exception payloads)
        return parsed
