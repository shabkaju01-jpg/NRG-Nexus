"""Tests for generation models — AC-05-052."""

from __future__ import annotations

import pytest

from nrg_nexus.generation.models import (
    Citation,
    GenerationDiagnostics,
    GenerationRequest,
    GenerationResponse,
)
from nrg_nexus.ingestion.models import SourceType
from tests.integration.generation.conftest import make_retrieval_response

_SHA256 = "a" * 64


def _make_citation(**kwargs) -> Citation:
    defaults = dict(
        child_chunk_id="child-001",
        parent_chunk_id="parent-001",
        document_id="doc-001",
        version_id="ver-001",
        source_id="src-001",
        source_type=SourceType.SYNTHETIC,
        source_uri=None,
        relative_path="data/raw/synthetic/test.md",
        section_titles=("Section A",),
        page_numbers=(1,),
        content_sha256=_SHA256,
        is_synthetic=True,
        license="CC0",
        publication_date="2024-01-01",
    )
    defaults.update(kwargs)
    return Citation(**defaults)


def _make_diag(**kwargs) -> GenerationDiagnostics:
    defaults = dict(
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
        output_tokens_reported=None,
        stage_latencies_ms={},
        grounding_failures=[],
        warnings=[],
        abstention_reason=None,
    )
    defaults.update(kwargs)
    return GenerationDiagnostics(**defaults)


def test_generation_response_frozen():
    """GenerationResponse is frozen (NFR-05-015)."""
    diag = _make_diag()
    resp = GenerationResponse(
        query="test?",
        answer="answer",
        citations=[],
        abstention_reason=None,
        diagnostics=diag,
    )
    with pytest.raises(Exception):
        resp.answer = "other"  # type: ignore[misc]


def test_generation_response_json_serializable():
    """GenerationResponse.model_dump_json() succeeds without custom encoders.

    NFR-05-015.
    """
    diag = _make_diag()
    cit = _make_citation()
    resp = GenerationResponse(
        query="test?",
        answer="The answer.",
        citations=[cit],
        abstention_reason=None,
        diagnostics=diag,
    )
    json_str = resp.model_dump_json()
    assert "child-001" in json_str
    assert "qwen3:4b" in json_str


def test_citation_frozen():
    """Citation is frozen."""
    cit = _make_citation()
    with pytest.raises(Exception):
        cit.child_chunk_id = "other"  # type: ignore[misc]


def test_citation_has_required_fields():
    """Citation has all provenance fields (FR-05-021)."""
    cit = _make_citation()
    assert cit.child_chunk_id == "child-001"
    assert cit.parent_chunk_id == "parent-001"
    assert cit.document_id == "doc-001"
    assert cit.version_id == "ver-001"
    assert cit.source_id == "src-001"
    assert cit.source_type == SourceType.SYNTHETIC
    assert cit.content_sha256 == _SHA256
    assert cit.is_synthetic is True


def test_generation_request_model():
    """GenerationRequest is a valid Pydantic model."""
    retrieval = make_retrieval_response()
    req = GenerationRequest(query="What is the capacity?", retrieval_response=retrieval)
    assert req.query == "What is the capacity?"
    assert req.retrieval_response == retrieval


def test_diagnostics_model_is_valid():
    """GenerationDiagnostics has all required fields."""
    diag = _make_diag()
    assert diag.run_id == "00000000-0000-0000-0000-000000000000"
    assert diag.model == "qwen3:4b"
    assert diag.warnings == []
