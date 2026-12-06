"""Tests for sparse index schema creation."""
import sqlite3

import pytest

from nrg_nexus.retrieval.sparse.registry import SCHEMA_VERSION, create_schema


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    create_schema(c)
    c.commit()
    yield c
    c.close()


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {row[0] for row in rows}


def test_all_tables_exist(conn):
    tables = _tables(conn)
    assert "sparse_meta" in tables
    assert "sparse_documents" in tables
    assert "sparse_terms" in tables
    assert "sparse_postings" in tables
    assert "sparse_statistics" in tables
    assert "sparse_sync_runs" in tables


def test_sparse_statistics_has_one_row(conn):
    rows = conn.execute("SELECT * FROM sparse_statistics").fetchall()
    assert len(rows) == 1
    assert rows[0]["stat_id"] == 1
    assert rows[0]["total_docs"] == 0
    assert rows[0]["total_tokens"] == 0
    assert rows[0]["avgdl"] == 0.0


def test_sparse_documents_unique_chunk_id(conn):
    conn.execute(
        "INSERT INTO sparse_documents"
        " (child_chunk_id, document_id, version_id,"
        " generation_id, token_count, indexed_at)"
        " VALUES ('cc1', 'doc1', 'v1', 'gen1', 10, '2024-01-01')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO sparse_documents"
            " (child_chunk_id, document_id, version_id,"
            " generation_id, token_count, indexed_at)"
            " VALUES ('cc1', 'doc2', 'v1', 'gen1', 5, '2024-01-01')"
        )


def test_schema_version(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    assert version == SCHEMA_VERSION


def test_sparse_meta_has_schema_version(conn):
    row = conn.execute(
        "SELECT value FROM sparse_meta WHERE key='schema_version'"
    ).fetchone()
    assert row is not None
    assert row["value"] == "1"


def test_postings_cascade_delete_on_term(conn):
    # Insert a term, doc, and posting; delete term; posting should cascade
    conn.execute(
        "INSERT INTO sparse_documents"
        " (child_chunk_id, document_id, version_id,"
        " generation_id, token_count, indexed_at)"
        " VALUES ('cc1', 'doc1', 'v1', 'gen1', 5, '2024-01-01')"
    )
    conn.execute(
        "INSERT INTO sparse_terms (term, doc_freq) VALUES ('energy', 1)"
    )
    term_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    doc_id = conn.execute(
        "SELECT sparse_doc_id FROM sparse_documents WHERE child_chunk_id='cc1'"
    ).fetchone()[0]
    conn.execute(
        "INSERT INTO sparse_postings"
        " (term_id, sparse_doc_id, term_freq) VALUES (?, ?, 1)",
        (term_id, doc_id),
    )
    conn.commit()

    conn.execute("DELETE FROM sparse_terms WHERE term_id=?", (term_id,))
    conn.commit()

    postings = conn.execute(
        "SELECT * FROM sparse_postings WHERE term_id=?", (term_id,)
    ).fetchall()
    assert len(postings) == 0


def test_token_count_check_constraint(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO sparse_documents"
            " (child_chunk_id, document_id, version_id,"
            " generation_id, token_count, indexed_at)"
            " VALUES ('cc2', 'doc1', 'v1', 'gen1', 0, '2024-01-01')"
        )
        conn.commit()


def test_sync_runs_status_check_constraint(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO sparse_sync_runs"
            " (run_id, started_at, generation_id,"
            " documents_added, documents_removed, status)"
            " VALUES ('r1', '2024', 'gen1', 0, 0, 'invalid_status')"
        )
        conn.commit()
