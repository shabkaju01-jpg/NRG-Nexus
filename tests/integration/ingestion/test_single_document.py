from pathlib import Path

import pytest

from nrg_nexus.ingestion.models import NormalizedDocument
from tests.conftest import create_entry


@pytest.mark.parametrize("suffix", ["pdf", "docx", "md", "txt"])
def test_ingest_supported_document(suffix, documents, tmp_path, service) -> None:
    fixture = documents / f"minimal.{suffix}"
    entry = create_entry(tmp_path, fixture.name, "REPORT", fixture.read_bytes())
    report = service.ingest_batch([entry], tmp_path)
    assert report.processed_count == 1
    assert report.registry_consistent
    path = Path(report.outcomes[0].artifact_path)
    document = NormalizedDocument.model_validate_json(path.read_bytes())
    assert document.content_sha256 == entry.sha256
    assert document.source_type == entry.source_type
    assert "Example energy report." in document.normalized_text
    assert document.text_length == len(document.normalized_text)
