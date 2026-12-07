"""Tests for GroundingChecker — AC-05-027..030, AC-05-035.

Layer 4 known limitation (documented per spec):
    Paraphrase may cause false failures (verbatim substring absent) or
    false passes (coincidental overlap). Layer 4 is advisory, not blocking.
"""
from __future__ import annotations

from nrg_nexus.generation.citation import CitationMapper
from nrg_nexus.generation.exceptions import ErrorCode
from nrg_nexus.generation.grounding import GroundingChecker

from .conftest import make_evidence_item


def _make_checker():
    return GroundingChecker()


def _make_citations(items, indices):
    mapper = CitationMapper()
    cits, _ = mapper.map(indices, items)
    return cits


def test_answer_length_exceeds_2048_records_failure():
    """AC-05-028: answer length > 2048 records ERR-GEN-010."""
    item = make_evidence_item(context_text="X" * 100)
    items = [item]
    cits = _make_citations(items, [1])
    checker = _make_checker()
    failures, warnings = checker.check("A" * 2049, cits, items)
    assert any(ErrorCode.ANSWER_LENGTH_EXCEEDED.value in f for f in failures)


def test_answer_exactly_2048_no_length_failure():
    """Answer of exactly 2048 chars is within limit."""
    item = make_evidence_item(context_text="X" * 100)
    items = [item]
    cits = _make_citations(items, [1])
    checker = _make_checker()
    failures, warnings = checker.check("A" * 2048, cits, items)
    assert not any(ErrorCode.ANSWER_LENGTH_EXCEEDED.value in f for f in failures)


def test_layer4_substring_present_no_warning():
    """AC-05-029: 50-char substring from answer found in cited context.

    Expects no ERR-GEN-011 warning.
    """
    long_text = (
        "Cedar Solar has an installed capacity of 150 MW"
        " and is a synthetic facility."
    )
    item = make_evidence_item(context_text=long_text)
    items = [item]
    cits = _make_citations(items, [1])
    checker = _make_checker()
    # Answer contains a substring that matches context
    answer = (
        "Cedar Solar has an installed capacity of 150 MW"
        " and is a synthetic facility."
    )
    _, warnings = checker.check(answer, cits, items)
    assert not any(ErrorCode.EXTRACTIVE_SUPPORT_MISSING.value in w for w in warnings)


def test_layer4_no_substring_emits_warning():
    """AC-05-030: no 50-char match → ERR-GEN-011 in warnings, answer kept."""
    item = make_evidence_item(
        context_text="Some completely different text about wind power."
    )
    items = [item]
    cits = _make_citations(items, [1])
    checker = _make_checker()
    answer = "X" * 60  # 60 chars, none of which appear in cited context
    failures, warnings = checker.check(answer, cits, items)
    assert any(ErrorCode.EXTRACTIVE_SUPPORT_MISSING.value in w for w in warnings)
    # Answer is not discarded — grounding_failures does not contain ERR-GEN-011
    assert not any(ErrorCode.EXTRACTIVE_SUPPORT_MISSING.value in f for f in failures)


def test_zero_citations_records_no_citations_failure():
    """AC-05-035: zero citations → ERR-GEN-012 in failures."""
    item = make_evidence_item()
    items = [item]
    checker = _make_checker()
    failures, _ = checker.check("Some answer.", [], items)
    assert any(ErrorCode.NO_CITATIONS_AFTER_FILTER.value in f for f in failures)


def test_null_answer_no_checks():
    """None answer returns empty failures and warnings."""
    checker = _make_checker()
    failures, warnings = checker.check(None, [], [])
    assert failures == []
    assert warnings == []


def test_empty_answer_after_strip_records_failure():
    """Whitespace-only answer records schema failure."""
    item = make_evidence_item()
    items = [item]
    cits = _make_citations(items, [1])
    checker = _make_checker()
    failures, _ = checker.check("   ", cits, items)
    assert any(ErrorCode.SCHEMA_VALIDATION_FAILURE.value in f for f in failures)
