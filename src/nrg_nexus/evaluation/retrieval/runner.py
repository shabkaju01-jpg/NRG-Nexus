"""Evaluation runner."""

from .metrics import mrr, ndcg_at_k, precision_at_k, recall_at_k
from .models import EvaluationQuery, EvaluationResult, MetricsAtK

KS = [1, 3, 5, 10]


class EvaluationRunner:
    def run(
        self,
        queries: list[EvaluationQuery],
        retrieved_map: dict[str, list[str]],
    ) -> list[EvaluationResult]:
        results = []
        for q in queries:
            retrieved = retrieved_map.get(q.query_id, [])
            # Deduplicate while preserving order
            seen: set[str] = set()
            deduped: list[str] = []
            for r in retrieved:
                if r not in seen:
                    seen.add(r)
                    deduped.append(r)

            metrics = []
            for k in KS:
                metrics.append(
                    MetricsAtK(
                        k=k,
                        recall=recall_at_k(q.relevant_chunk_ids, deduped, k),
                        precision=precision_at_k(q.relevant_chunk_ids, deduped, k),
                        ndcg=ndcg_at_k(q.relevant_chunk_ids, deduped, k),
                    )
                )
            query_mrr = mrr([q.relevant_chunk_ids], [deduped])
            results.append(
                EvaluationResult(
                    query_id=q.query_id,
                    retrieved_chunk_ids=deduped,
                    metrics=metrics,
                    mrr=query_mrr,
                )
            )
        return results
