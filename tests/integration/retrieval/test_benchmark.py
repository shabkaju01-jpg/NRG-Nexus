"""Integration tests for the benchmark runner."""
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from nrg_nexus.retrieval.benchmark import (
    BenchmarkRunner,
    mrr,
    precision_at_k,
    recall_at_k,
)
from nrg_nexus.retrieval.models import RetrievalRequest


def _make_mock_service(retrieved_map: dict):
    """Make a mock service returning specific retrieved lists."""
    from nrg_nexus.ingestion.models import SourceType
    from nrg_nexus.retrieval.models import (
        EvidenceItem,
        RetrievalDiagnostics,
        RetrievalResponse,
    )

    def _retrieve(request: RetrievalRequest):
        ids = retrieved_map.get(request.query, [])
        evidence = [
            EvidenceItem(
                child_chunk_id=cid,
                parent_chunk_id="pc-001",
                child_text="text",
                context_text="ctx",
                rrf_score=1.0 / (i + 1),
                dense_rank=i + 1,
                sparse_rank=None,
                cosine_distance=0.1,
                bm25_score=None,
                document_id="doc-001",
                version_id="ver-001",
                source_id="src-001",
                source_type=SourceType.REFERENCE,
                source_uri=None,
                relative_path="docs/test.md",
                section_titles=(),
                page_numbers=(),
                content_sha256="a" * 64,
                is_synthetic=False,
                license=None,
                publication_date=None,
            )
            for i, cid in enumerate(ids)
        ]
        diagnostics = RetrievalDiagnostics(
            run_id="run-001",
            query_original=request.query,
            query_normalized=request.query,
            top_k=request.top_k,
            dense_hits=len(ids),
            sparse_hits=0,
            fused_candidates=len(ids),
            parent_expansions=0,
            stage_latencies_ms={
                "embedding": 1.0, "dense_query": 1.0, "sparse_query": 0.0,
                "fusion": 0.0, "parent_expansion": 0.0, "total": 2.0,
            },
        )
        return RetrievalResponse(
            request=request,
            evidence=evidence,
            diagnostics=diagnostics,
        )

    service = MagicMock()
    service.retrieve.side_effect = _retrieve
    return service


@pytest.fixture
def queries_fixture(tmp_path: Path) -> Path:
    queries = [
        {
            "query_id": "q-001",
            "query": "energy market",
            "relevant_chunk_ids": ["cc-001", "cc-002"],
        },
        {"query_id": "q-002", "query": "solar power", "relevant_chunk_ids": ["cc-003"]},
    ]
    fixture_path = tmp_path / "queries.json"
    fixture_path.write_text(json.dumps(queries), encoding="utf-8")
    return fixture_path


def test_benchmark_runner_all_variants(tmp_path: Path, queries_fixture: Path):
    retrieved_map = {
        "energy market": ["cc-001", "cc-002", "cc-004"],
        "solar power": ["cc-003"],
    }
    service = _make_mock_service(retrieved_map)
    runner = BenchmarkRunner(service)
    output = tmp_path / "benchmark.json"
    report = runner.run(queries_fixture, output)

    # Check all variants present
    assert "B04-01-dense-only" in report
    assert "B04-02-sparse-only" in report
    assert "B04-03-hybrid" in report
    assert "B04-04-hybrid-parent" in report


def test_benchmark_runner_metrics_keys(tmp_path: Path, queries_fixture: Path):
    service = _make_mock_service({"energy market": ["cc-001"], "solar power": []})
    runner = BenchmarkRunner(service)
    output = tmp_path / "benchmark.json"
    report = runner.run(queries_fixture, output)

    for variant_name, variant_data in report.items():
        assert "metrics_at_k" in variant_data
        assert "mrr" in variant_data
        for k in ["1", "3", "5", "10"]:
            assert k in variant_data["metrics_at_k"]
            assert "recall" in variant_data["metrics_at_k"][k]
            assert "precision" in variant_data["metrics_at_k"][k]
            assert "ndcg" in variant_data["metrics_at_k"][k]


def test_benchmark_metrics_non_negative(tmp_path: Path, queries_fixture: Path):
    service = _make_mock_service(
        {"energy market": ["cc-001"], "solar power": ["cc-003"]}
    )
    runner = BenchmarkRunner(service)
    output = tmp_path / "benchmark.json"
    report = runner.run(queries_fixture, output)

    for variant_data in report.values():
        assert variant_data["mrr"] >= 0
        for k_data in variant_data["metrics_at_k"].values():
            assert k_data["recall"] >= 0
            assert k_data["precision"] >= 0
            assert k_data["ndcg"] >= 0


def test_benchmark_report_written(tmp_path: Path, queries_fixture: Path):
    service = _make_mock_service({})
    runner = BenchmarkRunner(service)
    output = tmp_path / "benchmark.json"
    runner.run(queries_fixture, output)
    assert output.exists()


def test_benchmark_metric_functions():
    assert recall_at_k(["a", "b"], ["a", "b"], 2) == 1.0
    assert precision_at_k(["a"], ["a", "b"], 2) == 0.5
    assert mrr([["a"]], [["b", "a"]]) == 0.5


def test_benchmark_handles_retrieval_error(tmp_path: Path, queries_fixture: Path):
    """Service raising exception for a query should return empty retrieved."""
    from nrg_nexus.retrieval.exceptions import ErrorCode, RetrievalError

    service = MagicMock()
    service.retrieve.side_effect = RetrievalError(ErrorCode.INDEX_UNAVAILABLE, "test")
    runner = BenchmarkRunner(service)
    output = tmp_path / "benchmark.json"
    # Should not raise, just return 0 metrics
    report = runner.run(queries_fixture, output)
    for variant_data in report.values():
        for k_data in variant_data["metrics_at_k"].values():
            assert k_data["recall"] == 0.0
