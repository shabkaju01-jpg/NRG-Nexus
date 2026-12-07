"""Incremental sync from indexing registry to sparse SQLite index."""
import sqlite3
import uuid
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from nrg_nexus.indexing.models import ChildChunk

from ..exceptions import ErrorCode, RetrievalError
from ..registry_adapter import IndexingRegistryReader, IngestionRegistryReader
from .registry import SparseStore
from .tokenizer import BM25Tokenizer

_SYNC_GEN_KEY = "last_sync_generation_id"


class SparseSyncService:
    def __init__(
        self,
        sparse_store: SparseStore,
        indexing_registry: IndexingRegistryReader,
        ingestion_registry: IngestionRegistryReader,
        tokenizer: BM25Tokenizer,
    ) -> None:
        self._sparse = sparse_store
        self._indexing = indexing_registry
        self._ingestion = ingestion_registry
        self._tokenizer = tokenizer

    def sync(self) -> dict[str, Any]:
        run_id = str(uuid.uuid4())
        started_at = datetime.now(UTC).isoformat()

        gen = self._indexing.get_active_generation()
        if gen is None:
            return {
                "documents_added": 0,
                "documents_removed": 0,
                "generation_id": "",
                "status": "failed",
            }

        generation_id = gen["generation_id"]

        try:
            with self._sparse.connect(write=True) as conn:
                conn.execute(
                    "INSERT INTO sparse_sync_runs"
                    " (run_id, started_at, generation_id, documents_added,"
                    " documents_removed, status)"
                    " VALUES (?, ?, ?, 0, 0, 'running')",
                    (run_id, started_at, generation_id),
                )
                conn.commit()

            active_chunks = self._indexing.get_active_chunks_for_sync(
                generation_id
            )

            stale_doc_ids: set[str] = set()
            indexed_versions = self._indexing.get_active_document_versions(
                generation_id
            )
            for doc_id, indexed_ver in indexed_versions.items():
                current = self._ingestion.get_current_version(doc_id)
                if current is not None and current["version_id"] != indexed_ver:
                    stale_doc_ids.add(doc_id)

            active_chunk_ids = {
                c["child_chunk_id"]
                for c in active_chunks
                if c["document_id"] not in stale_doc_ids
            }

            with self._sparse.connect(write=True) as conn:
                conn.execute("BEGIN IMMEDIATE")

                existing_rows = conn.execute(
                    "SELECT sparse_doc_id, child_chunk_id FROM sparse_documents"
                ).fetchall()
                existing_ids = {
                    r["child_chunk_id"]: r["sparse_doc_id"] for r in existing_rows
                }

                to_remove = [
                    (cid, sparse_id)
                    for cid, sparse_id in existing_ids.items()
                    if cid not in active_chunk_ids
                ]

                to_add_chunks = [
                    c
                    for c in active_chunks
                    if c["child_chunk_id"] not in existing_ids
                    and c["document_id"] not in stale_doc_ids
                ]

                if not to_remove and not to_add_chunks:
                    conn.execute("ROLLBACK")
                    with self._sparse.connect(write=True) as conn2:
                        # Check whether the existing rows already carry the
                        # correct generation_id.  This covers two cases:
                        #   (a) last_sync_generation_id != generation_id  (meta stale)
                        #   (b) last_sync_generation_id == generation_id but row-level
                        #       generation_id still points to the previous generation
                        #       (can happen when a rebuild was run after the last sync).
                        stale_rows = conn2.execute(
                            "SELECT COUNT(*) AS cnt FROM sparse_documents"
                            " WHERE generation_id != ?",
                            (generation_id,),
                        ).fetchone()
                        stale_row_count = int(stale_rows["cnt"]) if stale_rows else 0

                        last_row = conn2.execute(
                            "SELECT value FROM sparse_meta"
                            " WHERE key = 'last_sync_generation_id'"
                        ).fetchone()
                        completed_at = datetime.now(UTC).isoformat()

                        if (
                            stale_row_count == 0
                            and last_row
                            and last_row["value"] == generation_id
                        ):
                            # Truly up to date — no changes needed.
                            conn2.execute(
                                "UPDATE sparse_sync_runs"
                                " SET completed_at=?, status='completed',"
                                " documents_added=0, documents_removed=0"
                                " WHERE run_id=?",
                                (completed_at, run_id),
                            )
                            conn2.commit()
                            return {
                                "documents_added": 0,
                                "documents_removed": 0,
                                "documents_updated": 0,
                                "generation_id": generation_id,
                                "status": "completed",
                            }
                        # Chunk IDs are unchanged but generation_id on rows is stale
                        # (or meta key is stale).  Update both atomically.
                        unchanged_chunk_ids = list(existing_ids.keys())
                        docs_updated = 0
                        if unchanged_chunk_ids:
                            ph = ",".join("?" * len(unchanged_chunk_ids))
                            conn2.execute(
                                f"UPDATE sparse_documents SET generation_id = ?"
                                f" WHERE child_chunk_id IN ({ph})",
                                [generation_id, *unchanged_chunk_ids],
                            )
                            docs_updated = len(unchanged_chunk_ids)
                        conn2.execute(
                            "UPDATE sparse_meta SET value=?"
                            " WHERE key='last_sync_generation_id'",
                            (generation_id,),
                        )
                        conn2.execute(
                            "UPDATE sparse_sync_runs"
                            " SET completed_at=?, status='completed',"
                            " documents_added=0, documents_removed=0"
                            " WHERE run_id=?",
                            (completed_at, run_id),
                        )
                        conn2.commit()
                    return {
                        "documents_added": 0,
                        "documents_removed": 0,
                        "documents_updated": docs_updated,
                        "generation_id": generation_id,
                        "status": "completed",
                    }

                docs_removed = 0
                for _cid, sparse_doc_id in to_remove:
                    self._remove_document(conn, sparse_doc_id)
                    docs_removed += 1

                docs_added = 0
                now_iso = datetime.now(UTC).isoformat()
                for chunk_row in to_add_chunks:
                    child = ChildChunk.model_validate_json(chunk_row["payload"])
                    tokens = self._tokenizer.tokenize(child.text)
                    token_count = len(tokens) if tokens else 1

                    conn.execute(
                        "INSERT INTO sparse_documents"
                        " (child_chunk_id, document_id, version_id,"
                        " generation_id, token_count, indexed_at)"
                        " VALUES (?, ?, ?, ?, ?, ?)",
                        (
                            child.child_chunk_id,
                            child.document_id,
                            child.version_id,
                            generation_id,
                            token_count,
                            now_iso,
                        ),
                    )
                    sparse_doc_id = conn.execute(
                        "SELECT last_insert_rowid()"
                    ).fetchone()[0]

                    term_counts = Counter(tokens)
                    for term, freq in term_counts.items():
                        conn.execute(
                            "INSERT OR IGNORE INTO sparse_terms"
                            " (term, doc_freq) VALUES (?, 0)",
                            (term,),
                        )
                        conn.execute(
                            "UPDATE sparse_terms SET doc_freq = doc_freq + 1"
                            " WHERE term = ?",
                            (term,),
                        )
                        term_id = conn.execute(
                            "SELECT term_id FROM sparse_terms WHERE term = ?",
                            (term,),
                        ).fetchone()[0]
                        conn.execute(
                            "INSERT INTO sparse_postings"
                            " (term_id, sparse_doc_id, term_freq)"
                            " VALUES (?, ?, ?)",
                            (term_id, sparse_doc_id, freq),
                        )

                    conn.execute(
                        "UPDATE sparse_statistics SET"
                        " total_docs = total_docs + 1,"
                        " total_tokens = total_tokens + ?"
                        " WHERE stat_id = 1",
                        (token_count,),
                    )
                    docs_added += 1

                conn.execute(
                    "UPDATE sparse_statistics SET"
                    " avgdl = CASE WHEN total_docs > 0"
                    " THEN CAST(total_tokens AS REAL) / total_docs"
                    " ELSE 0.0 END"
                    " WHERE stat_id = 1"
                )

                conn.execute(
                    "UPDATE sparse_meta SET value=?"
                    " WHERE key='last_sync_generation_id'",
                    (generation_id,),
                )
                completed_at = datetime.now(UTC).isoformat()
                conn.execute(
                    "UPDATE sparse_meta SET value=? WHERE key='last_sync_at'",
                    (completed_at,),
                )
                conn.execute(
                    "UPDATE sparse_sync_runs"
                    " SET completed_at=?, status='completed',"
                    " documents_added=?, documents_removed=? WHERE run_id=?",
                    (completed_at, docs_added, docs_removed, run_id),
                )
                conn.execute("COMMIT")

            return {
                "documents_added": docs_added,
                "documents_removed": docs_removed,
                "documents_updated": 0,
                "generation_id": generation_id,
                "status": "completed",
            }

        except (RetrievalError, sqlite3.Error, OSError) as exc:
            try:
                with self._sparse.connect(write=True) as conn:
                    completed_at = datetime.now(UTC).isoformat()
                    conn.execute(
                        "UPDATE sparse_sync_runs"
                        " SET completed_at=?, status='failed' WHERE run_id=?",
                        (completed_at, run_id),
                    )
                    conn.commit()
            except Exception:
                pass
            if isinstance(exc, RetrievalError):
                raise
            raise RetrievalError(ErrorCode.SPARSE_UNAVAILABLE, str(exc)) from exc

    def _remove_document(
        self, conn: sqlite3.Connection, sparse_doc_id: int
    ) -> None:
        term_rows = conn.execute(
            "SELECT term_id FROM sparse_postings WHERE sparse_doc_id = ?",
            (sparse_doc_id,),
        ).fetchall()
        term_ids = [r["term_id"] for r in term_rows]

        doc_row = conn.execute(
            "SELECT token_count FROM sparse_documents WHERE sparse_doc_id = ?",
            (sparse_doc_id,),
        ).fetchone()
        token_count = doc_row["token_count"] if doc_row else 0

        conn.execute(
            "DELETE FROM sparse_postings WHERE sparse_doc_id = ?",
            (sparse_doc_id,),
        )

        for term_id in term_ids:
            conn.execute(
                "UPDATE sparse_terms SET doc_freq = doc_freq - 1"
                " WHERE term_id = ?",
                (term_id,),
            )

        conn.execute("DELETE FROM sparse_terms WHERE doc_freq <= 0")

        conn.execute(
            "DELETE FROM sparse_documents WHERE sparse_doc_id = ?",
            (sparse_doc_id,),
        )

        conn.execute(
            "UPDATE sparse_statistics SET"
            " total_docs = total_docs - 1,"
            " total_tokens = total_tokens - ?"
            " WHERE stat_id = 1",
            (token_count,),
        )
