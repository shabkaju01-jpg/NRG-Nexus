from datetime import UTC, datetime

from nrg_nexus.ingestion.registry import DocumentRegistry


def test_registry_reopens(tmp_path) -> None:
    path = tmp_path / "registry.sqlite"
    first = DocumentRegistry(path)
    first.upsert_document(
        "report", "report", "reference", "example.md", datetime.now(UTC)
    )
    first.close()
    second = DocumentRegistry(path)
    try:
        assert second.list_documents()[0]["document_id"] == "report"
        assert second.reconcile() == []
    finally:
        second.close()
