from tests.conftest import create_entry


def test_batch_isolates_corrupt_document(tmp_path, service, entry) -> None:
    bad = create_entry(tmp_path, "bad.pdf", "BAD", b"%PDF-1.4\ninvalid")
    wrong_checksum = create_entry(tmp_path, "altered.txt", "ALTERED", b"known")
    (tmp_path / wrong_checksum.path).write_bytes(b"changed after manifest")
    report = service.ingest_batch([bad, entry, wrong_checksum], tmp_path)
    assert report.discovered_count == 3
    assert report.processed_count == 1
    assert report.failed_count == 2
    assert [outcome.status for outcome in report.outcomes] == [
        "failed",
        "new",
        "failed",
    ]
    assert [issue.error_code for issue in report.outcomes] == [
        "PARSER_FAILURE",
        None,
        "CHECKSUM_MISMATCH",
    ]
    assert len(service.registry.list_documents()) == 1
