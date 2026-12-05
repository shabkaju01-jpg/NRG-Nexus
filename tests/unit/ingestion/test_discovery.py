import json

import pytest

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.discovery import DocumentDiscovery
from nrg_nexus.ingestion.exceptions import IngestionError
from tests.conftest import create_entry


def test_discovery_skips_deferred_excluded_and_hidden(
    tmp_path, entry, manifest_path
) -> None:
    deferred = create_entry(tmp_path, "hours.csv", "HOURS", b"hour\n1")
    hidden = create_entry(tmp_path, ".hidden/source.txt", "HIDDEN", b"text")
    excluded = entry.model_copy(
        update={
            "document_id": "META",
            "path": "data/metadata/control.json",
        }
    )
    (tmp_path / excluded.path).write_bytes(b"{}")
    raw = [item.model_dump(mode="json") for item in (entry, deferred, hidden, excluded)]
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    discovery = DocumentDiscovery(IngestionConfig(), tmp_path)
    assert discovery.discover_from_manifest(manifest_path) == [entry]
    assert discovery.deferred == ["HOURS"]
    assert discovery.excluded == ["HIDDEN", "META"]
    assert discovery.discover_directory(tmp_path / "data/raw/synthetic") == [
        tmp_path / entry.path
    ]
    with pytest.raises(IngestionError, match="SOURCE_NOT_ALLOWED"):
        discovery.discover_directory(tmp_path / "data/metadata")
    with pytest.raises(IngestionError, match="FILE_NOT_FOUND"):
        discovery.discover_directory(tmp_path / "data/raw/reference")
