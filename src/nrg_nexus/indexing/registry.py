import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from pathlib import Path

from .exceptions import ErrorCode, IndexingError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS indexing_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS index_generations (
    generation_id TEXT PRIMARY KEY, collection_name TEXT NOT NULL,
    store_path TEXT NOT NULL,
    model_fingerprint TEXT NOT NULL, indexing_config_fp TEXT NOT NULL,
    chunking_config_fp TEXT NOT NULL, status TEXT NOT NULL
        CHECK(status IN ('staging','active','retired','failed')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, activated_at TEXT
);
CREATE TABLE IF NOT EXISTS indexed_document_versions (
    generation_id TEXT NOT NULL REFERENCES index_generations,
    document_id TEXT NOT NULL, version_id TEXT NOT NULL,
    expected_child_count INTEGER NOT NULL CHECK(expected_child_count > 0),
    actual_child_count INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('staging','active','retired','failed')),
    PRIMARY KEY (generation_id, document_id, version_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_document
    ON indexed_document_versions(document_id) WHERE status = 'active';
CREATE TABLE IF NOT EXISTS parent_chunks (
    generation_id TEXT NOT NULL, document_id TEXT NOT NULL, version_id TEXT NOT NULL,
    parent_chunk_id TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY (generation_id, parent_chunk_id),
    FOREIGN KEY (generation_id, document_id, version_id)
        REFERENCES indexed_document_versions(generation_id, document_id, version_id)
);
CREATE TABLE IF NOT EXISTS child_chunks (
    generation_id TEXT NOT NULL, child_chunk_id TEXT NOT NULL,
    parent_chunk_id TEXT NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY (generation_id, child_chunk_id),
    FOREIGN KEY (generation_id, parent_chunk_id)
        REFERENCES parent_chunks(generation_id, parent_chunk_id)
);
CREATE TABLE IF NOT EXISTS index_entries (
    vector_id TEXT PRIMARY KEY, generation_id TEXT NOT NULL,
    child_chunk_id TEXT NOT NULL, document_id TEXT NOT NULL, version_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','active','retired')),
    indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(generation_id, child_chunk_id),
    FOREIGN KEY (generation_id, child_chunk_id)
        REFERENCES child_chunks(generation_id, child_chunk_id),
    FOREIGN KEY (generation_id, document_id, version_id)
        REFERENCES indexed_document_versions(generation_id, document_id, version_id)
);
CREATE TABLE IF NOT EXISTS indexing_runs (
    run_id TEXT PRIMARY KEY, generation_id TEXT REFERENCES index_generations,
    report TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS indexing_events (
    run_id TEXT NOT NULL REFERENCES indexing_runs,
    document_id TEXT NOT NULL, source_id TEXT NOT NULL, version_id TEXT,
    generation_id TEXT REFERENCES index_generations, model_fingerprint TEXT,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL, error_code TEXT, duration_ms REAL NOT NULL
);
INSERT OR IGNORE INTO indexing_meta VALUES ('schema_version', '1');
PRAGMA user_version = 1;
"""


class IndexingRegistry:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            if write:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            uri = self.path.resolve().as_uri() + ("?mode=rwc" if write else "?mode=ro")
            with closing(sqlite3.connect(uri, uri=True, timeout=2)) as connection:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys=ON")
                version = connection.execute("PRAGMA user_version").fetchone()[0]
                if write and version == 0:
                    connection.execute("PRAGMA journal_mode=WAL")
                    connection.executescript(
                        "BEGIN IMMEDIATE;\n" + _SCHEMA + "\nCOMMIT;"
                    )
                elif version != 1:
                    raise IndexingError(
                        ErrorCode.REGISTRY_UNAVAILABLE, "Registry schema"
                    )
                yield connection
        except (OSError, sqlite3.Error) as error:
            raise IndexingError(
                ErrorCode.REGISTRY_UNAVAILABLE, "Indexing registry"
            ) from error

    @contextmanager
    def writer(self) -> Iterator[sqlite3.Connection]:
        # A dedicated SQLite database holds the lock for the entire run. The
        # registry connection can still commit staging and publication separately.
        lock_path = self.path.with_suffix(self.path.suffix + ".writer")
        try:
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(lock_path, timeout=2)) as lock:
                lock.execute("BEGIN IMMEDIATE")
                lock.execute(
                    "CREATE TABLE IF NOT EXISTS writer_lock (id INTEGER PRIMARY KEY)"
                )
                lock.execute("INSERT OR IGNORE INTO writer_lock VALUES (1)")
                with self.connect(write=True) as connection:
                    yield connection
                lock.commit()
        except (OSError, sqlite3.Error) as error:
            raise IndexingError(
                ErrorCode.REGISTRY_UNAVAILABLE, "Index writer busy"
            ) from error


def rows(
    connection: sqlite3.Connection, sql: str, values: Sequence[object] = ()
) -> list[sqlite3.Row]:
    return list(connection.execute(sql, values))
