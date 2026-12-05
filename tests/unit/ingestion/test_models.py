from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.loaders.text import TXTLoader
from nrg_nexus.ingestion.manifest import ManifestEntry
from nrg_nexus.ingestion.metadata import MetadataEnricher
from nrg_nexus.ingestion.models import NormalizedDocument


def test_normalized_document(tmp_path: Path, entry: ManifestEntry) -> None:
    config = IngestionConfig()
    result = TXTLoader().load(tmp_path / entry.path, config)
    fields = MetadataEnricher(config).enrich(entry, result, "test-run", tmp_path)
    document = NormalizedDocument.model_validate({**fields, "version_number": 1})
    assert document.schema_version == "1.0"
    assert document.normalized_text == "Example energy report."
    assert document.ingested_at.tzinfo is UTC
    with pytest.raises(ValidationError, match="frozen"):
        document.title = "Other"
    for invalid in (
        {"version_number": 0},
        {"content_sha256": "wrong"},
        {"ingested_at": datetime(2025, 1, 1)},
        {"schema_version": "0.1"},
    ):
        with pytest.raises(ValidationError):
            NormalizedDocument.model_validate({**document.model_dump(), **invalid})
