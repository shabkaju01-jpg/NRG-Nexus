"""Shared fixtures for retrieval unit tests."""
import json
import sqlite3
from pathlib import Path

import pytest

from nrg_nexus.indexing.registry import _SCHEMA as INDEXING_SCHEMA


def make_child_chunk_payload(
    child_chunk_id: str,
    parent_chunk_id: str,
    document_id: str = "doc-001",
    version_id: str = "ver-001",
    source_id: str = "src-001",
    source_type: str = "reference",
    is_synthetic: bool = False,
    text: str = "some chunk text",
    token_count: int = 5,
) -> str:
    payload = {
        "document_id": document_id,
        "version_id": version_id,
        "source_id": source_id,
        "source_type": source_type,
        "source_uri": None,
        "relative_path": "docs/test.md",
        "source_version": None,
        "publication_date": None,
        "verification_status": "verified",
        "is_synthetic": is_synthetic,
        "license": None,
        "content_sha256": "a" * 64,
        "ingestion_config_fingerprint": "abcd1234",
        "chunking_config_fingerprint": "efgh5678",
        "sequence_number": 0,
        "text": text,
        "token_count": token_count,
        "segment_ids": ["seg-001"],
        "page_numbers": [1],
        "section_titles": ["Section 1"],
        "start_offset": 0,
        "end_offset": len(text),
        "child_chunk_id": child_chunk_id,
        "parent_chunk_id": parent_chunk_id,
        "embedding_input_text": text,
        "embedding_input_sha256": "b" * 64,
    }
    return json.dumps(payload)


def make_parent_chunk_payload(
    parent_chunk_id: str,
    document_id: str = "doc-001",
    version_id: str = "ver-001",
    text: str = "parent text here",
    token_count: int = 10,
    sequence_number: int = 0,
) -> str:
    payload = {
        "document_id": document_id,
        "version_id": version_id,
        "source_id": "src-001",
        "source_type": "reference",
        "source_uri": None,
        "relative_path": "docs/test.md",
        "source_version": None,
        "publication_date": None,
        "verification_status": "verified",
        "is_synthetic": False,
        "license": None,
        "content_sha256": "c" * 64,
        "ingestion_config_fingerprint": "abcd1234",
        "chunking_config_fingerprint": "efgh5678",
        "sequence_number": sequence_number,
        "text": text,
        "token_count": token_count,
        "segment_ids": ["seg-001"],
        "page_numbers": [1],
        "section_titles": ["Section 1"],
        "start_offset": 0,
        "end_offset": len(text),
        "parent_chunk_id": parent_chunk_id,
        "text_sha256": "d" * 64,
    }
    return json.dumps(payload)


@pytest.fixture
def indexing_db_path(tmp_path: Path) -> Path:
    """Create a minimal indexing registry with one active generation."""
    db_path = tmp_path / "indexing.sqlite3"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(INDEXING_SCHEMA)
    conn.execute("PRAGMA user_version = 1")

    gen_id = "gen-test-001"
    conn.execute(
        "INSERT INTO index_generations"
        " (generation_id, collection_name, store_path, model_fingerprint,"
        " indexing_config_fp, chunking_config_fp, status)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (gen_id, "nrg_nexus_testfp_v1", "data/indexes/chroma", "testfp",
         "conf1234", "chun1234", "active"),
    )
    conn.execute(
        "UPDATE indexing_meta SET value=? WHERE key='active_generation_id'",
        (gen_id,),
    )
    conn.execute(
        "INSERT OR IGNORE INTO indexing_meta"
        " (key, value) VALUES ('active_generation_id', ?)",
        (gen_id,),
    )

    # Document version
    conn.execute(
        "INSERT INTO indexed_document_versions"
        " (generation_id, document_id, version_id, expected_child_count,"
        "  actual_child_count, status)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (gen_id, "doc-001", "ver-001", 2, 2, "active"),
    )

    # Parent chunk
    parent_payload = make_parent_chunk_payload("pc-001")
    conn.execute(
        "INSERT INTO parent_chunks"
        " (generation_id, document_id, version_id, parent_chunk_id, payload)"
        " VALUES (?, ?, ?, ?, ?)",
        (gen_id, "doc-001", "ver-001", "pc-001", parent_payload),
    )

    # Child chunks
    for i, (cc_id,) in enumerate([("cc-001",), ("cc-002",)]):
        child_payload = make_child_chunk_payload(
            cc_id, "pc-001", text=f"chunk text {i}", token_count=5
        )
        conn.execute(
            "INSERT INTO child_chunks"
            " (generation_id, child_chunk_id, parent_chunk_id, payload)"
            " VALUES (?, ?, ?, ?)",
            (gen_id, cc_id, "pc-001", child_payload),
        )
        conn.execute(
            "INSERT INTO index_entries"
            " (vector_id, generation_id, child_chunk_id,"
            " document_id, version_id, status)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (f"{gen_id}:{cc_id}", gen_id, cc_id, "doc-001", "ver-001", "active"),
        )

    conn.commit()
    conn.close()
    return db_path


@pytest.fixture
def ingestion_db_path(tmp_path: Path) -> Path:
    """Create a minimal ingestion registry."""
    from nrg_nexus.ingestion.registry import _SCHEMA as INGESTION_SCHEMA

    db_path = tmp_path / "documents.sqlite3"
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    for stmt in INGESTION_SCHEMA:
        conn.execute(stmt)
    conn.execute("PRAGMA user_version = 1")

    conn.execute(
        "INSERT INTO documents (document_id, source_id, source_type, relative_path,"
        " current_version_id, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("doc-001", "src-001", "reference", "docs/test.md", None,
         "2024-01-01T00:00:00", "2024-01-01T00:00:00"),
    )
    conn.execute(
        "INSERT INTO document_versions"
        " (version_id, document_id, version_number, content_sha256,"
        " parser_version, ingestion_config_fingerprint, artifact_path,"
        " extraction_status, ingested_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "ver-001", "doc-001", 1, "a" * 64,
            "1.0", "abcd1234", "data/processed/test.json",
            "success", "2024-01-01T00:00:00+00:00",
        ),
    )
    conn.execute(
        "UPDATE documents SET current_version_id='ver-001' WHERE document_id='doc-001'"
    )
    conn.commit()
    conn.close()
    return db_path
