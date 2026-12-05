from nrg_nexus.ingestion.hashing import sha256_text
from nrg_nexus.ingestion.versioning import VersionManager


def test_stable_version_id_and_sequence(tmp_path, service, entry) -> None:
    versions = VersionManager(service.registry)
    assert versions.next_version_number(entry.document_id) == 1
    assert (
        versions.compute_version_id("DOC", entry.sha256, "1")
        == sha256_text(
            f"DOC:{entry.sha256}:1",
        )[:16]
    )
    service.ingest_batch([entry], tmp_path)
    assert versions.next_version_number(entry.document_id) == 2
