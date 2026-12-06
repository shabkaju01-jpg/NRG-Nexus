import sqlite3
from collections.abc import Sequence

from .exceptions import ErrorCode, IndexingError
from .models import ChildChunk, ParentChunk
from .registry import rows


class IndexManager:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.db = connection

    def active_generation(self) -> sqlite3.Row | None:
        result = self.db.execute(
            """SELECT g.* FROM index_generations g JOIN indexing_meta m
               ON m.value=g.generation_id WHERE m.key='active_generation_id'"""
        ).fetchone()
        return result if isinstance(result, sqlite3.Row) else None

    def active_versions(self) -> dict[str, str]:
        return {
            row["document_id"]: row["version_id"]
            for row in rows(
                self.db,
                "SELECT document_id, version_id FROM indexed_document_versions "
                "WHERE status='active'",
            )
        }

    def start(
        self,
        generation: str,
        collection: str,
        store_path: str,
        model: str,
        config: str,
        chunking: str,
    ) -> None:
        with self.db:
            self.db.execute(
                """INSERT INTO index_generations
                   (generation_id,collection_name,store_path,model_fingerprint,
                    indexing_config_fp,chunking_config_fp,status)
                   VALUES (?,?,?,?,?,?,'staging')""",
                (generation, collection, store_path, model, config, chunking),
            )

    def stage(
        self,
        generation: str,
        parents: Sequence[ParentChunk],
        children: Sequence[ChildChunk],
    ) -> None:
        document_id = children[0].document_id
        version_id = children[0].version_id
        with self.db:
            self.db.execute(
                "INSERT INTO indexed_document_versions VALUES (?,?,?,?,0,'staging')",
                (generation, document_id, version_id, len(children)),
            )
            self.db.executemany(
                "INSERT INTO parent_chunks VALUES (?,?,?,?,?)",
                (
                    (
                        generation,
                        document_id,
                        version_id,
                        p.parent_chunk_id,
                        p.model_dump_json(),
                    )
                    for p in parents
                ),
            )
            self.db.executemany(
                "INSERT INTO child_chunks VALUES (?,?,?,?)",
                (
                    (
                        generation,
                        c.child_chunk_id,
                        c.parent_chunk_id,
                        c.model_dump_json(),
                    )
                    for c in children
                ),
            )
            self.db.executemany(
                """INSERT INTO index_entries
                   (vector_id,generation_id,child_chunk_id,document_id,version_id,status)
                   VALUES (?,?,?,?,?,'pending')""",
                (
                    (
                        f"{generation}:{c.child_chunk_id}",
                        generation,
                        c.child_chunk_id,
                        document_id,
                        version_id,
                    )
                    for c in children
                ),
            )

    def validate_document(
        self, generation: str, document_id: str, available: set[str]
    ) -> None:
        with self.db:
            entries = rows(
                self.db,
                "SELECT vector_id FROM index_entries "
                "WHERE generation_id=? AND document_id=?",
                (generation, document_id),
            )
            expected = self.db.execute(
                "SELECT expected_child_count FROM indexed_document_versions "
                "WHERE generation_id=? AND document_id=? AND status='staging'",
                (generation, document_id),
            ).fetchone()
            if (
                expected is None
                or expected[0] != len(entries)
                or any(row["vector_id"] not in available for row in entries)
            ):
                raise IndexingError(
                    ErrorCode.INDEX_INCONSISTENT, "Incomplete generation"
                )
            self.db.execute(
                "UPDATE indexed_document_versions SET actual_child_count=? "
                "WHERE generation_id=? AND document_id=?",
                (len(entries), generation, document_id),
            )

    def retire_document(self, document_id: str) -> int:
        self.db.execute(
            "UPDATE indexed_document_versions SET status='retired' "
            "WHERE document_id=? AND status='active'",
            (document_id,),
        )
        return self.db.execute(
            "UPDATE index_entries SET status='retired' "
            "WHERE document_id=? AND status='active'",
            (document_id,),
        ).rowcount

    def publish(self, generation: str, documents: list[str], *, rebuild: bool) -> int:
        with self.db:
            if rebuild:
                documents_to_retire = list(self.active_versions())
            else:
                documents_to_retire = documents
            retired = sum(
                self.retire_document(document) for document in documents_to_retire
            )
            for document in documents:
                updated = self.db.execute(
                    """UPDATE indexed_document_versions SET status='active'
                       WHERE generation_id=? AND document_id=? AND status='staging'
                       AND expected_child_count=actual_child_count""",
                    (generation, document),
                ).rowcount
                if updated != 1:
                    raise IndexingError(ErrorCode.INDEX_INCONSISTENT)
                self.db.execute(
                    """UPDATE index_entries SET status='active'
                       WHERE generation_id=? AND document_id=? AND status='pending'""",
                    (generation, document),
                )
            self.db.execute(
                """UPDATE index_generations SET status='active',
                   activated_at=CURRENT_TIMESTAMP
                   WHERE generation_id=?""",
                (generation,),
            )
            self.db.execute(
                """INSERT INTO indexing_meta VALUES ('active_generation_id',?)
                   ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
                (generation,),
            )
            self.db.execute(
                """UPDATE index_generations SET status='retired'
                   WHERE generation_id<>? AND status='active' AND NOT EXISTS (
                       SELECT 1 FROM indexed_document_versions d
                       WHERE d.generation_id=index_generations.generation_id
                       AND d.status='active')""",
                (generation,),
            )
        return retired

    def fail(self, generation: str, document: str) -> None:
        with self.db:
            self.db.execute(
                """UPDATE indexed_document_versions SET status='failed'
                   WHERE generation_id=? AND document_id=? AND status='staging'""",
                (generation, document),
            )
            self.db.execute(
                """UPDATE index_entries SET status='retired'
                   WHERE generation_id=? AND document_id=? AND status='pending'""",
                (generation, document),
            )

    def recover_staging(self) -> None:
        with self.db:
            self.db.execute(
                "UPDATE indexed_document_versions SET status='failed' "
                "WHERE status='staging'"
            )
            self.db.execute(
                "UPDATE index_entries SET status='retired' WHERE status='pending'"
            )
            self.db.execute(
                "UPDATE index_generations SET status='failed' WHERE status='staging'"
            )
