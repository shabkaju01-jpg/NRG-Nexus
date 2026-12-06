from collections.abc import Sequence
from typing import Protocol

from ..tokenizer import Tokenizer


class EmbeddingProvider(Protocol):
    @property
    def fingerprint(self) -> str: ...

    @property
    def tokenizer(self) -> Tokenizer: ...

    def embed(self, inputs: Sequence[str]) -> list[tuple[float, ...]]: ...
