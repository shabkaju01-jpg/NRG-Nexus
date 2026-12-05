import json
from pathlib import Path

import pytest

from nrg_nexus.ingestion.exceptions import IngestionError
from nrg_nexus.ingestion.manifest import ManifestEntry, ManifestValidator


def test_valid_manifest(
    tmp_path: Path, manifest_path: Path, entry: ManifestEntry
) -> None:
    assert ManifestValidator(tmp_path).validate(manifest_path) == [entry]
    assert ManifestValidator().validate(manifest_path) == [entry]


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"document_id": "AUX"}, "INVALID_MANIFEST"),
        ({"source_type": "unknown"}, "INVALID_MANIFEST"),
        ({"sha256": "invalid"}, "INVALID_MANIFEST"),
        ({"path": "data/raw/synthetic/missing.txt"}, "FILE_NOT_FOUND"),
    ],
)
def test_invalid_entries(tmp_path, manifest_path, entry, changes, error) -> None:
    raw = [{**entry.model_dump(mode="json"), **changes}]
    manifest_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(IngestionError, match=error):
        ManifestValidator(tmp_path).validate(manifest_path)


def test_duplicate_and_malformed_manifest(tmp_path, manifest_path, entry) -> None:
    one = entry.model_dump(mode="json")
    two = {**one, "document_id": entry.document_id.lower()}
    for raw in (json.dumps([one, two]), "{invalid", "{}"):
        manifest_path.write_text(raw, encoding="utf-8")
        with pytest.raises(IngestionError, match="INVALID_MANIFEST"):
            ManifestValidator(tmp_path).validate(manifest_path)
