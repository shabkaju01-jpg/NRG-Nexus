"""Tests for retrieval data models."""
import pytest
from pydantic import ValidationError

from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.retrieval.models import (
    EvidenceItem,
    RetrievalDiagnostics,
    RetrievalFilters,
    RetrievalRequest,
)


def _make_evidence(**overrides) -> EvidenceItem:
    defaults = dict(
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
        version_id="v-001",
        source_id="src-001",
        source_type=SourceType.REFERENCE,
        source_uri=None,
        relative_path="docs/test.md",
        section_titles=("Section 1",),
        page_numbers=(1,),
        content_sha256="a" * 64,
        is_synthetic=False,
        license=None,
        publication_date=None,
    )
    defaults.update(overrides)
    return EvidenceItem(**defaults)


def test_evidence_item_fields_present():
    item = _make_evidence()
    assert item.child_chunk_id == "cc-001"
    assert item.document_id == "doc-001"
    assert item.content_sha256 == "a" * 64
    assert item.is_synthetic is False


def test_evidence_item_frozen():
    item = _make_evidence()
    with pytest.raises(ValidationError):
        item.rrf_score = 0.9  # type: ignore[misc]


def test_evidence_item_is_synthetic_true():
    item = _make_evidence(is_synthetic=True)
    assert item.is_synthetic is True


def test_evidence_item_invalid_sha256():
    with pytest.raises(ValidationError):
        _make_evidence(content_sha256="not-a-sha256")


def test_retrieval_request_frozen():
    req = RetrievalRequest(query="test")
    with pytest.raises(ValidationError):
        req.query = "other"  # type: ignore[misc]


def test_retrieval_request_top_k_validation():
    with pytest.raises(ValidationError):
        RetrievalRequest(query="x", top_k=0)
    with pytest.raises(ValidationError):
        RetrievalRequest(query="x", top_k=51)


def test_retrieval_filters_defaults():
    f = RetrievalFilters()
    assert f.source_type is None
    assert f.is_synthetic is None
    assert f.document_id is None
    assert f.source_id is None


def test_diagnostics_all_latency_keys():
    d = RetrievalDiagnostics(
        run_id="r1",
        query_original="test",
        query_normalized="test",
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
    assert d.stage_latencies_ms["embedding"] == 10.0
    assert d.warnings == []
