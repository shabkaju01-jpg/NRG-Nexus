from collections.abc import Sequence
from typing import Protocol

from ..models import ChildChunk

VectorWrite = tuple[str, ChildChunk, tuple[float, ...]]


class VectorStore(Protocol):
    def ids(self) -> set[str]: ...

    def upsert(self, generation: str, records: Sequence[VectorWrite]) -> None: ...

    def delete(self, ids: set[str]) -> None: ...
