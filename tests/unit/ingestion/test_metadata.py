from nrg_nexus.ingestion.config import IngestionConfig
from nrg_nexus.ingestion.hashing import sha256_text
from nrg_nexus.ingestion.loaders.text import TXTLoader
from nrg_nexus.ingestion.metadata import MetadataEnricher


def test_provenance_is_preserved(tmp_path, entry) -> None:
    config = IngestionConfig()
    entry = entry.model_copy(
        update={"version": 2, "title": "Energy", "source_url": None}
    )
    result = TXTLoader().load(tmp_path / entry.path, config)
    fields = MetadataEnricher(config).enrich(entry, result, "id", tmp_path)
    assert fields["source_type"] == entry.source_type
    assert fields["source_uri"] is None
    assert fields["title"] == "Energy"
    assert fields["source_version"] == "2"
    assert fields["license"] == "test"
    assert fields["version_id"] == sha256_text(f"REPORT:{entry.sha256}:1")[:16]
