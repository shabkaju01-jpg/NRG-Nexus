import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from .exceptions import IngestionError, IngestionErrorCode

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS documents (
        document_id TEXT PRIMARY KEY, source_id TEXT NOT NULL,
        source_type TEXT NOT NULL,
        relative_path TEXT NOT NULL,
        current_version_id TEXT REFERENCES document_versions,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS document_versions (
        version_id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents,
        version_number INTEGER NOT NULL, content_sha256 TEXT NOT NULL,
        parser_version TEXT NOT NULL, ingestion_config_fingerprint TEXT NOT NULL,
        artifact_path TEXT NOT NULL, extraction_status TEXT NOT NULL,
        ingested_at TEXT NOT NULL,
        UNIQUE(document_id, version_number)
    )""",
    """CREATE TABLE IF NOT EXISTS ingestion_runs (
        run_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, completed_at TEXT,
        run_status TEXT NOT NULL,
        discovered_count INTEGER NOT NULL DEFAULT 0,
        processed_count INTEGER NOT NULL DEFAULT 0,
        unchanged_count INTEGER NOT NULL DEFAULT 0,
        skipped_count INTEGER NOT NULL DEFAULT 0,
        failed_count INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS ingestion_events (
        event_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES ingestion_runs,
        source_id TEXT NOT NULL, document_id TEXT, event_type TEXT NOT NULL,
        error_code TEXT,
        duration_ms REAL, created_at TEXT NOT NULL
    )""",
)

Row = dict[str, Any]


class DocumentRegistry:
    def __init__(self, db_path: Path | str) -> None:
        try:
            if str(db_path) != ":memory:":
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(
                str(db_path), isolation_level=None, timeout=5
            )
        except (sqlite3.Error, OSError) as error:
            raise IngestionError(IngestionErrorCode.DATABASE_FAILURE) from error
        try:
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA busy_timeout = 5000")
            with self.transaction():
                version = self._connection.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    for statement in _SCHEMA:
                        self._connection.execute(statement)
                    self._connection.execute("PRAGMA user_version = 1")
                elif version != 1:
                    raise IngestionError(IngestionErrorCode.DATABASE_FAILURE)
        except (sqlite3.Error, IngestionError) as error:
            self.close()
            raise IngestionError(IngestionErrorCode.DATABASE_FAILURE) from error

    def close(self) -> None:
        self._connection.close()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._connection.in_transaction:
            yield
            return
        try:
            self._connection.execute("BEGIN IMMEDIATE")
            yield
            self._connection.execute("COMMIT")
        except BaseException as error:
            if self._connection.in_transaction:
                self._connection.execute("ROLLBACK")
            if isinstance(error, sqlite3.Error):
                raise IngestionError(IngestionErrorCode.DATABASE_FAILURE) from error
            raise

    def _write(self, query: str, values: tuple[object, ...]) -> None:
        with self.transaction():
            self._connection.execute(query, values)

    def _read(self, query: str, values: tuple[object, ...] = ()) -> list[Row]:
        try:
            return [dict(row) for row in self._connection.execute(query, values)]
        except sqlite3.Error as error:
            raise IngestionError(IngestionErrorCode.DATABASE_FAILURE) from error

    def create_run(self, run_id: str, started_at: datetime) -> None:
        self._write(
            "INSERT INTO ingestion_runs (run_id, started_at, run_status) "
            "VALUES (?, ?, 'running')",
            (run_id, started_at.isoformat()),
        )

    def upsert_document(
        self,
        document_id: str,
        source_id: str,
        source_type: str,
        relative_path: str,
        created_at: datetime,
    ) -> None:
        self._write(
            """INSERT INTO documents
               (document_id, source_id, source_type, relative_path,
                created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(document_id) DO UPDATE SET
               source_id=excluded.source_id, source_type=excluded.source_type,
               relative_path=excluded.relative_path, updated_at=excluded.updated_at""",
            (
                document_id,
                source_id,
                source_type,
                relative_path,
                created_at.isoformat(),
                created_at.isoformat(),
            ),
        )

    def add_version(
        self,
        version_id: str,
        document_id: str,
        version_number: int,
        content_sha256: str,
        parser_version: str,
        config_fp: str,
        artifact_path: str,
        extraction_status: str,
        ingested_at: datetime,
    ) -> None:
        self._write(
            """INSERT INTO document_versions
               (version_id, document_id, version_number, content_sha256, parser_version,
                ingestion_config_fingerprint, artifact_path, extraction_status,
                ingested_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                version_id,
                document_id,
                version_number,
                content_sha256,
                parser_version,
                config_fp,
                artifact_path,
                extraction_status,
                ingested_at.isoformat(),
            ),
        )

    def update_current_version(
        self, document_id: str, version_id: str, updated_at: datetime
    ) -> None:
        with self.transaction():
            cursor = self._connection.execute(
                """UPDATE documents SET current_version_id=?, updated_at=?
                   WHERE document_id=?
                   AND EXISTS (SELECT 1 FROM document_versions v WHERE v.version_id=?
                               AND v.document_id=documents.document_id)""",
                (version_id, updated_at.isoformat(), document_id, version_id),
            )
            if cursor.rowcount != 1:
                raise IngestionError(IngestionErrorCode.DATABASE_FAILURE)

    def add_event(
        self,
        event_id: str,
        run_id: str,
        source_id: str,
        document_id: str | None,
        event_type: str,
        error_code: str | None,
        duration_ms: float,
        created_at: datetime,
    ) -> None:
        self._write(
            """INSERT INTO ingestion_events
               (event_id, run_id, source_id, document_id, event_type,
                error_code, duration_ms,
                created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                event_id,
                run_id,
                source_id,
                document_id,
                event_type,
                error_code,
                duration_ms,
                created_at.isoformat(),
            ),
        )

    def complete_run(
        self,
        run_id: str,
        completed_at: datetime,
        status: str,
        counts_dict: dict[str, int],
    ) -> None:
        self._write(
            """UPDATE ingestion_runs SET completed_at=?, run_status=?,
               discovered_count=?,
               processed_count=?, unchanged_count=?, skipped_count=?, failed_count=?
               WHERE run_id=?""",
            (
                completed_at.isoformat(),
                status,
                counts_dict["discovered_count"],
                counts_dict["processed_count"],
                counts_dict["unchanged_count"],
                counts_dict["skipped_count"],
                counts_dict["failed_count"],
                run_id,
            ),
        )

    def get_current_version(self, document_id: str) -> Row | None:
        rows = self._read(
            """SELECT v.* FROM documents d JOIN document_versions v
               ON v.version_id=d.current_version_id WHERE d.document_id=?""",
            (document_id,),
        )
        return rows[0] if rows else None

    def list_documents(self) -> list[Row]:
        return self._read("SELECT * FROM documents ORDER BY document_id")

    def list_versions(self) -> list[Row]:
        return self._read(
            "SELECT * FROM document_versions ORDER BY document_id, version_number"
        )

    def max_version_number(self, document_id: str) -> int:
        rows = self._read(
            """SELECT COALESCE(MAX(version_number), 0) AS maximum
               FROM document_versions WHERE document_id=?""",
            (document_id,),
        )
        return int(rows[0]["maximum"])

    def has_version(self, version_id: str) -> bool:
        return bool(
            self._read(
                "SELECT 1 FROM document_versions WHERE version_id=?",
                (version_id,),
            )
        )

    def reconcile(self) -> list[str]:
        code = IngestionErrorCode.ARTIFACT_INCONSISTENT.value
        missing = [
            f"{code}: missing artifact for {row['version_id']}"
            for row in self.list_versions()
            if not Path(row["artifact_path"]).is_file()
        ]
        invalid = self._read(
            """SELECT d.document_id FROM documents d LEFT JOIN document_versions v
               ON v.version_id=d.current_version_id AND v.document_id=d.document_id
               WHERE d.current_version_id IS NOT NULL AND v.version_id IS NULL"""
        )
        return missing + [
            f"{code}: invalid current version for {row['document_id']}"
            for row in invalid
        ]
