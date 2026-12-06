"""Tests for SparseSyncService."""
import sqlite3
from pathlib import Path

import pytest

from nrg_nexus.retrieval.registry_adapter import (
    IndexingRegistryReader,
    IngestionRegistryReader,
)
from nrg_nexus.retrieval.sparse.registry import SparseStore
from nrg_nexus.retrieval.sparse.synchronization import SparseSyncService
from nrg_nexus.retrieval.sparse.tokenizer import BM25Tokenizer


@pytest.fixture
def sparse_db_path(tmp_path: Path) -> Path:
    return tmp_path / "sparse_index.sqlite3"


def make_service(sparse_db_path, indexing_db_path, ingestion_db_path):
    store = SparseStore(sparse_db_path)
    indexing = IndexingRegistryReader(indexing_db_path)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    tokenizer = BM25Tokenizer()
    return SparseSyncService(store, indexing, ingestion, tokenizer), store


def test_initial_sync_adds_documents(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    result = service.sync()
    assert result["status"] == "completed"
    assert result["documents_added"] == 2  # cc-001, cc-002
    assert result["documents_removed"] == 0

    with store.connect(write=False) as conn:
        count = conn.execute("SELECT COUNT(*) FROM sparse_documents").fetchone()[0]
        assert count == 2


def test_second_sync_idempotent(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()
    result2 = service.sync()
    assert result2["documents_added"] == 0
    assert result2["documents_removed"] == 0


def test_sync_statistics_updated(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()
    with store.connect(write=False) as conn:
        stat = conn.execute(
            "SELECT total_docs, total_tokens, avgdl"
            " FROM sparse_statistics WHERE stat_id=1"
        ).fetchone()
        assert stat["total_docs"] == 2
        assert stat["total_tokens"] > 0
        assert stat["avgdl"] > 0.0


def test_sync_adds_new_chunk(
    sparse_db_path, indexing_db_path, ingestion_db_path, tmp_path
):
    """Adding a new active chunk triggers incremental add."""
    import json

    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    # Add new chunk to indexing registry
    gen_id = "gen-test-001"
    new_cc_id = "cc-003"
    child_payload = json.dumps({
        "document_id": "doc-001",
        "version_id": "ver-001",
        "source_id": "src-001",
        "source_type": "reference",
        "source_uri": None,
        "relative_path": "docs/test.md",
        "source_version": None,
        "publication_date": None,
        "verification_status": "verified",
        "is_synthetic": False,
        "license": None,
        "content_sha256": "e" * 64,
        "ingestion_config_fingerprint": "abcd1234",
        "chunking_config_fingerprint": "efgh5678",
        "sequence_number": 2,
        "text": "new chunk energy market data",
        "token_count": 6,
        "segment_ids": ["seg-003"],
        "page_numbers": [2],
        "section_titles": ["Section 2"],
        "start_offset": 0,
        "end_offset": 28,
        "child_chunk_id": new_cc_id,
        "parent_chunk_id": "pc-001",
        "embedding_input_text": "new chunk energy market data",
        "embedding_input_sha256": "f" * 64,
    })

    conn = sqlite3.connect(str(indexing_db_path))
    conn.execute(
        "INSERT INTO child_chunks"
        " (generation_id, child_chunk_id, parent_chunk_id, payload)"
        " VALUES (?, ?, ?, ?)",
        (gen_id, new_cc_id, "pc-001", child_payload),
    )
    conn.execute(
        "INSERT INTO index_entries"
        " (vector_id, generation_id, child_chunk_id,"
        " document_id, version_id, status)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (f"{gen_id}:{new_cc_id}", gen_id, new_cc_id, "doc-001", "ver-001", "active"),
    )
    conn.commit()
    conn.close()

    result = service.sync()
    assert result["documents_added"] == 1
    assert result["documents_removed"] == 0


def test_sync_removes_retired_chunk(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    # Retire cc-001
    conn = sqlite3.connect(str(indexing_db_path))
    conn.execute(
        "UPDATE index_entries SET status='retired' WHERE child_chunk_id='cc-001'"
    )
    conn.commit()
    conn.close()

    result = service.sync()
    assert result["documents_removed"] == 1
    assert result["documents_added"] == 0

    with store.connect(write=False) as conn:
        count = conn.execute("SELECT COUNT(*) FROM sparse_documents").fetchone()[0]
        assert count == 1


def test_sparse_store_query(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    tokenizer = BM25Tokenizer()
    # The chunks have text "chunk text 0" and "chunk text 1"
    terms = tokenizer.tokenize("chunk text")
    results = store.query(terms, top_k=10)
    # Both should match "chunk" and "text"
    assert len(results) > 0
    assert all(isinstance(r[0], str) for r in results)
    assert all(r[1] > 0 for r in results)


def test_sparse_query_no_matching_terms(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    results = store.query(["xyznonexistent"], top_k=10)
    assert results == []


def test_sparse_query_empty_terms(
    sparse_db_path, indexing_db_path, ingestion_db_path
):
    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    results = store.query([], top_k=10)
    assert results == []
