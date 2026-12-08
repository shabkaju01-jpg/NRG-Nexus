"""Deterministic evaluation of Phase 05 extractive responses."""

import math
import re
from collections.abc import Iterable
from statistics import median

from nrg_nexus.generation.models import GenerationResponse
from nrg_nexus.retrieval.models import RetrievalResponse

_QUANTITY = re.compile(r"(?<!\w)[+-]?\d[\d,]*(?:\.\d+)?\s*(?:mwh|mw|gwh|gw|%)?", re.I)


def _normalized(text: str) -> str:
    return " ".join(text.casefold().split())


def outcome_metrics(
    response: GenerationResponse,
    retrieval: RetrievalResponse,
    expected: str,
    relevant_documents: set[str],
) -> dict[str, tuple[int, int]]:
    """Score answerable cases using fixture labels and authoritative evidence."""
    if response.answer is None:
        return {}
    answer = _normalized(response.answer)
    excerpt = answer.removeprefix("synthetic dataset excerpt: ")
    evidence = {item.child_chunk_id: item for item in retrieval.evidence}
    valid = [
        evidence[citation.child_chunk_id]
        for citation in response.citations
        if citation.child_chunk_id in evidence
        and citation.content_sha256 == evidence[citation.child_chunk_id].content_sha256
    ]
    count = len(response.citations)
    supporting = [item for item in valid if excerpt in _normalized(item.context_text)]
    actual_quantities = {
        match.group().replace(",", "").replace(" ", "")
        for match in _QUANTITY.finditer(answer)
    }
    expected_quantities = {
        match.group().replace(",", "").replace(" ", "")
        for match in _QUANTITY.finditer(_normalized(expected))
    }
    return {
        "answer_correctness": (int(_normalized(expected) in answer), 1)
        if expected
        else (0, 0),
        "citation_id_validity": (len(valid), count),
        "citation_completeness": (int(bool(supporting)), 1),
        "citation_evidence_accuracy": (
            sum(item.document_id in relevant_documents for item in supporting),
            count if relevant_documents else 0,
        ),
        "automated_faithfulness": (int(bool(supporting)), 1),
        "numeric_unit_accuracy": (
            len(actual_quantities & expected_quantities),
            len(expected_quantities),
        ),
    }


def aggregate_metrics(
    cases: Iterable[dict[str, tuple[int, int]]], latencies: list[float]
) -> dict[str, dict[str, int | float | None]]:
    totals: dict[str, dict[str, int | float | None]] = {}
    for case in cases:
        for metric, (numerator, denominator) in case.items():
            result = totals.setdefault(metric, {"numerator": 0, "denominator": 0})
            result["numerator"] = (result["numerator"] or 0) + numerator
            result["denominator"] = (result["denominator"] or 0) + denominator
    ordered = sorted(latencies)
    for name, value in {
        "median_latency_ms": median(ordered) if ordered else None,
        "p95_latency_ms": ordered[math.ceil(len(ordered) * 0.95) - 1]
        if ordered
        else None,
    }.items():
        totals[name] = {
            "value": value,
            "numerator": len(ordered),
            "denominator": len(ordered),
        }
    return totals
