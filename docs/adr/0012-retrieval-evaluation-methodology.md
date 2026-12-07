# ADR 0012 — Retrieval evaluation methodology

Status: Accepted (Phase 04)

## Context

Phase 04 must establish a retrieval quality baseline to enable regression
detection in later phases. The evaluation requires:
1. A query fixture with ground-truth relevance labels.
2. Metrics that capture retrieval quality at multiple cutoffs.
3. A benchmark runner that covers all retrieval modes.
4. A decision on when to set minimum quality thresholds.

The corpus has 32 child chunks over 14 documents. Human relevance judgements
(relevant_chunk_ids per query) must be assigned manually to the fixture.

## Decision

**Fixture:** `tests/fixtures/retrieval_queries.json` — 10 queries. Each query
has a `relevant_chunk_ids` list (manual relevance judgements). In Phase 04 this
list is empty for all 10 queries (review finding F04-01, open). Baselines are
recorded as 0.0.

**Metrics at K=1,3,5,10:**
- Recall@K: |relevant ∩ top-K| / |relevant|
- Precision@K: |relevant ∩ top-K| / K
- nDCG@K: normalized discounted cumulative gain (binary relevance 0/1)
- MRR: mean reciprocal rank of first relevant result

**Variants:**
- B04-01: Dense only (dense_weight=1.0, sparse_weight=0.0)
- B04-02: Sparse only (dense_weight=0.0, sparse_weight=1.0)
- B04-03: Hybrid default (dense_weight=1.0, sparse_weight=1.0, rrf_k=60)
- B04-04: Hybrid + parent context (same as B04-03 with parent_budget_tokens=2000)

**No minimum threshold in Phase 04:** Minimum recall/precision/nDCG thresholds
are set in Phase 12 (evaluation and observability). Phase 04 baselines are
measurement evidence, not pass/fail gates.

**Benchmark report:** Written to `data/reports/retrieval/benchmark_<timestamp>.json`.

## Rationale

- **Binary relevance labels:** With 32 chunks and 10 queries, graded relevance
  (0–3) would be difficult to assign consistently. Binary relevant/not-relevant
  is sufficient for a first benchmark.
- **K=1,3,5,10 cutoffs:** These capture performance for single-answer lookups
  (K=1), short context windows (K=3), and standard RAG top-K settings (K=5, K=10).
- **MRR alongside Recall/Precision/nDCG:** MRR measures how quickly the first
  relevant result appears, which matters for latency-sensitive Phase 05 usage.
- **Deferring thresholds to Phase 12:** Setting a threshold before the fixture
  is populated would be arbitrary. The Phase 04 mandate is to establish
  infrastructure and record baselines. Quality gating belongs to Phase 12.
- **Four variants:** Comparing dense-only, sparse-only, and both hybrid modes
  isolates the contribution of each retriever and verifies that hybrid does not
  regress against either single-mode baseline.

## Consequences

- Phase 04 benchmark metrics are all 0.0 (empty fixture, TD-005). This is
  expected and does not indicate a code failure.
- Before Phase 12, the fixture must be populated with human relevance judgements
  for the 10 queries against the 32 Phase 03-indexed child chunks.
- The benchmark infrastructure (BenchmarkRunner, CLI `benchmark` command,
  report format) is complete and correct; it handles empty fixtures gracefully.
- Baselines established in Phase 04 are recorded in
  `data/reports/retrieval/benchmark_<timestamp>.json` and in the Phase 04
  handoff (docs/handoffs/phase-04.md).
- Phase 12 will set minimum thresholds and add regression protection; any
  change to the index or retrieval parameters after that must re-run the
  benchmark and pass the thresholds.
