"""Shared fixtures for generation unit tests.

All Ollama HTTP calls are mocked — no live Ollama required (NFR-05-010).
"""
from __future__ import annotations

import pytest

from nrg_nexus.ingestion.models import SourceType
from nrg_nexus.retrieval.models import EvidenceItem

_SHA256 = "a" * 64  # valid SHA-256 hex pattern for fixtures


def make_evidence_item(
    *,
    child_chunk_id: str = "child-001",
    parent_chunk_id: str = "parent-001",
    child_text: str = "Child text.",
    context_text: str = (
        "Parent context text with energy data 150 MW installed capacity."
    ),
    rrf_score: float = 0.9,
    document_id: str = "doc-001",
    version_id: str = "ver-001",
    source_id: str = "src-001",
    source_type: SourceType = SourceType.SYNTHETIC,
    source_uri: str | None = None,
    relative_path: str = "data/raw/synthetic/cedar_solar.md",
    section_titles: tuple[str, ...] = ("Cedar Solar",),
    page_numbers: tuple[int, ...] = (1,),
    content_sha256: str = _SHA256,
    is_synthetic: bool = True,
    license: str | None = "test",
    publication_date: str | None = "2024-01-01",
) -> EvidenceItem:
    return EvidenceItem(
        child_chunk_id=child_chunk_id,
        parent_chunk_id=parent_chunk_id,
        child_text=child_text,
        context_text=context_text,
        rrf_score=rrf_score,
        dense_rank=1,
        sparse_rank=1,
        cosine_distance=0.1,
        bm25_score=0.5,
        document_id=document_id,
        version_id=version_id,
        source_id=source_id,
        source_type=source_type,
        source_uri=source_uri,
        relative_path=relative_path,
        section_titles=section_titles,
        page_numbers=page_numbers,
        content_sha256=content_sha256,
        is_synthetic=is_synthetic,
        license=license,
        publication_date=publication_date,
    )


@pytest.fixture
def evidence_item() -> EvidenceItem:
    return make_evidence_item()


@pytest.fixture
def evidence_item_2() -> EvidenceItem:
    return make_evidence_item(
        child_chunk_id="child-002",
        parent_chunk_id="parent-002",
        context_text="Second evidence unit with capacity factor data.",
        rrf_score=0.7,
        document_id="doc-002",
        version_id="ver-002",
        source_id="src-002",
        content_sha256="b" * 64,
    )
