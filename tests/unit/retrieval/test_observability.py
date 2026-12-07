"""Tests for RetrievalObserver."""
import json
from pathlib import Path

from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.retrieval.models import (
    EvidenceItem,
    RetrievalDiagnostics,
    RetrievalRequest,
    RetrievalResponse,
)
from nrg_nexus.retrieval.reporting import RetrievalObserver


def _make_response(tmp_path: Path, run_id: str = "run-001") -> RetrievalResponse:
    item = EvidenceItem(
        child_chunk_id="cc-001",
        parent_chunk_id="pc-001",
        child_text="some text",
        context_text="parent text",
        rrf_score=0.5,
        dense_rank=1,
        sparse_rank=None,
        cosine_distance=0.1,
        bm25_score=None,
        document_id="doc-001",
        version_id="ver-001",
        source_id="src-001",
        source_type=SourceType.REFERENCE,
        source_uri=None,
        relative_path="docs/test.md",
        section_titles=("S1",),
        page_numbers=(1,),
        content_sha256="a" * 64,
        is_synthetic=False,
        license=None,
        publication_date=None,
    )
    request = RetrievalRequest(query="energy market")
    diagnostics = RetrievalDiagnostics(
        run_id=run_id,
        query_original="energy market",
        query_normalized="energy market",
        top_k=10,
        dense_hits=5,
        sparse_hits=3,
        fused_candidates=7,
        parent_expansions=2,
        stage_latencies_ms={
            "embedding": 10.0,
            "dense_query": 20.0,
            "sparse_query": 15.0,
            "fusion": 1.0,
            "parent_expansion": 5.0,
            "total": 51.0,
        },
    )
    return RetrievalResponse(request=request, evidence=[item], diagnostics=diagnostics)


def test_report_file_written(tmp_path: Path):
    observer = RetrievalObserver(tmp_path / "reports")
    response = _make_response(tmp_path, run_id="run-001")
    observer.record(response)
    report_path = tmp_path / "reports" / "run-001.json"
    assert report_path.exists()


def test_report_has_required_keys(tmp_path: Path):
    observer = RetrievalObserver(tmp_path / "reports")
    response = _make_response(tmp_path, run_id="run-002")
    observer.record(response)
    data = json.loads((tmp_path / "reports" / "run-002.json").read_text())
    assert "run_id" in data
    # ST04-10: query text is NOT persisted — "query" key removed for privacy
    assert "query" not in data
    assert "query_original" not in data
    assert "query_normalized" not in data
    assert "dense_hits" in data
    assert "sparse_hits" in data
    assert "stage_latencies_ms" in data
    assert "warnings" in data


def test_report_no_raw_text(tmp_path: Path):
    observer = RetrievalObserver(tmp_path / "reports")
    response = _make_response(tmp_path, run_id="run-003")
    observer.record(response)
    data = json.loads((tmp_path / "reports" / "run-003.json").read_text())
    report_str = json.dumps(data)
    # Raw child/parent text should not appear in the report
    assert "some text" not in report_str
    assert "parent text" not in report_str
