"""Retrieval evaluation metrics."""
import math


def recall_at_k(relevant: list[str], retrieved: list[str], k: int) -> float:
    """Recall@K = |relevant ∩ top-K| / |relevant|"""
    if not relevant:
        return 0.0
    top_k = set(retrieved[:k])
    return len(set(relevant) & top_k) / len(relevant)


def precision_at_k(relevant: list[str], retrieved: list[str], k: int) -> float:
    """Precision@K = |relevant ∩ top-K| / K"""
    if k == 0:
        return 0.0
    top_k = retrieved[:k]
    hits = sum(1 for r in top_k if r in set(relevant))
    return hits / k


def ndcg_at_k(relevant: list[str], retrieved: list[str], k: int) -> float:
    """nDCG@K with binary relevance (0 or 1)."""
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
    """Mean Reciprocal Rank across a query set."""
    if not relevant_list:
        return 0.0
    total = 0.0
    for relevant, retrieved in zip(relevant_list, retrieved_list):
        rel_set = set(relevant)
        for rank, r in enumerate(retrieved, 1):
            if r in rel_set:
                total += 1.0 / rank
                break
    return total / len(relevant_list)
