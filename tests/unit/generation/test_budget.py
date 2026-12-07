"""Tests for ContextBudgeter — AC-05-007..011."""
from __future__ import annotations

import pytest

from nrg_nexus.generation.budget import ContextBudgeter
from nrg_nexus.generation.config import INPUT_BUDGET, NUM_PREDICT, SAFETY_MARGIN
from nrg_nexus.generation.exceptions import ErrorCode, GenerationError

from .conftest import make_evidence_item


class FakeTokenizer:
    """Deterministic tokenizer: each character counts as 1 token."""

    def count(self, text: str) -> int:
        return len(text)


class FixedTokenizer:
    """Returns a fixed count for any text."""

    def __init__(self, count: int) -> None:
        self._count = count

    def count(self, text: str) -> int:
        return self._count


def test_budget_constants():
    """Budget equation invariant (FR-05-008)."""
    assert INPUT_BUDGET == 3328
    assert INPUT_BUDGET + NUM_PREDICT + SAFETY_MARGIN == 4096


def test_select_within_budget(evidence_item, evidence_item_2):
    """AC-05-007: items exceeding budget are excluded."""
    # Each item context_text: short text, 50 chars each
    item1 = make_evidence_item(context_text="A" * 50, rrf_score=0.9)
    item2 = make_evidence_item(
        child_chunk_id="c2", context_text="B" * 50, rrf_score=0.5
    )
    # Total = 100; well within 3328 budget
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, omitted, warnings = budgeter.select([item1, item2])
    assert len(selected) == 2
    assert omitted == 0
    # Sum of token counts <= INPUT_BUDGET
    total = sum(len(item.context_text) for item in selected)
    assert total <= INPUT_BUDGET


def test_select_excludes_oversized_items():
    """AC-05-007: items that would exceed budget are excluded."""
    # Budget = 3328; item1 fits, item2 would overflow
    item1 = make_evidence_item(context_text="A" * 100, rrf_score=0.9)
    item2 = make_evidence_item(
        child_chunk_id="c2",
        content_sha256="b" * 64,
        context_text="B" * (INPUT_BUDGET - 50),  # too large to fit after item1
        rrf_score=0.5,
    )
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, omitted, warnings = budgeter.select([item1, item2])
    # item1 fits (100 tokens); item2 (3278 tokens) also fits since 100+3278=3378 > 3328
    # so item2 must be excluded
    assert all(item.child_chunk_id == "child-001" for item in selected)
    assert omitted == 1
    assert any("Budget:" in w for w in warnings)


def test_select_no_truncation():
    """AC-05-008: items are never split; whole items only."""
    item = make_evidence_item(context_text="X" * 100)
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, _, _ = budgeter.select([item])
    # The returned item context_text is unmodified
    assert selected[0].context_text == "X" * 100


def test_omitted_count_matches():
    """AC-05-009: omitted_count equals number of dropped items."""
    item1 = make_evidence_item(context_text="A" * 50, rrf_score=0.9)
    item2 = make_evidence_item(
        child_chunk_id="c2", content_sha256="b" * 64,
        context_text="B" * 3300, rrf_score=0.5,
    )
    item3 = make_evidence_item(
        child_chunk_id="c3", content_sha256="c" * 64,
        context_text="C" * 3300, rrf_score=0.3,
    )
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, omitted, _ = budgeter.select([item1, item2, item3])
    assert len(selected) == 1
    assert omitted == 2


def test_zero_items_raises_budget_exhausted():
    """AC-05-010: zero items fitting raises ERR-GEN-006."""
    item = make_evidence_item(context_text="X" * (INPUT_BUDGET + 1))
    budgeter = ContextBudgeter(FakeTokenizer())
    with pytest.raises(GenerationError) as exc_info:
        budgeter.select([item])
    assert exc_info.value.code == ErrorCode.BUDGET_EXHAUSTED.value


def test_budget_invariant():
    """AC-05-011: input_tokens + 512 + 256 <= 4096 for selected items."""
    items = [
        make_evidence_item(context_text="A" * 100, rrf_score=0.9),
        make_evidence_item(
            child_chunk_id="c2", content_sha256="b" * 64,
            context_text="B" * 200, rrf_score=0.7,
        ),
    ]
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, _, _ = budgeter.select(items)
    total_tokens = sum(len(item.context_text) for item in selected)
    assert total_tokens + NUM_PREDICT + SAFETY_MARGIN <= 4096


def test_items_sorted_by_rrf_score_descending():
    """Items are selected in descending rrf_score order (FR-05-009)."""
    item_low = make_evidence_item(context_text="A" * 50, rrf_score=0.1)
    item_high = make_evidence_item(
        child_chunk_id="c2", content_sha256="b" * 64,
        context_text="B" * 50, rrf_score=0.9,
    )
    budgeter = ContextBudgeter(FakeTokenizer())
    selected, _, _ = budgeter.select([item_low, item_high])
    # Highest score first
    assert selected[0].rrf_score == 0.9
    assert selected[1].rrf_score == 0.1
