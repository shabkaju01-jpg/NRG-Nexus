def test_dry_run_leaves_registry_and_artifacts_unchanged(
    tmp_path, service, entry
) -> None:
    report = service.ingest_batch([entry], tmp_path, dry_run=True)
    assert report.failed_count == 0
    assert report.skipped_count == 1
    assert service.registry.list_documents() == []
    assert not service.store.root.exists()
    assert not service.registry.list_versions()
