"""Additional observability tests for write failure path."""
from __future__ import annotations

import uuid
from pathlib import Path
from unittest.mock import patch

from nrg_nexus.generation.models import GenerationDiagnostics, GenerationResponse
from nrg_nexus.generation.observability import GenerationObserver


def _make_response(tmp_path: Path) -> GenerationResponse:
    run_id = str(uuid.uuid4())
    diag = GenerationDiagnostics(
        run_id=run_id,
        retrieval_run_id="",
        query_original="test",
        model="qwen3:4b",
        num_ctx=4096,
        num_predict=512,
        evidence_count_in=1,
        evidence_count_used=1,
        budget_omitted_count=0,
        input_tokens_estimated=10,
        output_tokens_reported=None,
    )
    return GenerationResponse(
        query="test?",
        answer=None,
        citations=[],
        abstention_reason="ABSTAIN_NO_EVIDENCE",
        diagnostics=diag,
    )


def test_write_failure_does_not_raise(tmp_path, capsys):
    """ERR-GEN-013: write failure prints to stderr but does not crash."""
    resp = _make_response(tmp_path)
    observer = GenerationObserver(tmp_path)

    # Patch Path.write_text to simulate an OSError
    with patch("pathlib.Path.write_text", side_effect=OSError("disk full")):
        # Should not raise
        observer.record(resp)

    captured = capsys.readouterr()
    assert "ERR-GEN-013" in captured.err
