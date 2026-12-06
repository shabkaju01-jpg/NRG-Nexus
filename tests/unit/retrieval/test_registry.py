"""Tests for indexing registry reader and active version validator."""
import pytest

from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError
from nrg_nexus.retrieval.registry_adapter import (
    ActiveVersionValidator,
    IndexingRegistryReader,
    IngestionRegistryReader,
)


def test_get_active_generation(indexing_db_path):
    reader = IndexingRegistryReader(indexing_db_path)
    gen = reader.get_active_generation()
    assert gen is not None
    assert gen["generation_id"] == "gen-test-001"
    assert gen["status"] == "active"


def test_get_active_child_chunk_ids(indexing_db_path):
    reader = IndexingRegistryReader(indexing_db_path)
    ids = reader.get_active_child_chunk_ids("gen-test-001")
    assert "cc-001" in ids
    assert "cc-002" in ids


def test_get_active_document_versions(indexing_db_path):
    reader = IndexingRegistryReader(indexing_db_path)
    versions = reader.get_active_document_versions("gen-test-001")
    assert "doc-001" in versions
    assert versions["doc-001"] == "ver-001"


def test_get_child_chunk_payload(indexing_db_path):
    reader = IndexingRegistryReader(indexing_db_path)
    payload = reader.get_child_chunk_payload("gen-test-001", "cc-001")
    assert isinstance(payload, str)
    assert "cc-001" in payload


def test_get_missing_child_chunk_raises(indexing_db_path):
    reader = IndexingRegistryReader(indexing_db_path)
    with pytest.raises(RetrievalError) as exc_info:
        reader.get_child_chunk_payload("gen-test-001", "nonexistent")
    assert exc_info.value.code == ErrorCode.INDEX_UNAVAILABLE


def test_get_parent_chunk_payload(indexing_db_path):
    reader = IndexingRegistryReader(indexing_db_path)
    payload = reader.get_parent_chunk_payload("gen-test-001", "pc-001")
    assert isinstance(payload, str)
    assert "pc-001" in payload


def test_active_version_validator_passes_valid(indexing_db_path, ingestion_db_path):
    indexing = IndexingRegistryReader(indexing_db_path)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    validator = ActiveVersionValidator(indexing, ingestion)
    warnings: list[str] = []
    valid = validator.validate("gen-test-001", ["cc-001", "cc-002"], warnings)
    assert "cc-001" in valid
    assert "cc-002" in valid
    assert len(warnings) == 0


def test_active_version_validator_excludes_retired(
    indexing_db_path, ingestion_db_path, tmp_path
):
    """Retired chunk should be excluded."""
    import sqlite3
    # Mark cc-001 as retired
    conn = sqlite3.connect(str(indexing_db_path))
    conn.execute(
        "UPDATE index_entries SET status='retired' WHERE child_chunk_id='cc-001'"
    )
    conn.commit()
    conn.close()

    indexing = IndexingRegistryReader(indexing_db_path)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    validator = ActiveVersionValidator(indexing, ingestion)
    warnings: list[str] = []
    valid = validator.validate("gen-test-001", ["cc-001", "cc-002"], warnings)
    assert "cc-001" not in valid
    assert "cc-002" in valid


def test_active_version_validator_excludes_stale(indexing_db_path, ingestion_db_path):
    """Stale version should produce ERR-RET-004 warning and exclude chunks."""
    import sqlite3
    # Set ingestion current version to something different
    conn = sqlite3.connect(str(ingestion_db_path))
    conn.execute(
        "INSERT INTO document_versions"
        " (version_id, document_id, version_number, content_sha256,"
        " parser_version, ingestion_config_fingerprint, artifact_path,"
        " extraction_status, ingested_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "ver-002", "doc-001", 2, "b" * 64,
            "1.0", "abcd1234", "data/processed/test.json",
            "success", "2024-01-02T00:00:00+00:00",
        ),
    )
    conn.execute(
        "UPDATE documents SET current_version_id='ver-002'"
        " WHERE document_id='doc-001'"
    )
    conn.commit()
    conn.close()

    indexing = IndexingRegistryReader(indexing_db_path)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    validator = ActiveVersionValidator(indexing, ingestion)
    warnings: list[str] = []
    valid = validator.validate("gen-test-001", ["cc-001", "cc-002"], warnings)
    # Both chunks belong to doc-001, which is now stale -> both excluded
    assert "cc-001" not in valid
    assert "cc-002" not in valid
    # Should have ERR-RET-004 warning
    assert any("ERR-RET-004" in w for w in warnings)
