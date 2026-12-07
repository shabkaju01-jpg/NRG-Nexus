"""Benchmark runner for B04-01..B04-04 retrieval variants."""
import json
import math
from pathlib import Path
from typing import Any

from .models import RetrievalRequest
from .service import RetrievalService

VARIANTS = {
    "B04-01-dense-only": {"dense_weight": 1.0, "sparse_weight": 0.0},
    "B04-02-sparse-only": {"dense_weight": 0.0, "sparse_weight": 1.0},
    "B04-03-hybrid": {"dense_weight": 1.0, "sparse_weight": 1.0},
    "B04-04-hybrid-parent": {
        "dense_weight": 1.0,
        "sparse_weight": 1.0,
        "parent_budget_tokens": 2000,
    },
}

KS = [1, 3, 5, 10]


def recall_at_k(relevant: list[str], retrieved: list[str], k: int) -> float:
    if not relevant:
        return 0.0
    top_k = set(retrieved[:k])
    return len(set(relevant) & top_k) / len(relevant)


def precision_at_k(relevant: list[str], retrieved: list[str], k: int) -> float:
    if k == 0:
        return 0.0
    top_k = retrieved[:k]
    return sum(1 for r in top_k if r in relevant) / k


def ndcg_at_k(relevant: list[str], retrieved: list[str], k: int) -> float:
    rel_set = set(relevant)
    dcg = sum(
        1.0 / math.log2(i + 2)
        for i, r in enumerate(retrieved[:k])
        if r in rel_set
    )
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def mrr(relevant_list: list[list[str]], retrieved_list: list[list[str]]) -> float:
    total = 0.0
    for relevant, retrieved in zip(relevant_list, retrieved_list):
        rel_set = set(relevant)
        for rank, r in enumerate(retrieved, 1):
            if r in rel_set:
                total += 1.0 / rank
                break
    return total / len(relevant_list) if relevant_list else 0.0


class BenchmarkRunner:
    def __init__(self, service: RetrievalService) -> None:
        self._service = service

    def run(
        self,
        queries_fixture: Path,
        output: Path,
        top_k: int = 10,
    ) -> dict[str, Any]:
        queries = json.loads(queries_fixture.read_text(encoding="utf-8"))
        report: dict[str, Any] = {}

        for variant_name, variant_params in VARIANTS.items():
            metrics_per_k: dict[str, dict[str, float]] = {str(k): {} for k in KS}
            relevant_all: list[list[str]] = []
            retrieved_all: list[list[str]] = []

            for q in queries:
                query_text = q["query"]
                relevant = q.get("relevant_chunk_ids", [])

                request = RetrievalRequest(
                    query=query_text,
                    top_k=top_k,
                    dense_weight=variant_params.get("dense_weight", 1.0),
                    sparse_weight=variant_params.get("sparse_weight", 1.0),
                    parent_budget_tokens=int(variant_params.get(
                        "parent_budget_tokens", 2000
                    )),
                )
                try:
                    response = self._service.retrieve(request)
                    retrieved = [e.child_chunk_id for e in response.evidence]
                except Exception:
                    retrieved = []

                relevant_all.append(relevant)
                retrieved_all.append(retrieved)

            for k in KS:
                recalls = [
                    recall_at_k(rel, ret, k)
                    for rel, ret in zip(relevant_all, retrieved_all)
                ]
                precisions = [
                    precision_at_k(rel, ret, k)
                    for rel, ret in zip(relevant_all, retrieved_all)
                ]
                ndcgs = [
                    ndcg_at_k(rel, ret, k)
                    for rel, ret in zip(relevant_all, retrieved_all)
                ]

                n = len(queries)
                metrics_per_k[str(k)] = {
                    "recall": sum(recalls) / n if n else 0.0,
                    "precision": sum(precisions) / n if n else 0.0,
                    "ndcg": sum(ndcgs) / n if n else 0.0,
                }

            overall_mrr = mrr(relevant_all, retrieved_all)
            report[variant_name] = {
                "metrics_at_k": metrics_per_k,
                "mrr": overall_mrr,
            }

        # Write report
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        except OSError:
            pass

        return report
