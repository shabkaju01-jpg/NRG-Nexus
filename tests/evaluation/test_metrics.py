"""Tests for retrieval evaluation metrics with hand-verified calculations."""
import math

from nrg_nexus.evaluation.retrieval.metrics import (
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


def test_recall_all_relevant():
    relevant = ["a", "b", "c"]
    retrieved = ["a", "b", "c", "d", "e"]
    assert recall_at_k(relevant, retrieved, 3) == 1.0
    assert recall_at_k(relevant, retrieved, 5) == 1.0


def test_recall_no_relevant():
    relevant = ["a", "b"]
    retrieved = ["x", "y", "z"]
    assert recall_at_k(relevant, retrieved, 3) == 0.0


def test_recall_partial():
    relevant = ["a", "b", "c"]
    retrieved = ["a", "x", "b"]
    # K=3: 2 relevant in top 3 of 3 total relevant
    assert abs(recall_at_k(relevant, retrieved, 3) - 2 / 3) < 1e-9


def test_recall_empty_relevant():
    assert recall_at_k([], ["a", "b"], 2) == 0.0


def test_precision_at_k_hand_verified():
    relevant = ["a", "b", "c"]
    retrieved = ["a", "x", "b", "y", "z"]
    # K=5: 2 relevant in top 5 -> 2/5 = 0.4
    assert abs(precision_at_k(relevant, retrieved, 5) - 0.4) < 1e-9
    # K=3: 2 relevant in top 3 -> 2/3
    assert abs(precision_at_k(relevant, retrieved, 3) - 2 / 3) < 1e-9


def test_precision_zero_k():
    assert precision_at_k(["a"], ["a", "b"], 0) == 0.0


def test_ndcg_at_k_hand_verified():
    # DCG@3 = 1/log2(1+1) + 0 + 1/log2(3+1)
    # = 1/log2(2) + 1/log2(4) = 1.0 + 0.5 = 1.5
    # IDCG@3 = 1/log2(2) + 1/log2(3) + 1/log2(4) (3 relevant docs)
    # = 1.0 + 1/log2(3) + 0.5
    relevant = ["a", "b", "c"]
    retrieved = ["a", "x", "c", "y"]
    dcg = 1 / math.log2(2) + 0 + 1 / math.log2(4)
    idcg = 1 / math.log2(2) + 1 / math.log2(3) + 1 / math.log2(4)
    expected = dcg / idcg
    assert abs(ndcg_at_k(relevant, retrieved, 3) - expected) < 1e-9


def test_ndcg_perfect_ranking():
    relevant = ["a", "b", "c"]
    retrieved = ["a", "b", "c"]
    assert abs(ndcg_at_k(relevant, retrieved, 3) - 1.0) < 1e-9


def test_ndcg_no_relevant_retrieved():
    relevant = ["a", "b"]
    retrieved = ["x", "y", "z"]
    assert ndcg_at_k(relevant, retrieved, 3) == 0.0


def test_mrr_first_at_rank_1():
    relevant = [["a", "b"]]
    retrieved = [["a", "x", "y"]]
    assert abs(mrr(relevant, retrieved) - 1.0) < 1e-9


def test_mrr_first_at_rank_2():
    relevant = [["b"]]
    retrieved = [["a", "b", "c"]]
    assert abs(mrr(relevant, retrieved) - 0.5) < 1e-9


def test_mrr_no_relevant():
    relevant = [["a"]]
    retrieved = [["x", "y", "z"]]
    assert mrr(relevant, retrieved) == 0.0


def test_mrr_multiple_queries():
    relevant = [["a"], ["b"], ["c"]]
    retrieved = [["a", "x"], ["x", "b"], ["x", "y", "c"]]
    expected = (1.0 + 0.5 + 1 / 3) / 3
    assert abs(mrr(relevant, retrieved) - expected) < 1e-9


def test_recall_fewer_than_k():
    relevant = ["a", "b"]
    retrieved = ["a"]  # Only 1 result
    assert abs(recall_at_k(relevant, retrieved, 10) - 0.5) < 1e-9


def test_precision_fewer_than_k():
    relevant = ["a", "b"]
    retrieved = ["a"]  # Only 1 result, K=5
    assert abs(precision_at_k(relevant, retrieved, 5) - 1 / 5) < 1e-9


def test_duplicate_ids_in_retrieved():
    """Duplicate retrieved IDs should be handled (counted as separate)."""
    relevant = ["a"]
    retrieved = ["a", "a", "b"]
    # With duplicates, recall@1 should still be 1.0
    assert recall_at_k(relevant, retrieved, 1) == 1.0


def test_mrr_empty():
    assert mrr([], []) == 0.0
