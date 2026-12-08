"""Abstract GenerationProvider protocol."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class GenerationProvider(Protocol):
    """Protocol for generation providers."""

    def health(self) -> dict[str, Any]: ...

    def model_info(self) -> dict[str, Any]: ...

    def generate(self, prompt: str) -> dict[str, Any]: ...
