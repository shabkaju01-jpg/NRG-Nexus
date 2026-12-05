from pathlib import Path

from nrg_nexus.ingestion.exceptions import IngestionError, IngestionErrorCode
from tests.conftest import create_entry


def test_modified_config_and_content_create_versions(tmp_path, service, entry) -> None:
    first = service.ingest_batch([entry], tmp_path)
    service.config.max_extracted_characters = 10
    next_run = service.ingest_batch([entry], tmp_path)
    modified = create_entry(tmp_path, "report.txt", "REPORT", b"Changed text")
    third = service.ingest_batch([modified], tmp_path)
    assert next_run.modified_count == third.modified_count == 1
    assert (
        len({report.outcomes[0].artifact_path for report in (first, next_run, third)})
        == 3
    )
    assert all(
        Path(report.outcomes[0].artifact_path).exists()
        for report in (first, next_run, third)
    )
    assert [
        version["version_number"] for version in service.registry.list_versions()
    ] == [1, 2, 3]


def test_failed_registry_write_leaves_current_version_and_retry_recovers(
    tmp_path,
    service,
    entry,
    monkeypatch,
) -> None:
    first = service.ingest_batch([entry], tmp_path)
    modified = create_entry(tmp_path, "report.txt", "REPORT", b"Changed text")

    def failed_update(*args):
        raise IngestionError(IngestionErrorCode.DATABASE_FAILURE)

    with monkeypatch.context() as patch:
        patch.setattr(service.registry, "update_current_version", failed_update)
        result = service.ingest_batch([modified], tmp_path)
    assert result.outcomes[0].error_code == "DATABASE_FAILURE"
    assert not result.registry_consistent
    assert len(service.registry.list_versions()) == 1
    current = service.registry.get_current_version("REPORT")
    assert current["artifact_path"] == first.outcomes[0].artifact_path
    recovered = service.ingest_batch([modified], tmp_path)
    assert recovered.modified_count == 1
    assert recovered.registry_consistent


def test_interrupted_staging_file_is_discarded(tmp_path, service, entry) -> None:
    first = service.ingest_batch([entry], tmp_path)
    path = Path(first.outcomes[0].artifact_path)
    staged = path.with_name(".ingestion-interrupted.tmp")
    staged.write_bytes(b"interrupted")
    report = service.ingest_batch([entry], tmp_path)
    assert report.registry_consistent
    assert report.unchanged_count == 1
    assert not staged.exists()
    assert path.exists()
