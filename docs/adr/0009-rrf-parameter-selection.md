# ADR 0009 — RRF algorithm parameter selection (k=60)

Status: Accepted (Phase 04)

## Context

Phase 04 uses Reciprocal Rank Fusion (RRF) to combine dense (ChromaDB cosine)
and sparse (BM25) candidate lists into a single ranked evidence list.

RRF is defined as:
```
rrf_score(d) = sum_over_retrievers [ weight / (k + rank(d)) ]
```

The key parameter is `k` (the RRF smoothing constant). The choices were:
- k=60 (the value from the original Cormack et al. 2009 paper)
- A tuned value from experiments
- An arbitrary default

The weights for dense and sparse contributions are also configurable
(dense_weight, sparse_weight).

## Decision

Default RRF k=60, dense_weight=1.0, sparse_weight=1.0.

`k` has a valid range of 10–200 (configurable per request via `RetrievalConfig`);
the default of 60 is the established empirical recommendation from the original
paper. Weights are fixed at 1.0/1.0 (equal contribution from both retrievers)
as the default; callers can override per request.

Raw BM25 scores and cosine distances are never compared, summed, or normalized
against each other. Rank positions are the only cross-list currency. This is
the defining property of RRF — it avoids the score scale mismatch problem.

## Rationale

- **k=60 is the standard default** from Cormack, Clarke, and Buettcher (2009),
  shown to be robust across a wide range of retrieval settings without tuning.
  Phase 04 establishes baselines; threshold tuning happens in Phase 12.
- **Equal weights (1.0/1.0)** treat dense and sparse as complementary and
  equally trusted. Asymmetric weighting is deferred until Phase 12 evaluation
  shows one retriever consistently outperforms the other.
- **No cross-score arithmetic:** BM25 scores (corpus-relative, unbounded) and
  cosine distances ([0, 2]) have incompatible scales. RRF rank positions sidestep
  this problem entirely and have been shown to outperform score normalization
  approaches in practice.
- **Determinism:** Ties in rrf_score are broken by ascending `child_chunk_id`
  (lexicographic), making results stable across repeated calls for the same
  query and unchanged index (NFR-04-002, AC-04-024).

## Consequences

- Results are deterministic given the same query, filters, top_k, and unchanged
  index state.
- k can be adjusted per request within [10, 200]; changing k at request time
  does not require rebuilding the index.
- Phase 12 evaluation may show that asymmetric weights or a different k
  improve recall and precision; this is tracked as future tuning work.
- Benchmark metrics are 0.0 baselines in Phase 04 (empty fixture, TD-005);
  actual RRF quality assessment is deferred to Phase 12.
