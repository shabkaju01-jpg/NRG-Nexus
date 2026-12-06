import sqlite3
from dataclasses import dataclass
from typing import Protocol

from .embeddings.base import EmbeddingProvider
from .embeddings.cache import CacheRepository
from .exceptions import ErrorCode, IndexingError
from .models import ChildChunk
from .registry import rows
from .vector_store.base import VectorStore


class StoreFactory(Protocol):
    def __call__(self, manifest: sqlite3.Row, *, create: bool) -> VectorStore: ...


@dataclass
class Reconciliation:
    missing: int = 0
    orphaned: int = 0
    inconsistent: int = 0


class Reconciler:
    def __init__(
        self,
        connection: sqlite3.Connection,
        store: StoreFactory,
        provider: EmbeddingProvider,
        cache: CacheRepository | None,
    ) -> None:
        self.connection = connection
        self.store = store
        self.provider = provider
        self.cache = cache

    def run(self, *, repair: bool) -> Reconciliation:
        result = Reconciliation()
        manifests = rows(
            self.connection,
            """SELECT * FROM index_generations g WHERE g.rowid=(
                SELECT max(i.rowid) FROM index_generations i
                WHERE i.collection_name=g.collection_name)""",
        )
        result.inconsistent = len(
            rows(
                self.connection,
                """SELECT d.document_id FROM indexed_document_versions d
                   LEFT JOIN index_entries e ON e.generation_id=d.generation_id
                     AND e.document_id=d.document_id AND e.version_id=d.version_id
                     AND e.status='active'
                   WHERE d.status='active'
                   GROUP BY d.generation_id,d.document_id,d.version_id
                   HAVING count(e.vector_id)<>d.expected_child_count
                     OR d.actual_child_count<>d.expected_child_count""",
            )
        )
        for manifest in manifests:
            expected = {
                row["vector_id"]: row
                for row in rows(
                    self.connection,
                    """SELECT e.*,c.payload FROM index_entries e
                       JOIN index_generations g USING (generation_id)
                       JOIN child_chunks c USING (generation_id,child_chunk_id)
                       JOIN indexed_document_versions d USING
                           (generation_id,document_id,version_id)
                       WHERE e.status='active' AND d.status='active'
                       AND g.collection_name=?""",
                    (manifest["collection_name"],),
                )
            }
            try:
                store = self.store(manifest, create=False)
            except IndexingError as error:
                if error.code != ErrorCode.COLLECTION_MISSING:
                    raise
                if not expected:
                    continue
                if not repair:
                    result.missing += len(expected)
                    continue
                store = self.store(manifest, create=True)
            found = store.ids()
            missing = expected.keys() - found
            orphaned = found - expected.keys()
            result.missing += len(missing)
            result.orphaned += len(orphaned)
            if repair:
                for vector_id in sorted(missing):
                    row = expected[vector_id]
                    chunk = ChildChunk.model_validate_json(row["payload"])
                    fingerprint = manifest["model_fingerprint"]
                    vector = (
                        self.cache.get(chunk.embedding_input_sha256, fingerprint)
                        if self.cache
                        else None
                    )
                    if vector is None:
                        if self.provider.fingerprint != fingerprint:
                            raise IndexingError(ErrorCode.COLLECTION_INCOMPATIBLE)
                        vector = self.provider.embed([chunk.embedding_input_text])[0]
                    store.upsert(row["generation_id"], [(vector_id, chunk, vector)])
                store.delete(orphaned)
                if store.ids() != expected.keys():
                    raise IndexingError(ErrorCode.INDEX_INCONSISTENT)
        return result
