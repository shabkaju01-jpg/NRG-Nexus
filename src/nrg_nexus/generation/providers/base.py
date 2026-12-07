"""Abstract GenerationProvider protocol."""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from nrg_nexus.generation.config import GenerationConfig


@runtime_checkable
class GenerationProvider(Protocol):
    """Protocol for generation providers."""

    def health(self) -> dict[str, Any]: ...

    def model_info(self) -> dict[str, Any]: ...

    def generate(
        self,
        messages: list[dict[str, Any]],
        config: GenerationConfig,
        schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...
