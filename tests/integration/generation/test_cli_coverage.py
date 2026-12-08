"""Additional CLI tests for coverage of _run_generate and _run_benchmark paths."""

from __future__ import annotations

import argparse
import json
from unittest.mock import patch

import pytest

from nrg_nexus.generation.cli import _run_benchmark, _run_generate
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError
from nrg_nexus.generation.models import GenerationDiagnostics, GenerationResponse


def _make_gen_response(
    answer: str | None = "Answer.",
    abstention: str | None = None,
) -> GenerationResponse:
    diag = GenerationDiagnostics(
        run_id="00000000-0000-4000-8000-000000000000",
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
        abstention_reason=abstention,
    )
    return GenerationResponse(
        query="test?",
        answer=answer,
        citations=[],
        abstention_reason=abstention,
        diagnostics=diag,
    )


def _mock_args(
    query: str = "test?",
    top_k: int = 10,
    json_output: bool = False,
) -> argparse.Namespace:
    return argparse.Namespace(query=query, top_k=top_k, json_output=json_output)


@pytest.fixture(autouse=True)
def patch_root(tmp_path, monkeypatch):
    """Patch Path.cwd() to avoid creating files in test directory."""
    monkeypatch.chdir(tmp_path)


def _mock_retrieval_response():
    from tests.integration.generation.conftest import make_retrieval_response

    return make_retrieval_response()


def test_run_generate_json_output(capsys):
    """_run_generate with --json prints JSON."""
    mock_resp = _make_gen_response()

    with (
        patch("nrg_nexus.retrieval.config.RetrievalConfig"),
        patch("nrg_nexus.retrieval.service.RetrievalService") as MockRS,
        patch("nrg_nexus.generation.ollama.OllamaProvider"),
        patch("nrg_nexus.generation.service.GenerationService") as MockGS,
    ):
        MockRS.return_value.retrieve.return_value = _mock_retrieval_response()
        MockGS.return_value.generate.return_value = mock_resp

        args = _mock_args(json_output=True)
        exit_code = _run_generate(args)

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "qwen3:4b" in captured.out


def test_run_generate_human_readable(capsys):
    """_run_generate without --json prints human-readable output."""
    mock_resp = _make_gen_response(answer="Cedar Solar is 150 MW.")

    with (
        patch("nrg_nexus.retrieval.service.RetrievalService") as MockRS,
        patch("nrg_nexus.generation.ollama.OllamaProvider"),
        patch("nrg_nexus.generation.service.GenerationService") as MockGS,
    ):
        MockRS.return_value.retrieve.return_value = _mock_retrieval_response()
        MockGS.return_value.generate.return_value = mock_resp

        args = _mock_args(json_output=False)
        exit_code = _run_generate(args)

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Answer:" in captured.out
    assert "Cedar Solar" in captured.out


def test_run_generate_abstain_output(capsys):
    """_run_generate prints ABSTAIN when answer is None."""
    mock_resp = _make_gen_response(answer=None, abstention="ABSTAIN_NO_EVIDENCE")

    with (
        patch("nrg_nexus.retrieval.service.RetrievalService") as MockRS,
        patch("nrg_nexus.generation.ollama.OllamaProvider"),
        patch("nrg_nexus.generation.service.GenerationService") as MockGS,
    ):
        MockRS.return_value.retrieve.return_value = _mock_retrieval_response()
        MockGS.return_value.generate.return_value = mock_resp

        args = _mock_args(json_output=False)
        exit_code = _run_generate(args)

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "ABSTAIN" in captured.out


def test_run_generate_ollama_unavailable_exits_1(capsys):
    """_run_generate exits 1 when Ollama ERR-GEN-001."""
    with (
        patch("nrg_nexus.retrieval.service.RetrievalService") as MockRS,
        patch(
            "nrg_nexus.generation.ollama.OllamaProvider",
            side_effect=GenerationError(ErrorCode.OLLAMA_UNAVAILABLE, "not running"),
        ),
    ):
        MockRS.return_value.retrieve.return_value = _mock_retrieval_response()

        args = _mock_args()
        exit_code = _run_generate(args)

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "ERR-GEN-001" in captured.err


def test_run_generate_generation_error_exits_1(capsys):
    """_run_generate exits 1 on GenerationError from generate()."""
    with (
        patch("nrg_nexus.retrieval.service.RetrievalService") as MockRS,
        patch("nrg_nexus.generation.ollama.OllamaProvider"),
        patch("nrg_nexus.generation.service.GenerationService") as MockGS,
    ):
        MockRS.return_value.retrieve.return_value = _mock_retrieval_response()
        MockGS.return_value.generate.side_effect = GenerationError(
            ErrorCode.BUDGET_EXHAUSTED, "no items fit"
        )

        args = _mock_args()
        exit_code = _run_generate(args)

    assert exit_code == 1


def test_run_generate_unexpected_error_exits_2(capsys):
    """_run_generate exits 2 on unexpected exception."""
    with patch(
        "nrg_nexus.retrieval.service.RetrievalService",
        side_effect=RuntimeError("unexpected"),
    ):
        args = _mock_args()
        exit_code = _run_generate(args)

    assert exit_code == 2


@pytest.mark.parametrize("variant", ["GB05-01", "all"])
def test_run_benchmark_with_mocked_services(tmp_path, monkeypatch, variant):
    """Run the benchmark CLI with valid abstentions and verify variant execution."""
    monkeypatch.chdir(tmp_path)
    questions = [{"question": "Q?", "answerable": True}]
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps(questions), encoding="utf-8")
    args = argparse.Namespace(fixture=str(fixture), variant=variant)
    with (
        patch("nrg_nexus.retrieval.service.RetrievalService") as retrieval,
        patch("nrg_nexus.generation.ollama.OllamaProvider"),
        patch("nrg_nexus.generation.service.GenerationService") as generation,
    ):
        response = generation.return_value.generate.return_value
        response.answer = None
        response.citations = []
        response.abstention_reason = "ABSTAIN_MODEL_ABSTAINED"
        response.diagnostics.warnings = []
        assert _run_benchmark(args) == 0
        assert retrieval.return_value.retrieve.call_count == (
            4 if variant == "all" else 1
        )
    [report] = (tmp_path / "data/reports/generation").glob("benchmark_*.json")
    payload = json.loads(report.read_text(encoding="utf-8"))
    assert set(payload["variants"]) == (
        {"GB05-01", "GB05-02", "GB05-03", "GB05-04"} if variant == "all" else {variant}
    )
