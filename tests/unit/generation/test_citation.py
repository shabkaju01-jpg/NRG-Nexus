"""Tests for CitationMapper — AC-05-016..020."""
from __future__ import annotations

import pytest

from nrg_nexus.generation.citation import CitationMapper
from nrg_nexus.generation.exceptions import ErrorCode

from .conftest import make_evidence_item


@pytest.fixture
def mapper() -> CitationMapper:
    return CitationMapper()


@pytest.fixture
def items():
    return [
        make_evidence_item(child_chunk_id="c1", content_sha256="a" * 64),
        make_evidence_item(child_chunk_id="c2", content_sha256="b" * 64),
        make_evidence_item(child_chunk_id="c3", content_sha256="c" * 64),
    ]


def test_valid_citation_maps_correctly(mapper, items):
    """AC-05-019: Citation fields match EvidenceItem exactly."""
    cits, warnings = mapper.map([1], items)
    assert len(cits) == 1
    cit = cits[0]
    item = items[0]
    assert cit.child_chunk_id == item.child_chunk_id
    assert cit.parent_chunk_id == item.parent_chunk_id
    assert cit.document_id == item.document_id
    assert cit.version_id == item.version_id
    assert cit.source_id == item.source_id
    assert cit.source_type == item.source_type
    assert cit.content_sha256 == item.content_sha256
    assert cit.is_synthetic == item.is_synthetic
    assert warnings == []


def test_index_zero_discarded(mapper, items):
    """AC-05-016: index 0 is out-of-range (1-based), discarded with warning."""
    cits, warnings = mapper.map([0], items)
    assert len(cits) == 0
    assert any(ErrorCode.CITATION_OUT_OF_RANGE.value in w for w in warnings)


def test_negative_index_discarded(mapper, items):
    """AC-05-016: negative index discarded with warning."""
    cits, warnings = mapper.map([-1], items)
    assert len(cits) == 0
    assert any(ErrorCode.CITATION_OUT_OF_RANGE.value in w for w in warnings)


def test_out_of_range_index_discarded(mapper, items):
    """AC-05-016: index > len(prompt_items) discarded with warning."""
    cits, warnings = mapper.map([7], items)  # only 3 items
    assert len(cits) == 0
    assert any(ErrorCode.CITATION_OUT_OF_RANGE.value in w for w in warnings)


def test_duplicate_index_produces_one_citation(mapper, items):
    """AC-05-018: same index cited twice → one Citation."""
    cits, warnings = mapper.map([1, 1, 1], items)
    assert len(cits) == 1
    assert cits[0].child_chunk_id == "c1"


def test_citation_has_no_model_sourced_fields(mapper, items):
    """AC-05-020: Citation has no model-output fields."""
    cits, _ = mapper.map([1], items)
    assert len(cits) == 1
    cit = cits[0]
    # Verify model-output fields do not exist
    assert not hasattr(cit, "model_stated_source")
    assert not hasattr(cit, "model_stated_date")
    assert not hasattr(cit, "model_text")


def test_multiple_valid_citations(mapper, items):
    """Multiple valid indices return multiple Citations."""
    cits, warnings = mapper.map([1, 2, 3], items)
    assert len(cits) == 3
    assert [c.child_chunk_id for c in cits] == ["c1", "c2", "c3"]
    assert warnings == []
