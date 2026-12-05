import sqlite3
from datetime import UTC, datetime

import pytest

from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.registry import DocumentRegistry


def test_registry_transactions_and_events(tmp_path) -> None:
    registry = DocumentRegistry(":memory:")
    now = datetime.now(UTC)
    registry.create_run("run", now)
    with pytest.raises(IngestionError, match="DATABASE_FAILURE"):
        with registry.transaction():
            registry.upsert_document("doc", "source", "synthetic", "doc.md", now)
            registry.update_current_version("doc", "missing", now)
    assert registry.list_documents() == []
    registry.upsert_document("doc", "source", "synthetic", "doc.md", now)
    assert registry.max_version_number("doc") == 0
    assert registry.get_current_version("doc") is None
    path = tmp_path / "version.json"
    registry.add_version(
        "version", "doc", 1, "hash", "1", "cfg", str(path), "success", now
    )
    assert registry.has_version("version")
    registry.update_current_version("doc", "version", now)
    registry.add_event("event", "run", "source", "doc", "new", None, 0.5, now)
    registry.complete_run(
        "run",
        now,
        "completed",
        {
            "discovered_count": 1,
            "processed_count": 1,
            "unchanged_count": 0,
            "skipped_count": 0,
            "failed_count": 0,
        },
    )
    assert registry.get_current_version("doc")["version_id"] == "version"
    assert registry.reconcile() == [
        "ARTIFACT_INCONSISTENT: missing artifact for version"
    ]
    path.write_text("{}", encoding="utf-8")
    assert registry.reconcile() == []
    with pytest.raises(IngestionError, match="DATABASE_FAILURE"):
        registry.create_run("run", now)
    registry.close()


def test_reject_future_schema(tmp_path) -> None:
    path = tmp_path / "future.sqlite"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 2")
    connection.close()
    with pytest.raises(IngestionError, match="DATABASE_FAILURE"):
        DocumentRegistry(path)
