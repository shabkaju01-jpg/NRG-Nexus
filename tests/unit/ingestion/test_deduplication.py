from nrg_nexus.ingestion.deduplication import DuplicateChecker


def test_deduplication_considers_identity_and_parser(tmp_path, service, entry) -> None:
    assert DuplicateChecker(service.registry).check("OTHER", entry.sha256, "1") == "new"
    service.ingest_batch([entry], tmp_path)
    checker = DuplicateChecker(service.registry)
    assert checker.check(entry.document_id, entry.sha256, "1") == "unchanged"
    assert checker.check(entry.document_id, entry.sha256, "2") == "modified"
    assert checker.check(entry.document_id, entry.sha256, "1", "other") == "modified"
