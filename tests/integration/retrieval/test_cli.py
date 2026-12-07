"""Integration tests for the retrieval CLI."""
import json
from unittest.mock import MagicMock, patch

from nrg_nexus.retrieval.cli import main


def test_validate_command_exit_0(tmp_path, monkeypatch):
    """validate command exits 0 when health checks pass."""
    monkeypatch.chdir(tmp_path)
    mock_service = MagicMock()
    mock_service.validate.return_value = {
        "generation_ok": True,
        "sparse_synced": True,
        "reconciliation_ok": True,
    }
    with patch(
        "nrg_nexus.retrieval.cli._make_service",
        return_value=(mock_service, MagicMock()),
    ):
        result = main(["validate"])
    assert result == 0


def test_validate_command_exit_3_when_not_synced(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mock_service = MagicMock()
    mock_service.validate.return_value = {
        "generation_ok": True,
        "sparse_synced": False,
        "reconciliation_ok": True,
    }
    with patch(
        "nrg_nexus.retrieval.cli._make_service",
        return_value=(mock_service, MagicMock()),
    ):
        result = main(["validate"])
    assert result == 3


def test_sync_command_prints_counts(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    mock_service = MagicMock()
    mock_service.sync.return_value = {
        "documents_added": 5,
        "documents_removed": 1,
        "generation_id": "gen-001",
        "status": "completed",
    }
    with patch(
        "nrg_nexus.retrieval.cli._make_service",
        return_value=(mock_service, MagicMock()),
    ):
        result = main(["sync"])
    assert result == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["documents_added"] == 5


def test_no_command_exits_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = main([])
    assert result == 2
