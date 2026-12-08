"""Shared fixtures for generation integration tests.

Ollama HTTP calls are mocked throughout; no live Ollama required.
"""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock

import pytest

from nrg_nexus.generation.config import GenerationConfig
from nrg_nexus.generation.integrity import EvidenceIntegrity
from nrg_nexus.generation.ollama import OllamaProvider
from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.retrieval.models import (
    EvidenceItem,
    RetrievalDiagnostics,
    RetrievalRequest,
    RetrievalResponse,
)

_SHA256 = "a" * 64


def make_evidence_item(
    *,
    child_chunk_id: str = "child-001",
    parent_chunk_id: str = "parent-001",
    context_text: str = "Cedar Solar has an installed capacity of 150 MW.",
    rrf_score: float = 0.9,
    content_sha256: str = _SHA256,
) -> EvidenceItem:
    return EvidenceItem(
        child_chunk_id=child_chunk_id,
        parent_chunk_id=parent_chunk_id,
        child_text="Child text.",
        context_text=context_text,
        rrf_score=rrf_score,
        dense_rank=1,
        sparse_rank=1,
        cosine_distance=0.1,
        bm25_score=0.5,
        document_id="doc-001",
        version_id="ver-001",
        source_id="src-001",
        source_type=SourceType.SYNTHETIC,
        source_uri=None,
        relative_path="data/raw/synthetic/cedar_solar.md",
        section_titles=("Cedar Solar",),
        page_numbers=(1,),
        content_sha256=content_sha256,
        is_synthetic=True,
        license="CC0",
        publication_date="2024-01-01",
    )


def make_retrieval_response(
    evidence_items=None, run_id=None, *, query="test?"
) -> RetrievalResponse:
    if run_id is None:
        run_id = str(uuid.uuid4())
    if evidence_items is None:
        evidence_items = [make_evidence_item()]
    return RetrievalResponse(
        request=RetrievalRequest(query=query),
        evidence=evidence_items,
        diagnostics=RetrievalDiagnostics(
            run_id=run_id,
            query_original=query,
            query_normalized=query.casefold(),
            top_k=10,
            dense_hits=1,
            sparse_hits=1,
            fused_candidates=1,
            parent_expansions=1,
            stage_latencies_ms={"total": 10.0},
            warnings=[],
        ),
    )


class FakeTokenizer:
    """Returns 10 tokens for any text."""

    def count(self, text: str) -> int:
        return 10


def make_mock_ollama(response_body: dict) -> OllamaProvider:
    """Return an OllamaProvider that returns a fixed response dict."""
    provider = OllamaProvider(skip_health_check=True)
    provider.generate = MagicMock(return_value=response_body)  # type: ignore[method-assign]
    return provider


@pytest.fixture
def gen_config() -> GenerationConfig:
    return GenerationConfig()


@pytest.fixture
def retrieval_response() -> RetrievalResponse:
    return make_retrieval_response()


@pytest.fixture
def empty_retrieval_response() -> RetrievalResponse:
    return make_retrieval_response(evidence_items=[])


def controlled_integrity():
    """Fixture evidence has no entry in the published corpus."""
    return MagicMock(spec=EvidenceIntegrity)
