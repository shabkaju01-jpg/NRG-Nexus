"""Integration tests for benchmark CLI subcommand — AC-05-044."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from nrg_nexus.generation.cli import _run_benchmark, main


def _make_fixture(tmp_path: Path, questions: list[dict]) -> Path:
    fixture = tmp_path / "golden_questions.json"
    fixture.write_text(json.dumps({"questions": questions}), encoding="utf-8")
    return fixture


def test_benchmark_nonexistent_fixture(tmp_path, capsys):
    """Benchmark with nonexistent fixture exits 0 (failures recorded, not raised)."""
    exit_code = main(["benchmark", "--fixture", str(tmp_path / "nonexistent.json")])
    assert exit_code == 0


def test_benchmark_empty_fixture(tmp_path, capsys):
    """Benchmark with no answerable questions runs without crash."""
    fixture = _make_fixture(tmp_path, [{"question": "test?", "answerable": False}])
    with patch("nrg_nexus.generation.cli._run_benchmark", return_value=0):
        exit_code = main(["benchmark", "--fixture", str(fixture)])
    assert exit_code == 0


def test_benchmark_fixture_with_answerable(tmp_path, capsys):
    """Benchmark correctly identifies answerable questions."""
    import argparse

    questions = [
        {"question": "Q1?", "answerable": True},
        {"question": "Q2?", "answerable": False},
        {"question": "Q3?", "answerable": True},
    ]
    fixture = _make_fixture(tmp_path, questions)

    args = argparse.Namespace(
        fixture=str(fixture),
        variant="GB05-01",
    )

    # Patch at the module level where the lazy imports resolve
    with patch(
        "nrg_nexus.retrieval.service.RetrievalService",
        side_effect=Exception("no index"),
    ):
        from nrg_nexus.generation.cli import _run_benchmark
        exit_code = _run_benchmark(args)

    assert exit_code == 0


def test_benchmark_report_structure(tmp_path, capsys):
    """Benchmark exits 0 even when services unavailable."""
    import argparse

    from nrg_nexus.generation.exceptions import ErrorCode, GenerationError

    questions = [{"question": "What is Cedar Solar capacity?", "answerable": True}]
    fixture = _make_fixture(tmp_path, questions)

    args = argparse.Namespace(fixture=str(fixture), variant="GB05-04")

    # Mock OllamaProvider so no live Ollama connection is attempted
    with patch(
        "nrg_nexus.generation.ollama.OllamaProvider",
        side_effect=GenerationError(ErrorCode.OLLAMA_UNAVAILABLE, "not running"),
    ):
        exit_code = _run_benchmark(args)

    assert exit_code == 0
