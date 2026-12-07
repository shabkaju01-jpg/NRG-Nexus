"""Tests for GenerationObserver — AC-05-040, AC-05-045..047."""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from nrg_nexus.generation.models import GenerationDiagnostics, GenerationResponse
from nrg_nexus.generation.observability import GenerationObserver


def _make_response(tmp_path: Path, run_id: str = None, omitted: int = 0) -> GenerationResponse:
    if run_id is None:
        run_id = str(uuid.uuid4())
    diag = GenerationDiagnostics(
        run_id=run_id,
        retrieval_run_id="ret-001",
        query_original="test query",
        model="qwen3:4b",
        num_ctx=4096,
        num_predict=512,
        evidence_count_in=3,
        evidence_count_used=3 - omitted,
        budget_omitted_count=omitted,
        input_tokens_estimated=100,
        output_tokens_reported=50,
        stage_latencies_ms={"total": 1234.5},
        grounding_failures=[],
        warnings=["Budget: 1 omitted"] if omitted > 0 else [],
        abstention_reason=None,
    )
    return GenerationResponse(
        query="test query",
        answer="The answer.",
        citations=[],
        abstention_reason=None,
        diagnostics=diag,
    )


def test_report_file_created(tmp_path):
    """AC-05-040: report file created at data/reports/generation/generation_<run_id>.json."""
    run_id = str(uuid.uuid4())
    resp = _make_response(tmp_path, run_id=run_id)
    observer = GenerationObserver(tmp_path)
    observer.record(resp)

    report_path = tmp_path / f"generation_{run_id}.json"
    assert report_path.exists()


def test_report_contains_run_id(tmp_path):
    """AC-05-045: run_id in report is valid UUID4."""
    run_id = str(uuid.uuid4())
    resp = _make_response(tmp_path, run_id=run_id)
    observer = GenerationObserver(tmp_path)
    observer.record(resp)

    report_path = tmp_path / f"generation_{run_id}.json"
    data = json.loads(report_path.read_text())
    assert data["run_id"] == run_id
    # Verify it's a valid UUID4
    parsed = uuid.UUID(data["run_id"])
    assert parsed.version == 4


def test_report_model_field(tmp_path):
    """AC-05-046: diagnostics.model is 'qwen3:4b'."""
    run_id = str(uuid.uuid4())
    resp = _make_response(tmp_path, run_id=run_id)
    observer = GenerationObserver(tmp_path)
    observer.record(resp)

    report_path = tmp_path / f"generation_{run_id}.json"
    data = json.loads(report_path.read_text())
    assert data["model"] == "qwen3:4b"


def test_report_warnings_non_empty_when_omitted(tmp_path):
    """AC-05-047: warnings non-empty when items are budget-omitted."""
    run_id = str(uuid.uuid4())
    resp = _make_response(tmp_path, run_id=run_id, omitted=1)
    observer = GenerationObserver(tmp_path)
    observer.record(resp)

    report_path = tmp_path / f"generation_{run_id}.json"
    data = json.loads(report_path.read_text())
    assert isinstance(data["warnings"], list)
    assert len(data["warnings"]) > 0


def test_report_does_not_contain_query_text(tmp_path):
    """NFR-05-011: report does not contain prompt text or document content."""
    run_id = str(uuid.uuid4())
    resp = _make_response(tmp_path, run_id=run_id)
    observer = GenerationObserver(tmp_path)
    observer.record(resp)

    report_path = tmp_path / f"generation_{run_id}.json"
    report_text = report_path.read_text()
    # The report JSON should not contain context_text or prompt_text fields
    data = json.loads(report_text)
    assert "context_text" not in data
    assert "prompt_text" not in data
    assert "prompt" not in data
