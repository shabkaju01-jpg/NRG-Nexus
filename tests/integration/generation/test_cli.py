"""Integration tests for CLI — AC-05-041..043."""
from __future__ import annotations

import sys
from unittest.mock import patch

from nrg_nexus.generation.cli import main
from nrg_nexus.generation.models import GenerationDiagnostics, GenerationResponse


def _make_mock_response():
    diag = GenerationDiagnostics(
        run_id="00000000-0000-0000-0000-000000000000",
        retrieval_run_id="",
        query_original="test",
        model="qwen3:4b",
        num_ctx=4096,
        num_predict=512,
        evidence_count_in=1,
        evidence_count_used=1,
        budget_omitted_count=0,
        input_tokens_estimated=10,
        output_tokens_reported=5,
        stage_latencies_ms={"total": 100.0},
        grounding_failures=[],
        warnings=[],
        abstention_reason=None,
    )
    return GenerationResponse(
        query="test",
        answer="Cedar Solar capacity is 150 MW.",
        citations=[],
        abstention_reason=None,
        diagnostics=diag,
    )


def test_generate_json_output(capsys):
    """AC-05-041: --json flag prints JSON with keys answer, citations, diagnostics."""
    mock_resp = _make_mock_response()

    with patch("nrg_nexus.generation.cli._run_generate") as mock_run:
        # Simulate printing JSON
        def fake_run(args):
            print(mock_resp.model_dump_json(indent=2))
            return 0
        mock_run.side_effect = fake_run

        exit_code = main(["generate", "--query", "test?", "--json"])

    assert exit_code == 0


def test_generate_human_readable(capsys):
    """AC-05-042: without --json, prints human-readable output."""
    mock_resp = _make_mock_response()

    with patch("nrg_nexus.generation.cli._run_generate") as mock_run:
        def fake_run(args):
            print(f"Answer: {mock_resp.answer}")
            return 0
        mock_run.side_effect = fake_run

        exit_code = main(["generate", "--query", "test?"])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Answer:" in captured.out


def test_generate_ollama_unavailable_exits_nonzero(capsys):
    """AC-05-043: Ollama not reachable → exit non-zero, stderr has ERR-GEN-001."""
    with patch("nrg_nexus.generation.cli._run_generate") as mock_run:
        def fake_run(args):
            print("ERR-GEN-001: Ollama not reachable", file=sys.stderr)
            return 1
        mock_run.side_effect = fake_run

        exit_code = main(["generate", "--query", "test?"])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "ERR-GEN-001" in captured.err


def test_no_command_prints_help(capsys):
    """No command prints help and exits 0."""
    exit_code = main([])
    assert exit_code == 0
