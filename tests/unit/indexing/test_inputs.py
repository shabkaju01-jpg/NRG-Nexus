from pathlib import Path

import pytest

from nrg_nexus.indexing.artifact_reader import ArtifactReader
from nrg_nexus.indexing.eligibility import EligibilityPolicy
from nrg_nexus.indexing.exceptions import ErrorCode, IndexingError
from nrg_nexus.indexing.registry_adapter import IngestionRegistryAdapter


def test_registry_reader_does_not_create_database(tmp_path):
    database = tmp_path / "missing.sqlite3"
    with pytest.raises(IndexingError, match=ErrorCode.REGISTRY_UNAVAILABLE):
        IngestionRegistryAdapter(database).list_documents()
    assert not database.exists()


@pytest.mark.parametrize(
    "path", ["data/processed/../doc/ver.json", "outside/doc/ver.json"]
)
def test_artifact_reader_rejects_foreign_paths(tmp_path, path):
    reader = ArtifactReader(tmp_path, tmp_path / "data/processed", 1024)
    with pytest.raises(IndexingError, match=ErrorCode.ARTIFACT_OUTSIDE_ROOT):
        reader.read(
            {"document_id": "doc"}, {"version_id": "ver", "artifact_path": path}
        )


def test_eligibility():
    document = {"relative_path": "summaries/source.md", "source_type": "public_summary"}
    assert (
        EligibilityPolicy().skip_reason(document, {"extraction_status": "success"})
        is None
    )
    assert EligibilityPolicy().skip_reason(document, {"extraction_status": "partial"})
    assert (
        EligibilityPolicy(allow_partial=True).skip_reason(
            document, {"extraction_status": "partial"}
        )
        is None
    )
    document["relative_path"] = Path("evaluation/expected_answers.txt")
    assert (
        EligibilityPolicy().skip_reason(document, {"extraction_status": "success"})
        == "excluded_data"
    )
