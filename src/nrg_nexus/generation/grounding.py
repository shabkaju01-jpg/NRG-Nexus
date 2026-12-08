"""Grounding checker — Layers 3 and 4.

Layer 3: deterministic checks on answer length and citation presence.
Layer 4: exact extractive support and an advisory substring diagnostic.
"""

from __future__ import annotations

import re

from nrg_nexus.retrieval.models import EvidenceItem

from .exceptions import ErrorCode
from .models import Citation


def _normalize(text: str) -> str:
    """Lowercase and collapse whitespace for substring comparison."""
    return re.sub(r"\s+", " ", text.lower()).strip()


class GroundingChecker:
    """Perform Layer 3 (deterministic) and Layer 4 (extractive support) checks.

    Layer 3 checks (FR-05-029, AC-05-028):
        (a) answer.strip() is non-empty
        (b) len(answer) <= 2048 — over-length records ERR-GEN-010
        (c) len(citations) >= 1 — zero triggers ABSTAIN_NO_CITATIONS upstream

    Layer 4 checks (FR-05-030, FR-05-S02, FR-05-S03):
        Requires a complete sentence or Markdown cell from cited evidence.
        Emits advisory ERR-GEN-011 when the substring check fails.

    Exact extraction establishes source attribution. It does not establish
    source truth or whether the quoted text answers the question.
    """

    _LAYER4_WINDOW = 50  # minimum substring length for extractive support check
    _MAX_ANSWER_LEN = 2048

    def check(
        self,
        answer: str | None,
        citations: list[Citation],
        prompt_items: list[EvidenceItem],
    ) -> tuple[list[str], list[str]]:
        """Run Layers 3 and 4.

        Args:
            answer: Parsed answer string or None.
            citations: Citation objects resolved from application state.
            prompt_items: All evidence items included in the prompt.

        Returns:
            (grounding_failures, warnings)
        """
        failures: list[str] = []
        warnings: list[str] = []

        if answer is None:
            # No deterministic checks needed on abstention
            return failures, warnings

        # Layer 3a: non-empty after strip
        if not answer.strip():
            failures.append(
                f"{ErrorCode.SCHEMA_VALIDATION_FAILURE.value}:"
                " answer is empty after stripping"
            )

        # Layer 3b: length <= 2048 (FR-05-029b, AC-05-028)
        if len(answer) > self._MAX_ANSWER_LEN:
            failures.append(
                f"{ErrorCode.ANSWER_LENGTH_EXCEEDED.value}: answer length"
                f" {len(answer)} > {self._MAX_ANSWER_LEN}"
            )

        # Layer 3c: at least one citation (FR-05-029c, FR-05-032)
        if len(citations) == 0:
            failures.append(
                f"{ErrorCode.NO_CITATIONS_AFTER_FILTER.value}:"
                " non-null answer has zero valid citations"
            )

        # Layer 4: extractive support (FR-05-030, AC-05-029, AC-05-030)
        if citations and answer.strip():
            # Build lookup of cited context_texts
            cited_ids = {c.child_chunk_id for c in citations}
            cited_texts = [
                item.context_text
                for item in prompt_items
                if item.child_chunk_id in cited_ids
            ]
            # Whole sentences and complete Markdown cells are extractive units.
            # A table definition can be a full claim even when the Markdown
            # delimiters prevent the sentence splitter from isolating it.
            cited_extracts = {
                " ".join(sentence.split())
                for context in cited_texts
                for sentence in re.split(r"(?<=[.!?])\s+|\n+", context)
                if sentence.strip()
            }
            for context in cited_texts:
                for line in context.splitlines():
                    row = line.strip()
                    if row.startswith("|") and row.endswith("|"):
                        cited_extracts.update(
                            " ".join(cell.split())
                            for cell in re.split(r"(?<!\\)\|", row[1:-1])
                        )
            if " ".join(answer.split()) not in cited_extracts:
                failures.append(ErrorCode.FACTUAL_SUPPORT_MISSING.value)

            norm_answer = _normalize(answer)
            found = False

            if len(norm_answer) >= self._LAYER4_WINDOW:
                for start in range(len(norm_answer) - self._LAYER4_WINDOW + 1):
                    substring = norm_answer[start : start + self._LAYER4_WINDOW]
                    for ctx in cited_texts:
                        if substring in _normalize(ctx):
                            found = True
                            break
                    if found:
                        break
            else:
                # Answer shorter than window — check full normalized answer
                for ctx in cited_texts:
                    if norm_answer in _normalize(ctx):
                        found = True
                        break

            if not found:
                warnings.append(
                    f"{ErrorCode.EXTRACTIVE_SUPPORT_MISSING.value}:"
                    " no 50-character substring "
                    "from the answer found in cited evidence"
                )

        return failures, warnings
