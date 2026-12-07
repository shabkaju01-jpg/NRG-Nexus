"""SparseStore: SQLite connection manager and BM25 query engine."""
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from ..exceptions import ErrorCode, RetrievalError
from .bm25 import BM25Scorer
from .tokenizer import BM25Tokenizer

SCHEMA_VERSION = 1

_DDL = """
CREATE TABLE IF NOT EXISTS sparse_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sparse_documents (
    sparse_doc_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    child_chunk_id  TEXT    NOT NULL UNIQUE,
    document_id     TEXT    NOT NULL,
    version_id      TEXT    NOT NULL,
    generation_id   TEXT    NOT NULL,
    token_count     INTEGER NOT NULL CHECK(token_count > 0),
    indexed_at      TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sparse_docs_chunk
    ON sparse_documents(child_chunk_id);
CREATE INDEX IF NOT EXISTS idx_sparse_docs_document
    ON sparse_documents(document_id, version_id);

CREATE TABLE IF NOT EXISTS sparse_terms (
    term_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    term        TEXT    NOT NULL UNIQUE,
    doc_freq    INTEGER NOT NULL DEFAULT 0 CHECK(doc_freq >= 0)
);
CREATE INDEX IF NOT EXISTS idx_sparse_terms_term
    ON sparse_terms(term);

CREATE TABLE IF NOT EXISTS sparse_postings (
    term_id       INTEGER NOT NULL REFERENCES sparse_terms(term_id)
                          ON DELETE CASCADE,
    sparse_doc_id INTEGER NOT NULL REFERENCES sparse_documents(sparse_doc_id)
                          ON DELETE CASCADE,
    term_freq     INTEGER NOT NULL CHECK(term_freq > 0),
    PRIMARY KEY (term_id, sparse_doc_id)
);
CREATE INDEX IF NOT EXISTS idx_sparse_postings_doc
    ON sparse_postings(sparse_doc_id);

CREATE TABLE IF NOT EXISTS sparse_statistics (
    stat_id      INTEGER PRIMARY KEY CHECK(stat_id = 1),
    total_docs   INTEGER NOT NULL DEFAULT 0 CHECK(total_docs >= 0),
    total_tokens INTEGER NOT NULL DEFAULT 0 CHECK(total_tokens >= 0),
    avgdl        REAL    NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS sparse_sync_runs (
    run_id              TEXT    PRIMARY KEY,
    started_at          TEXT    NOT NULL,
    completed_at        TEXT,
    generation_id       TEXT    NOT NULL,
    documents_added     INTEGER NOT NULL DEFAULT 0,
    documents_removed   INTEGER NOT NULL DEFAULT 0,
    status              TEXT    NOT NULL
                        CHECK(status IN ('running', 'completed', 'failed'))
);

INSERT OR IGNORE INTO sparse_statistics VALUES (1, 0, 0, 0.0);
INSERT OR IGNORE INTO sparse_meta VALUES ('schema_version', '1');
INSERT OR IGNORE INTO sparse_meta VALUES ('last_sync_generation_id', '');
INSERT OR IGNORE INTO sparse_meta VALUES ('last_sync_at', '');
"""


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(_DDL)
    connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


class SparseStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._scorer = BM25Scorer()
        self._tokenizer = BM25Tokenizer()

    @contextmanager
    def connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        mode = "rwc" if write else "ro"
        uri = self.path.resolve().as_uri() + f"?mode={mode}"
        try:
            if write:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(uri, uri=True)) as conn:
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                if write:
                    conn.execute("PRAGMA journal_mode=WAL")
                    version = conn.execute("PRAGMA user_version").fetchone()[0]
                    if version == 0:
                        create_schema(conn)
                        conn.commit()
                    elif version != SCHEMA_VERSION:
                        raise RetrievalError(
                            ErrorCode.SPARSE_UNAVAILABLE,
                            f"Schema version {version} != expected {SCHEMA_VERSION}",
                        )
                else:
                    version = conn.execute("PRAGMA user_version").fetchone()[0]
                    if version != SCHEMA_VERSION:
                        raise RetrievalError(
                            ErrorCode.SPARSE_UNAVAILABLE,
                            f"Schema version {version} != expected {SCHEMA_VERSION}",
                        )
                yield conn
        except (OSError, sqlite3.Error) as exc:
            raise RetrievalError(
                ErrorCode.SPARSE_UNAVAILABLE, f"Sparse DB error: {exc}"
            ) from exc

    def get_last_sync_generation_id(self) -> str:
        try:
            with self.connect(write=False) as conn:
                row = conn.execute(
                    "SELECT value FROM sparse_meta"
                    " WHERE key = 'last_sync_generation_id'"
                ).fetchone()
                return str(row["value"]) if row else ""
        except RetrievalError:
            return ""

    def get_child_chunk_ids_for_generation(self, generation_id: str) -> set[str]:
        """Return the set of child_chunk_ids stored for a given generation_id."""
        try:
            with self.connect(write=False) as conn:
                rows = conn.execute(
                    "SELECT child_chunk_id FROM sparse_documents"
                    " WHERE generation_id = ?",
                    (generation_id,),
                ).fetchall()
                return {row["child_chunk_id"] for row in rows}
        except RetrievalError:
            return set()

    def query(
        self,
        query_terms: list[str],
        top_k: int,
        extra_clause: str = "",
        extra_params: list[str] | None = None,
    ) -> list[tuple[str, float]]:
        """Return (child_chunk_id, bm25_score) ordered by descending score."""
        from ..exceptions import ErrorCode
        from ..exceptions import RetrievalError as _RE

        if not query_terms:
            return []

        # Truncate to MAX_QUERY_TERMS
        from .tokenizer import MAX_QUERY_TERMS
        if len(query_terms) > MAX_QUERY_TERMS:
            query_terms = query_terms[:MAX_QUERY_TERMS]

        try:
            with self.connect(write=False) as conn:
                # Get statistics
                stat_row = conn.execute(
                    "SELECT total_docs, avgdl FROM sparse_statistics WHERE stat_id = 1"
                ).fetchone()
                if not stat_row or stat_row["total_docs"] == 0:
                    return []
                N = int(stat_row["total_docs"])
                avgdl = float(stat_row["avgdl"])

                # Find term_ids for query terms
                unique_terms = list(set(query_terms))
                placeholders = ",".join("?" * len(unique_terms))
                term_rows = conn.execute(
                    f"SELECT term_id, term, doc_freq FROM sparse_terms"
                    f" WHERE term IN ({placeholders})",
                    unique_terms,
                ).fetchall()

                if not term_rows:
                    return []

                # Build postings dict: term -> [(sparse_doc_id, term_freq)]
                term_id_to_term: dict[int, str] = {}
                term_id_to_df: dict[int, int] = {}
                for tr in term_rows:
                    term_id_to_term[tr["term_id"]] = tr["term"]
                    term_id_to_df[tr["term_id"]] = tr["doc_freq"]

                term_ids = list(term_id_to_term.keys())
                ph2 = ",".join("?" * len(term_ids))
                posting_rows = conn.execute(
                    f"SELECT term_id, sparse_doc_id, term_freq FROM sparse_postings"
                    f" WHERE term_id IN ({ph2})",
                    term_ids,
                ).fetchall()

                if not posting_rows:
                    return []

                # Build postings by term string
                postings_by_term: dict[str, list[tuple[int, int]]] = {}
                for pr in posting_rows:
                    term = term_id_to_term[pr["term_id"]]
                    postings_by_term.setdefault(term, []).append(
                        (pr["sparse_doc_id"], pr["term_freq"])
                    )

                # Get doc lengths for all candidate sparse_doc_ids
                candidate_doc_ids: set[int] = set()
                for postings_list in postings_by_term.values():
                    for doc_id, _ in postings_list:
                        candidate_doc_ids.add(doc_id)

                ph3 = ",".join("?" * len(candidate_doc_ids))
                doc_rows = conn.execute(
                    f"SELECT sparse_doc_id, child_chunk_id, token_count"
                    f" FROM sparse_documents WHERE sparse_doc_id IN ({ph3})",
                    list(candidate_doc_ids),
                ).fetchall()

                doc_lengths: dict[int, int] = {}
                doc_id_to_chunk: dict[int, str] = {}
                for dr in doc_rows:
                    doc_lengths[dr["sparse_doc_id"]] = dr["token_count"]
                    doc_id_to_chunk[dr["sparse_doc_id"]] = dr["child_chunk_id"]

                # Compute BM25 scores
                scores = self._scorer.score(
                    query_terms, postings_by_term, doc_lengths, N, avgdl
                )

                # Build results
                results: list[tuple[str, float]] = [
                    (doc_id_to_chunk[doc_id], score)
                    for doc_id, score in scores.items()
                    if doc_id in doc_id_to_chunk and score > 0
                ]
                results.sort(key=lambda x: -x[1])
                return results[:top_k]

        except (OSError, sqlite3.Error) as exc:
            raise _RE(
                ErrorCode.SPARSE_UNAVAILABLE, f"Sparse query failed: {exc}"
            ) from exc
