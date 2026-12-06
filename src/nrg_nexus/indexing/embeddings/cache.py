import hashlib
import sqlite3
import struct
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from ..chunking.base import digest
from ..config import DIMENSION
from ..exceptions import ErrorCode, IndexingError
from .validation import validate_embedding

_FORMAT = struct.Struct(f"<{DIMENSION}f")
_SCHEMA = """CREATE TABLE IF NOT EXISTS embedding_cache (
    cache_key TEXT PRIMARY KEY, embedding_input_sha256 TEXT NOT NULL,
    model_fingerprint TEXT NOT NULL, dimension INTEGER NOT NULL,
    normalization_policy TEXT NOT NULL, vector BLOB NOT NULL,
    vector_sha256 TEXT NOT NULL, created_at TEXT NOT NULL
)"""


class CacheRepository:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            if write:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            uri = self.path.resolve().as_uri() + ("?mode=rwc" if write else "?mode=ro")
            with closing(sqlite3.connect(uri, uri=True)) as connection, connection:
                if write:
                    connection.execute(_SCHEMA)
                yield connection
        except (OSError, sqlite3.Error) as error:
            raise IndexingError(
                ErrorCode.REGISTRY_UNAVAILABLE, "Embedding cache"
            ) from error

    def get(self, input_hash: str, fingerprint: str) -> tuple[float, ...] | None:
        if not self.path.exists():
            return None
        with self.connection() as connection:
            row = connection.execute(
                """SELECT vector, vector_sha256, dimension, normalization_policy
                   FROM embedding_cache WHERE cache_key=? AND embedding_input_sha256=?
                   AND model_fingerprint=?""",
                (digest(f"{input_hash}|{fingerprint}"), input_hash, fingerprint),
            ).fetchone()
        if row is None:
            return None
        blob, checksum, dimension, normalization = row
        if (
            dimension != DIMENSION
            or normalization != "l2"
            or not isinstance(blob, bytes)
            or len(blob) != _FORMAT.size
            or hashlib.sha256(blob).hexdigest() != checksum
        ):
            return None
        try:
            return validate_embedding(_FORMAT.unpack(blob))
        except IndexingError:
            return None

    def put(self, input_hash: str, fingerprint: str, vector: Sequence[float]) -> None:
        blob = _FORMAT.pack(*validate_embedding(vector))
        with self.connection(write=True) as connection:
            connection.execute(
                """INSERT OR REPLACE INTO embedding_cache
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    digest(f"{input_hash}|{fingerprint}"),
                    input_hash,
                    fingerprint,
                    DIMENSION,
                    "l2",
                    blob,
                    hashlib.sha256(blob).hexdigest(),
                    datetime.now(UTC).isoformat(),
                ),
            )

    def count(self) -> int:
        if not self.path.exists():
            return 0
        with self.connection() as connection:
            return int(
                connection.execute("SELECT count(*) FROM embedding_cache").fetchone()[0]
            )

    def cleanup(self, fingerprint: str, *, retain: frozenset[str] = frozenset()) -> int:
        if not self.path.exists():
            return 0
        with self.connection(write=True) as connection:
            fingerprints = connection.execute(
                "SELECT DISTINCT model_fingerprint FROM embedding_cache"
            )
            obsolete = [
                (value,)
                for (value,) in fingerprints
                if value != fingerprint and value not in retain
            ]
            return connection.executemany(
                "DELETE FROM embedding_cache WHERE model_fingerprint = ?", obsolete
            ).rowcount
