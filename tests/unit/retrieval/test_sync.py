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


# ============================================================
# Negative tests: sparse_corpus_ok validation
# ============================================================


def test_sparse_corpus_ok_false_when_different_chunk_ids(
    sparse_db_path, indexing_db_path, ingestion_db_path, tmp_path
):
    """Count match but different chunk IDs → sparse_corpus_ok=False."""

    from nrg_nexus.indexing.config import IndexingConfig, RegistryConfig
    from nrg_nexus.retrieval.config import RetrievalConfig
    from nrg_nexus.retrieval.service import RetrievalService

    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    # Corrupt sparse: replace cc-001 with a different ID, keeping same count
    with store.connect(write=True) as conn:
        conn.execute(
            "UPDATE sparse_documents SET child_chunk_id='cc-999'"
            " WHERE child_chunk_id='cc-001'"
        )
        conn.commit()

    # Rebuild retrieval service using the same DBs
    report_dir = tmp_path / "reports"
    config = RetrievalConfig(
        sparse_db_path=sparse_db_path.relative_to(tmp_path),
        report_dir=report_dir.relative_to(tmp_path),
        indexing=IndexingConfig(
            registry=RegistryConfig(
                path=indexing_db_path.relative_to(tmp_path),
                ingestion_path=ingestion_db_path.relative_to(tmp_path),
            ),
        ),
    )
    svc = RetrievalService(tmp_path, config)
    health = svc.validate()
    assert health["sparse_corpus_ok"] is False


def test_sparse_corpus_ok_false_when_generation_mismatch(
    sparse_db_path, indexing_db_path, ingestion_db_path, tmp_path
):
    """Sparse rows have an old generation_id → sparse_corpus_ok=False."""
    from nrg_nexus.indexing.config import IndexingConfig, RegistryConfig
    from nrg_nexus.retrieval.config import RetrievalConfig
    from nrg_nexus.retrieval.service import RetrievalService

    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    # Set all sparse rows to an old generation_id
    with store.connect(write=True) as conn:
        conn.execute("UPDATE sparse_documents SET generation_id='gen-old'")
        conn.commit()

    report_dir = tmp_path / "reports"
    config = RetrievalConfig(
        sparse_db_path=sparse_db_path.relative_to(tmp_path),
        report_dir=report_dir.relative_to(tmp_path),
        indexing=IndexingConfig(
            registry=RegistryConfig(
                path=indexing_db_path.relative_to(tmp_path),
                ingestion_path=ingestion_db_path.relative_to(tmp_path),
            ),
        ),
    )
    svc = RetrievalService(tmp_path, config)
    health = svc.validate()
    assert health["sparse_corpus_ok"] is False


def test_validate_cli_exits_1_when_sparse_corpus_ok_false(
    sparse_db_path, indexing_db_path, ingestion_db_path, tmp_path, monkeypatch
):
    """validate CLI exits nonzero when sparse_corpus_ok=False."""

    from nrg_nexus.indexing.config import IndexingConfig, RegistryConfig
    from nrg_nexus.retrieval.cli import main
    from nrg_nexus.retrieval.config import RetrievalConfig
    from nrg_nexus.retrieval.service import RetrievalService

    service, store = make_service(sparse_db_path, indexing_db_path, ingestion_db_path)
    service.sync()

    # Corrupt sparse so sparse_corpus_ok=False
    with store.connect(write=True) as conn:
        conn.execute("UPDATE sparse_documents SET generation_id='gen-old'")
        conn.commit()

    report_dir = tmp_path / "reports"
    config = RetrievalConfig(
        sparse_db_path=sparse_db_path.relative_to(tmp_path),
        report_dir=report_dir.relative_to(tmp_path),
        indexing=IndexingConfig(
            registry=RegistryConfig(
                path=indexing_db_path.relative_to(tmp_path),
                ingestion_path=ingestion_db_path.relative_to(tmp_path),
            ),
        ),
    )
    # Patch _make_service to return our config
    svc = RetrievalService(tmp_path, config)

    from nrg_nexus.retrieval import cli as cli_mod

    monkeypatch.setattr(
        cli_mod,
        "_make_service",
        lambda args: (svc, config),
    )
    monkeypatch.chdir(tmp_path)

    exit_code = main(["validate"])
    assert exit_code != 0


def test_sync_after_generation_change_updates_generation_id(
    sparse_db_path, ingestion_db_path, tmp_path
):
    """Sync after a generation change updates generation_id on unchanged chunks
    and reports documents_updated > 0."""
    import json

    from nrg_nexus.indexing.registry import _SCHEMA as INDEXING_SCHEMA

    # Create indexing DB with gen-001 (2 chunks)
    idx_db = tmp_path / "indexing2.sqlite3"
    conn = sqlite3.connect(str(idx_db))
    conn.executescript(INDEXING_SCHEMA)
    conn.execute("PRAGMA user_version = 1")

    gen1 = "gen-001"
    gen2 = "gen-002"
    # Insert gen-001 as active
    for gen_id, status in [(gen1, "active")]:
        conn.execute(
            "INSERT INTO index_generations"
            " (generation_id, collection_name, store_path, model_fingerprint,"
            " indexing_config_fp, chunking_config_fp, status)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (gen_id, f"col_{gen_id}", "data/indexes/chroma", "fp-test",
             "conf1234", "chun1234", status),
        )
    conn.execute(
        "INSERT OR REPLACE INTO indexing_meta (key, value)"
        " VALUES ('active_generation_id', ?)",
        (gen1,),
    )
    # Add same 2 child chunks under gen-001
    for i, cc_id in enumerate(["cc-A", "cc-B"]):
        payload = json.dumps({
            "document_id": "doc-001", "version_id": "ver-001",
            "source_id": "src-001", "source_type": "reference",
            "source_uri": None, "relative_path": "docs/t.md",
            "source_version": None, "publication_date": None,
            "verification_status": "verified", "is_synthetic": False,
            "license": None, "content_sha256": "a" * 64,
            "ingestion_config_fingerprint": "abcd1234",
            "chunking_config_fingerprint": "efgh5678",
            "sequence_number": i, "text": f"chunk text {i}",
            "token_count": 5, "segment_ids": ["seg-001"],
            "page_numbers": [1], "section_titles": ["S1"],
            "start_offset": 0, "end_offset": 10,
            "child_chunk_id": cc_id, "parent_chunk_id": "pc-001",
            "embedding_input_text": f"chunk text {i}",
            "embedding_input_sha256": "b" * 64,
        })
        conn.execute(
            "INSERT INTO child_chunks"
            " (generation_id, child_chunk_id, parent_chunk_id, payload)"
            " VALUES (?, ?, ?, ?)",
            (gen1, cc_id, "pc-001", payload),
        )
        conn.execute(
            "INSERT INTO index_entries"
            " (vector_id, generation_id, child_chunk_id, document_id,"
            " version_id, status)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (f"{gen1}:{cc_id}", gen1, cc_id, "doc-001", "ver-001", "active"),
        )
    conn.commit()
    conn.close()

    # Initial sync under gen-001
    store = SparseStore(sparse_db_path)
    indexing = IndexingRegistryReader(idx_db)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    tokenizer = BM25Tokenizer()
    sync_svc = SparseSyncService(store, indexing, ingestion, tokenizer)
    result1 = sync_svc.sync()
    assert result1["documents_added"] == 2

    # Verify generation_id on rows is gen-001
    with store.connect(write=False) as conn:
        rows = conn.execute(
            "SELECT generation_id FROM sparse_documents"
        ).fetchall()
        assert all(r["generation_id"] == gen1 for r in rows)

    # Now switch to gen-002 (same chunk IDs, just new generation)
    conn2 = sqlite3.connect(str(idx_db))
    conn2.execute(
        "INSERT INTO index_generations"
        " (generation_id, collection_name, store_path, model_fingerprint,"
        " indexing_config_fp, chunking_config_fp, status)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (gen2, f"col_{gen2}", "data/indexes/chroma", "fp-test",
         "conf1234", "chun1234", "active"),
    )
    # Retire gen-001
    conn2.execute(
        "UPDATE index_generations SET status='retired' WHERE generation_id=?",
        (gen1,),
    )
    conn2.execute(
        "UPDATE indexing_meta SET value=? WHERE key='active_generation_id'",
        (gen2,),
    )
    # Add same chunks under gen-002
    for i, cc_id in enumerate(["cc-A", "cc-B"]):
        payload = json.dumps({
            "document_id": "doc-001", "version_id": "ver-001",
            "source_id": "src-001", "source_type": "reference",
            "source_uri": None, "relative_path": "docs/t.md",
            "source_version": None, "publication_date": None,
            "verification_status": "verified", "is_synthetic": False,
            "license": None, "content_sha256": "a" * 64,
            "ingestion_config_fingerprint": "abcd1234",
            "chunking_config_fingerprint": "efgh5678",
            "sequence_number": i, "text": f"chunk text {i}",
            "token_count": 5, "segment_ids": ["seg-001"],
            "page_numbers": [1], "section_titles": ["S1"],
            "start_offset": 0, "end_offset": 10,
            "child_chunk_id": cc_id, "parent_chunk_id": "pc-001",
            "embedding_input_text": f"chunk text {i}",
            "embedding_input_sha256": "b" * 64,
        })
        conn2.execute(
            "INSERT INTO child_chunks"
            " (generation_id, child_chunk_id, parent_chunk_id, payload)"
            " VALUES (?, ?, ?, ?)",
            (gen2, cc_id, "pc-001", payload),
        )
        conn2.execute(
            "INSERT INTO index_entries"
            " (vector_id, generation_id, child_chunk_id, document_id,"
            " version_id, status)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (f"{gen2}:{cc_id}", gen2, cc_id, "doc-001", "ver-001", "active"),
        )
    conn2.commit()
    conn2.close()

    # Sync again — same chunk IDs, different generation → documents_updated=2
    result2 = sync_svc.sync()
    assert result2.get("documents_updated", 0) > 0

    # Verify generation_id updated to gen-002
    with store.connect(write=False) as conn:
        rows = conn.execute(
            "SELECT generation_id FROM sparse_documents"
        ).fetchall()
        assert all(r["generation_id"] == gen2 for r in rows)
