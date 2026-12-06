"""Tests for RRF fusion with hand-verified calculations."""

from nrg_nexus.retrieval.fusion import rrf


def test_rrf_known_ranks():
    """5 dense + 5 sparse candidates, verify RRF scores to 1e-12."""
    dense = [("a", 0.1), ("b", 0.2), ("c", 0.3), ("d", 0.4), ("e", 0.5)]
    sparse = [("b", 5.0), ("c", 4.0), ("a", 3.0), ("f", 2.0), ("g", 1.0)]

    result = rrf(dense, sparse, k=60, dense_weight=1.0, sparse_weight=1.0, top_k=10)

    # Build expected: for each unique id, score = 1/(60+dense_rank) + 1/(60+sparse_rank)
    # a: dense_rank=1, sparse_rank=3 -> 1/61 + 1/63
    # b: dense_rank=2, sparse_rank=1 -> 1/62 + 1/61
    # c: dense_rank=3, sparse_rank=2 -> 1/63 + 1/62
    expected_a = 1 / 61 + 1 / 63
    expected_b = 1 / 62 + 1 / 61
    expected_c = 1 / 63 + 1 / 62
    expected_d = 1 / 64  # sparse_rank=inf
    expected_e = 1 / 65
    expected_f = 1 / 64  # dense_rank=inf, sparse_rank=4
    expected_g = 1 / 65

    result_map = {r[0]: r[1] for r in result}

    assert abs(result_map["a"] - expected_a) < 1e-12
    assert abs(result_map["b"] - expected_b) < 1e-12
    assert abs(result_map["c"] - expected_c) < 1e-12
    assert abs(result_map["d"] - expected_d) < 1e-12
    assert abs(result_map["e"] - expected_e) < 1e-12
    assert abs(result_map["f"] - expected_f) < 1e-12
    assert abs(result_map["g"] - expected_g) < 1e-12


def test_rrf_same_candidate_scores_sum():
    """Same candidate in both lists: scores should sum."""
    dense = [("x", 0.1)]
    sparse = [("x", 5.0)]
    result = rrf(dense, sparse, k=60, top_k=1)
    assert len(result) == 1
    cid, score, dr, sr = result[0]
    assert cid == "x"
    assert abs(score - (1 / 61 + 1 / 61)) < 1e-12
    assert dr == 1
    assert sr == 1


def test_rrf_dense_only():
    """sparse_weight=0.0 -> order determined by dense ranks only."""
    dense = [("a", 0.1), ("b", 0.2), ("c", 0.3)]
    sparse = [("c", 10.0), ("b", 9.0), ("a", 8.0)]
    result = rrf(dense, sparse, k=60, dense_weight=1.0, sparse_weight=0.0, top_k=3)
    ids = [r[0] for r in result]
    # Dense ranks: a=1, b=2, c=3 -> scores 1/61 > 1/62 > 1/63
    assert ids == ["a", "b", "c"]


def test_rrf_sparse_only():
    """dense_weight=0.0 -> order determined by sparse ranks only."""
    dense = [("c", 0.1), ("b", 0.2), ("a", 0.3)]
    sparse = [("a", 10.0), ("b", 9.0), ("c", 8.0)]
    result = rrf(dense, sparse, k=60, dense_weight=0.0, sparse_weight=1.0, top_k=3)
    ids = [r[0] for r in result]
    # Sparse ranks: a=1, b=2, c=3 -> scores 1/61 > 1/62 > 1/63
    assert ids == ["a", "b", "c"]


def test_rrf_tie_break_lexicographic():
    """Equal scores -> smaller child_chunk_id ranks first."""
    # Both at rank 1 from their respective single-item lists
    # "aa" and "bb" both have scores: 1/(60+1) if each in one list
    # Put them in symmetric positions
    dense = [("bb", 0.1), ("aa", 0.2)]
    sparse = [("aa", 5.0), ("bb", 4.0)]
    # aa: 1/(60+2) + 1/(60+1) = 1/62 + 1/61
    # bb: 1/(60+1) + 1/(60+2) = 1/61 + 1/62
    # Same score! Tie-break by lexicographic order -> "aa" < "bb"
    result = rrf(dense, sparse, k=60, top_k=2)
    assert result[0][0] == "aa"
    assert result[1][0] == "bb"


def test_rrf_top_k_limits_output():
    dense = [("a", 0.1), ("b", 0.2), ("c", 0.3), ("d", 0.4)]
    sparse = [("e", 1.0), ("f", 2.0), ("g", 3.0), ("h", 4.0)]
    result = rrf(dense, sparse, k=60, top_k=3)
    assert len(result) == 3


def test_rrf_empty_dense():
    sparse = [("a", 1.0), ("b", 2.0)]
    result = rrf([], sparse, k=60, top_k=2)
    assert len(result) == 2
    ids = [r[0] for r in result]
    assert ids == ["a", "b"]


def test_rrf_empty_sparse():
    dense = [("x", 0.1), ("y", 0.2)]
    result = rrf(dense, [], k=60, top_k=2)
    assert len(result) == 2
    ids = [r[0] for r in result]
    assert ids == ["x", "y"]


def test_rrf_stable_across_calls():
    dense = [("c", 0.3), ("a", 0.1), ("b", 0.2)]
    sparse = [("b", 1.0), ("a", 2.0), ("c", 3.0)]
    result1 = rrf(dense, sparse, k=60, top_k=3)
    result2 = rrf(dense, sparse, k=60, top_k=3)
    assert result1 == result2
