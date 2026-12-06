"""Reciprocal Rank Fusion (RRF) over dense and sparse candidate lists."""


def rrf(
    dense_candidates: list[tuple[str, float]],
    sparse_candidates: list[tuple[str, float]],
    *,
    k: int = 60,
    dense_weight: float = 1.0,
    sparse_weight: float = 1.0,
    top_k: int = 10,
) -> list[tuple[str, float, int | None, int | None]]:
    """Return (child_chunk_id, rrf_score, dense_rank, sparse_rank) sorted."""
    scores: dict[str, float] = {}
    dense_ranks: dict[str, int] = {}
    sparse_ranks: dict[str, int] = {}

    for rank, (cid, _) in enumerate(dense_candidates, 1):
        scores[cid] = scores.get(cid, 0.0) + dense_weight / (k + rank)
        dense_ranks[cid] = rank

    for rank, (cid, _) in enumerate(sparse_candidates, 1):
        scores[cid] = scores.get(cid, 0.0) + sparse_weight / (k + rank)
        sparse_ranks[cid] = rank

    ranked = sorted(
        scores.items(),
        key=lambda item: (-item[1], item[0]),
    )
    return [
        (cid, score, dense_ranks.get(cid), sparse_ranks.get(cid))
        for cid, score in ranked[:top_k]
    ]
