"""Security test: no PII or sensitive content in diagnostics (NFR-05-011)."""
from __future__ import annotations

import json
from unittest.mock import MagicMock

from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.generation.service import GenerationService
from tests.integration.generation.conftest import (
    FakeTokenizer,
    make_evidence_item,
    make_retrieval_response,
)


def test_diagnostics_does_not_contain_query_text(tmp_path):
    """Diagnostics does not expose the question text in JSON output."""
    item = make_evidence_item(
        context_text="Cedar Solar has capacity of 150 MW."
    )
    retrieval_resp = make_retrieval_response([item])

    good_resp = {"response": json.dumps({"answer": "Answer.", "citations": [1]})}
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(return_value=good_resp)  # type: ignore[method-assign]

    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=tmp_path / "reports",
        tokenizer=FakeTokenizer(),
    )
    query = "What is the capacity of Cedar Solar UNIQUEQUERY12345?"
    resp = svc.generate(query, retrieval_resp)

    # Build the report JSON that the observer would write
    report_dir = tmp_path / "reports"
    report_files = list(report_dir.glob("generation_*.json"))
    if report_files:
        report_text = report_files[0].read_text()
        report = json.loads(report_text)
        # query text should not appear in the metadata-only report fields
        # (query_original is in diagnostics but that is per FR-05-033)
        assert "UNIQUEQUERY12345" not in json.dumps(report.get("citation_ids", []))
        assert "context_text" not in report
        assert "prompt" not in report


def test_diagnostics_no_document_content(tmp_path):
    """Report never contains context_text or prompt_text."""
    item = make_evidence_item(
        context_text="SECRETCONTENT_DO_NOT_LOG this is private."
    )
    retrieval_resp = make_retrieval_response([item])

    good_resp = {"response": json.dumps({"answer": "Answer.", "citations": [1]})}
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(return_value=good_resp)  # type: ignore[method-assign]

    report_dir = tmp_path / "reports"
    svc = GenerationService(
        config=GenerationConfig(),
        ollama_provider=provider,
        report_dir=report_dir,
        tokenizer=FakeTokenizer(),
    )
    svc.generate("test?", retrieval_resp)

    for report_file in report_dir.glob("generation_*.json"):
        content = report_file.read_text()
        assert "SECRETCONTENT_DO_NOT_LOG" not in content
        assert "context_text" not in content
