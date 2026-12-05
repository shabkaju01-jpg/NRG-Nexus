from pathlib import Path

import pytest

from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.models import NormalizedDocument


def test_persistence_and_orphan_reconciliation(tmp_path, entry, service) -> None:
    report = service.ingest_batch([entry], tmp_path)
    artifact = Path(report.outcomes[0].artifact_path)
    document = NormalizedDocument.model_validate_json(artifact.read_bytes())
    assert service.store.exists(document.document_id, document.version_id)
    orphan = artifact.with_name("1234567890abcdef.json")
    orphan.write_text("{}", encoding="utf-8")
    temporary = artifact.with_suffix(".tmp")
    temporary.touch()
    assert len(service.store.reconcile(service.registry)) == 2
    with pytest.raises(IngestionError, match="ARTIFACT_WRITE_FAILURE"):
        service.store.artifact_path("..", document.version_id)


def test_atomic_write_failure_cleans_temporary(
    tmp_path, entry, service, monkeypatch
) -> None:
    initial = service.ingest_batch([entry], tmp_path)
    path = Path(initial.outcomes[0].artifact_path)
    document = NormalizedDocument.model_validate_json(path.read_bytes())

    def fail(*args):
        raise OSError("Rename failed")

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(IngestionError, match="ARTIFACT_WRITE_FAILURE"):
        service.store.write(document)
    assert path.exists()
    assert list(path.parent.glob("*.tmp")) == []
