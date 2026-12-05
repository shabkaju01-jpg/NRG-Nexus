from nrg_nexus.ingestion.loaders.text import TXTLoader
from tests.conftest import create_entry


def test_incremental_ingestion_keeps_identity_and_provenance(
    tmp_path, service, entry
) -> None:
    other = create_entry(
        tmp_path, "other.txt", "OTHER", (tmp_path / entry.path).read_bytes()
    )
    first = service.ingest_batch([entry, other], tmp_path)
    repeat = service.ingest_batch([entry, other], tmp_path)
    assert first.processed_count == 2
    assert repeat.unchanged_count == 2
    assert [item.artifact_path for item in first.outcomes] == [
        item.artifact_path for item in repeat.outcomes
    ]
    assert len(service.registry.list_versions()) == 2


def test_unchanged_input_skips_loader(tmp_path, service, entry, monkeypatch) -> None:
    assert service.ingest_batch([entry], tmp_path).processed_count == 1

    def unexpected_load(*args):
        raise AssertionError("An unchanged document should skip parsing")

    monkeypatch.setattr(TXTLoader, "load", unexpected_load)
    report = service.ingest_batch([entry], tmp_path)
    assert report.unchanged_count == 1
    assert report.failed_count == 0
