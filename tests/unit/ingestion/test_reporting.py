import json
import logging


def test_log_uses_only_outcome_metadata(tmp_path, entry, service, caplog) -> None:
    with caplog.at_level(logging.INFO, logger="nrg_nexus.ingestion.reporting"):
        report = service.ingest_batch([entry], tmp_path)
    event = json.loads(caplog.records[-1].getMessage())
    assert event["run_id"] == report.run_id
    assert event["source_id"] == entry.document_id
    assert event["status"] == "new"
    assert "Example energy report" not in caplog.text
    assert str(tmp_path) not in caplog.text
