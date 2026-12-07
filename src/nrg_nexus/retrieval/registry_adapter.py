"""Read-only adapters for the Phase 03 indexing registry and Phase 02 ingestion registry."""  # noqa: E501
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from typing import Any

from nrg_nexus.indexing.registry_adapter import IngestionRegistryAdapter

from .exceptions import ErrorCode, RetrievalError


class IndexingRegistryReader:
    """Read-only adapter for indexing.sqlite3."""

    def __init__(self, db_path: Path) -> None:
        self._uri = db_path.resolve().as_uri() + "?mode=ro"

    def _read(self, sql: str, args: tuple[str, ...] = ()) -> list[dict[str, Any]]:
        try:
            with closing(sqlite3.connect(self._uri, uri=True)) as conn:
                conn.row_factory = sqlite3.Row
                return [dict(row) for row in conn.execute(sql, args)]
        except sqlite3.Error as exc:
            raise RetrievalError(ErrorCode.INDEX_UNAVAILABLE, str(exc)) from exc

    def get_active_generation(self) -> dict[str, Any] | None:
        rows = self._read(
            "SELECT value FROM indexing_meta WHERE key = 'active_generation_id'"
        )
        if not rows:
            return None
        gen_id = rows[0]["value"]
        gens = self._read(
            "SELECT generation_id, collection_name, store_path, model_fingerprint,"
            " indexing_config_fp, chunking_config_fp, status"
            " FROM index_generations WHERE generation_id = ?",
            (gen_id,),
        )
        return gens[0] if gens else None

    def get_active_child_chunk_ids(self, generation_id: str) -> frozenset[str]:
        rows = self._read(
            "SELECT child_chunk_id FROM index_entries"
            " WHERE status = 'active' AND generation_id = ?",
            (generation_id,),
        )
        return frozenset(r["child_chunk_id"] for r in rows)

    def get_active_document_versions(self, generation_id: str) -> dict[str, str]:
        rows = self._read(
            "SELECT document_id, version_id FROM indexed_document_versions"
            " WHERE status = 'active' AND generation_id = ?",
            (generation_id,),
        )
        return {r["document_id"]: r["version_id"] for r in rows}

    def get_child_chunk_payload(self, generation_id: str, child_chunk_id: str) -> str:
        rows = self._read(
            "SELECT payload FROM child_chunks"
            " WHERE generation_id = ? AND child_chunk_id = ?",
            (generation_id, child_chunk_id),
        )
        if not rows:
            raise RetrievalError(
                ErrorCode.INDEX_UNAVAILABLE,
                f"child_chunk_id {child_chunk_id!r} not found",
            )
        return str(rows[0]["payload"])

    def get_parent_chunk_payload(self, generation_id: str, parent_chunk_id: str) -> str:
        rows = self._read(
            "SELECT payload FROM parent_chunks"
            " WHERE generation_id = ? AND parent_chunk_id = ?",
            (generation_id, parent_chunk_id),
        )
        if not rows:
            raise RetrievalError(
                ErrorCode.PARENT_MISSING,
                f"parent_chunk_id {parent_chunk_id!r} not found",
            )
        return str(rows[0]["payload"])

    def get_child_parent_map(
        self, generation_id: str, child_chunk_ids: Iterable[str]
    ) -> dict[str, str]:
        """Return mapping child_chunk_id -> parent_chunk_id for a list of children."""
        ids = list(child_chunk_ids)
        if not ids:
            return {}
        placeholders = ",".join("?" * len(ids))
        rows = self._read(
            f"SELECT child_chunk_id, parent_chunk_id FROM child_chunks"
            f" WHERE generation_id = ? AND child_chunk_id IN ({placeholders})",
            tuple([generation_id] + ids),
        )
        return {r["child_chunk_id"]: r["parent_chunk_id"] for r in rows}

    def get_active_chunks_for_sync(self, generation_id: str) -> list[dict[str, Any]]:
        """Return rows with child_chunk_id, payload, document_id, version_id for active chunks."""  # noqa: E501
        return self._read(
            "SELECT ie.child_chunk_id, cc.payload, ie.document_id, ie.version_id"
            " FROM index_entries ie"
            " JOIN child_chunks cc USING(generation_id, child_chunk_id)"
            " WHERE ie.status = 'active' AND ie.generation_id = ?",
            (generation_id,),
        )


class IngestionRegistryReader:
    """Thin wrapper reusing Phase 03 IngestionRegistryAdapter."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._adapter = IngestionRegistryAdapter(db_path)

    def get_current_version(self, document_id: str) -> dict[str, Any] | None:
        return self._adapter.get_current_version(document_id)


class ActiveVersionValidator:
    """Validates candidates against active index entries and stale version check."""

    def __init__(
        self,
        indexing_reader: IndexingRegistryReader,
        ingestion_reader: IngestionRegistryReader,
    ) -> None:
        self._indexing = indexing_reader
        self._ingestion = ingestion_reader

    def validate(
        self,
        generation_id: str,
        candidate_chunk_ids: Iterable[str],
        diagnostics_warnings: list[str],
    ) -> frozenset[str]:
        candidates = set(candidate_chunk_ids)
        if not candidates:
            return frozenset()

        # Check 1: active index entries
        active_ids = self._indexing.get_active_child_chunk_ids(generation_id)
        candidates &= active_ids

        if not candidates:
            return frozenset()

        # Check 2: stale version — indexed version must match ingestion current version
        indexed_versions = self._indexing.get_active_document_versions(generation_id)
        stale_doc_ids: set[str] = set()

        for doc_id, indexed_ver in indexed_versions.items():
            current = self._ingestion.get_current_version(doc_id)
            if current is not None and current["version_id"] != indexed_ver:
                stale_doc_ids.add(doc_id)
                diagnostics_warnings.append(
                    f"{ErrorCode.STALE_VERSION}: document {doc_id!r} indexed version"
                    f" {indexed_ver!r} differs from current {current['version_id']!r}"
                )

        if not stale_doc_ids:
            return frozenset(candidates)

        # Need to know which chunks belong to stale documents
        # We'll check the child chunk payloads for stale document_ids
        # Use a targeted query instead of loading all payloads
        result: set[str] = set()
        for chunk_id in candidates:
            try:
                payload_str = self._indexing.get_child_chunk_payload(
                    generation_id, chunk_id
                )
                from nrg_nexus.indexing.models import ChildChunk

                chunk = ChildChunk.model_validate_json(payload_str)
                if chunk.document_id not in stale_doc_ids:
                    result.add(chunk_id)
            except RetrievalError:
                pass
        return frozenset(result)
