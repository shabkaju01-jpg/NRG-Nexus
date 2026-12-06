import sqlite3
from contextlib import closing
from pathlib import Path

from nrg_nexus.ingestion.registry import Row

from .exceptions import ErrorCode, IndexingError


class IngestionRegistryAdapter:
    def __init__(self, db_path: Path) -> None:
        self.uri = db_path.resolve().as_uri() + "?mode=ro"

    def _read(self, sql: str, args: tuple[str, ...] = ()) -> list[Row]:
        try:
            with closing(sqlite3.connect(self.uri, uri=True)) as connection:
                connection.row_factory = sqlite3.Row
                return [dict(row) for row in connection.execute(sql, args)]
        except sqlite3.Error as error:
            raise IndexingError(ErrorCode.REGISTRY_UNAVAILABLE) from error

    def list_documents(self) -> list[Row]:
        return self._read("SELECT * FROM documents ORDER BY document_id")

    def list_versions(self) -> list[Row]:
        return self._read(
            "SELECT * FROM document_versions ORDER BY document_id, version_number"
        )

    def get_current_version(self, document_id: str) -> Row | None:
        rows = self._read(
            """SELECT v.* FROM documents d JOIN document_versions v
               ON v.version_id=d.current_version_id AND v.document_id=d.document_id
               WHERE d.document_id=?""",
            (document_id,),
        )
        return rows[0] if rows else None

    def reconcile(self) -> list[str]:
        return [
            str(row["document_id"])
            for row in self._read(
                """SELECT d.document_id FROM documents d LEFT JOIN document_versions v
                   ON v.version_id=d.current_version_id AND v.document_id=d.document_id
                   WHERE d.current_version_id IS NOT NULL AND v.version_id IS NULL"""
            )
        ]
