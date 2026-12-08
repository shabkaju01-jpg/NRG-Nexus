"""Context budget enforcement for grounded generation.

Selects evidence items within the 3328-token input budget.
Sorts by descending rrf_score, never truncates an individual item (FR-05-009).
"""

from __future__ import annotations

from typing import Protocol

from nrg_nexus.retrieval.models import EvidenceItem

from .config import INPUT_BUDGET, NUM_PREDICT, SAFETY_MARGIN, GenerationConfig
from .exceptions import ErrorCode, GenerationError
from .prompt import PromptBuilder


def select_prompt(
    query: str, evidence: list[EvidenceItem], config: GenerationConfig
) -> tuple[list[EvidenceItem], str, int, int]:
    """Bound raw Qwen3 input by UTF-8 bytes plus a special-token allowance."""
    limit = min(config.num_ctx, 4096) - config.num_predict - SAFETY_MARGIN
    selected: list[EvidenceItem] = []
    parent_contexts: set[tuple[str, str]] = set()
    deduplicated = 0
    prompt = ""
    bound = 0
    for item in sorted(evidence, key=lambda item: item.rrf_score, reverse=True):
        parent_context = (item.parent_chunk_id, item.context_text)
        if parent_context in parent_contexts:
            deduplicated += 1
            continue
        body = PromptBuilder.build(query, [*selected, item])
        if "<|" in body:
            raise GenerationError(
                ErrorCode.QUERY_INVALID, "Prompt contains a reserved marker"
            )
        candidate = (
            "<|im_start|>user\n"
            + body
            + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        try:
            candidate_bound = len(candidate.encode("utf-8")) + 4
        except UnicodeError:
            raise GenerationError(
                ErrorCode.QUERY_INVALID, "Invalid prompt Unicode"
            ) from None
        if candidate_bound <= limit:
            selected.append(item)
            parent_contexts.add(parent_context)
            prompt, bound = candidate, candidate_bound
    if not selected:
        raise GenerationError(
            ErrorCode.BUDGET_EXHAUSTED, "No complete evidence block fits"
        )
    return selected, prompt, bound, deduplicated


class _Tokenizer(Protocol):
    def count(self, text: str) -> int: ...


class ContextBudgeter:
    """Select evidence items that fit within the input token budget.

    Budget equation (FR-05-008):
        num_ctx = 4096
        num_predict = 512
        safety_margin = 256
        input_budget = 4096 - 512 - 256 = 3328

    Uses SnapshotTokenizer from Phase 04 (NFR-05-013: no tiktoken).
    """

    # Public constants for callers that need to verify the equation
    NUM_PREDICT = NUM_PREDICT
    SAFETY_MARGIN = SAFETY_MARGIN
    INPUT_BUDGET = INPUT_BUDGET

    def __init__(self, tokenizer: _Tokenizer) -> None:
        """Args:
        tokenizer: SnapshotTokenizer instance with a count(text: str) -> int method.
        """
        self._tokenizer = tokenizer

    def select(
        self,
        evidence_items: list[EvidenceItem],
    ) -> tuple[list[EvidenceItem], int, list[str]]:
        """Select items within budget.

        Returns:
            (selected_items, omitted_count, warnings)

        Items are sorted descending by rrf_score before selection.
        Each item is included whole or skipped; never truncated (FR-05-009).
        Raises GenerationError(ERR-GEN-006) if zero items fit (FR-05-011).
        """
        warnings: list[str] = []
        sorted_items = sorted(evidence_items, key=lambda e: e.rrf_score, reverse=True)

        selected: list[EvidenceItem] = []
        cumulative = 0
        omitted = 0

        for item in sorted_items:
            token_count: int = self._tokenizer.count(item.context_text)
            if cumulative + token_count > INPUT_BUDGET:
                omitted += 1
                continue
            selected.append(item)
            cumulative += token_count

        if len(selected) == 0:
            raise GenerationError(
                ErrorCode.BUDGET_EXHAUSTED,
                f"Zero evidence items fit within input budget {INPUT_BUDGET} tokens; "
                "highest-scored item alone exceeds budget",
            )

        if omitted > 0:
            warnings.append(
                f"Budget: {omitted} evidence item(s) omitted"
                f" (input budget {INPUT_BUDGET} tokens)"
            )

        return selected, omitted, warnings
