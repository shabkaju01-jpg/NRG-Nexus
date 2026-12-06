"""Security tests: only active chunks are served."""



def test_retired_chunk_excluded_from_active_set(indexing_db_path, ingestion_db_path):
    """Retired chunks must not appear in the active chunk ID set."""
    import sqlite3

    from nrg_nexus.retrieval.registry_adapter import (
        ActiveVersionValidator,
        IndexingRegistryReader,
        IngestionRegistryReader,
    )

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


def test_staged_chunk_not_in_active_set(indexing_db_path, ingestion_db_path):
    """'pending' status chunks should not be in active set."""
    import sqlite3

    from nrg_nexus.retrieval.registry_adapter import (
        ActiveVersionValidator,
        IndexingRegistryReader,
        IngestionRegistryReader,
    )

    conn = sqlite3.connect(str(indexing_db_path))
    conn.execute(
        "UPDATE index_entries SET status='pending' WHERE child_chunk_id='cc-001'"
    )
    conn.commit()
    conn.close()

    indexing = IndexingRegistryReader(indexing_db_path)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    validator = ActiveVersionValidator(indexing, ingestion)
    warnings: list[str] = []
    valid = validator.validate("gen-test-001", ["cc-001", "cc-002"], warnings)
    assert "cc-001" not in valid


def test_stale_version_excluded_with_warning(indexing_db_path, ingestion_db_path):
    """Stale version documents should be excluded with ERR-RET-004 warning."""
    import sqlite3

    from nrg_nexus.retrieval.registry_adapter import (
        ActiveVersionValidator,
        IndexingRegistryReader,
        IngestionRegistryReader,
    )

    # Update ingestion to have a newer version
    conn = sqlite3.connect(str(ingestion_db_path))
    conn.execute(
        "INSERT INTO document_versions"
        " (version_id, document_id, version_number, content_sha256,"
        " parser_version, ingestion_config_fingerprint, artifact_path,"
        " extraction_status, ingested_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "ver-999", "doc-001", 99, "b" * 64,
            "1.0", "abcd1234", "data/processed/test.json",
            "success", "2025-01-01T00:00:00+00:00",
        ),
    )
    conn.execute(
        "UPDATE documents SET current_version_id='ver-999' WHERE document_id='doc-001'"
    )
    conn.commit()
    conn.close()

    indexing = IndexingRegistryReader(indexing_db_path)
    ingestion = IngestionRegistryReader(ingestion_db_path)
    validator = ActiveVersionValidator(indexing, ingestion)
    warnings: list[str] = []
    valid = validator.validate("gen-test-001", ["cc-001", "cc-002"], warnings)
    assert "cc-001" not in valid
    assert "cc-002" not in valid
    assert any("ERR-RET-004" in w for w in warnings)
