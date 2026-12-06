from collections.abc import Sequence
from pathlib import Path

import chromadb
from chromadb.api.types import Metadata
from chromadb.config import Settings
from chromadb.errors import NotFoundError

from ..config import DIMENSION, MODEL_NAME
from ..exceptions import ErrorCode, IndexingError
from ..models import ChildChunk
from .base import VectorWrite

_BATCH = 100
type ScalarMetadata = dict[str, str | int | float | bool]


def metadata(
    chunk: ChildChunk, generation: str, fingerprint: str, config_fingerprint: str
) -> Metadata:
    result: ScalarMetadata = {
        "document_id": chunk.document_id,
        "version_id": chunk.version_id,
        "parent_chunk_id": chunk.parent_chunk_id,
        "source_id": chunk.source_id,
        "source_type": str(chunk.source_type),
        "is_synthetic": chunk.is_synthetic,
        "model_fingerprint": fingerprint,
        "index_generation_id": generation,
        "chunking_config_fingerprint": chunk.chunking_config_fingerprint,
        "indexing_config_fingerprint": config_fingerprint,
        "sequence": chunk.sequence_number,
    }
    if chunk.page_numbers:
        result["page_first"] = chunk.page_numbers[0]
    return result


class ChromaVectorStore:
    def __init__(
        self,
        path: Path,
        collection: str,
        fingerprint: str,
        chunking_fingerprint: str,
        config_fingerprint: str,
        *,
        create: bool,
    ) -> None:
        self.fingerprint = fingerprint
        self.config_fingerprint = config_fingerprint
        expected: ScalarMetadata = {
            "index_schema_version": "1",
            "model_name": MODEL_NAME,
            "model_fingerprint": fingerprint,
            "dimension": DIMENSION,
            "distance_metric": "cosine",
            "chunking_config_fp": chunking_fingerprint,
            "indexing_config_fp": config_fingerprint,
        }
        try:
            client = chromadb.PersistentClient(
                path=str(path), settings=Settings(anonymized_telemetry=False)
            )
            if create:
                self.collection = client.get_or_create_collection(
                    name=collection,
                    metadata=expected,
                    configuration={"hnsw": {"space": "cosine"}},
                    embedding_function=None,
                )
            else:
                self.collection = client.get_collection(
                    name=collection, embedding_function=None
                )
            actual = self.collection.metadata or {}
            space = self.collection.configuration.get("hnsw") or {}
            if any(actual.get(key) != val for key, val in expected.items()) or (
                space.get("space") != "cosine"
            ):
                raise IndexingError(ErrorCode.COLLECTION_INCOMPATIBLE)
        except IndexingError:
            raise
        except NotFoundError as error:
            raise IndexingError(ErrorCode.COLLECTION_MISSING) from error
        except Exception as error:
            raise IndexingError(ErrorCode.INDEX_INCONSISTENT, "Open Chroma") from error

    def ids(self) -> set[str]:
        try:
            result: set[str] = set()
            offset = 0
            while True:
                ids = self.collection.get(limit=_BATCH, offset=offset, include=[])[
                    "ids"
                ]
                result.update(ids)
                if len(ids) < _BATCH:
                    return result
                offset += len(ids)
        except Exception as error:
            raise IndexingError(ErrorCode.INDEX_INCONSISTENT, "Read Chroma") from error

    def upsert(self, generation: str, records: Sequence[VectorWrite]) -> None:
        try:
            for start in range(0, len(records), _BATCH):
                batch = records[start : start + _BATCH]
                ids = [vector_id for vector_id, _, _ in batch]
                metadatas: list[Metadata] = [
                    metadata(
                        chunk, generation, self.fingerprint, self.config_fingerprint
                    )
                    for _, chunk, _ in batch
                ]
                embeddings: list[Sequence[float] | Sequence[int]] = [
                    list(vector) for _, _, vector in batch
                ]
                self.collection.upsert(
                    ids=ids,
                    embeddings=embeddings,
                    documents=[chunk.text for _, chunk, _ in batch],
                    metadatas=metadatas,
                )
                actual = self.collection.get(ids=ids, include=[])["ids"]
                if set(actual) != set(ids):
                    raise IndexingError(ErrorCode.INDEX_INCONSISTENT, "Partial upsert")
        except IndexingError:
            raise
        except Exception as error:
            raise IndexingError(ErrorCode.INDEX_INCONSISTENT, "Write Chroma") from error

    def delete(self, ids: set[str]) -> None:
        ordered = sorted(ids)
        try:
            for start in range(0, len(ordered), _BATCH):
                self.collection.delete(ids=ordered[start : start + _BATCH])
        except Exception as error:
            raise IndexingError(
                ErrorCode.INDEX_INCONSISTENT, "Retire Chroma"
            ) from error
