# Product requirements
Independent energy intelligence practice PoC for learning document Q&A, source-grounded corporate research, fictional plant analysis and Canadian electricity benchmarks. Users need citations, charts, transparent uncertainty and local runtime. Out of scope: actual plant control, real NRG operations, live forecasting guarantees, enterprise deployment. Success measured by retrieval, grounded answers and deterministic analytics.

## Phase 03 status
Embedding and indexing delivered: local, provenance-preserving, CPU-only
vector index over the ingested corpus, ready for Phase 04 hybrid retrieval
under the published output contract (docs/ARCHITECTURE.md). No retrieval
accuracy is claimed in Phase 03.

## Phase 04 — Hybrid retrieval (delivered)

**Goal:** Fuse dense (ChromaDB cosine) and sparse (Okapi BM25) retrieval
into a ranked, fully provenance-annotated evidence list ready for Phase 05
grounded generation. No LLM, no paid API, no answer generation in Phase 04.

**Product requirements met:**
- Hybrid retrieval combining ChromaDB cosine distance and Okapi BM25
  (k1=1.5, b=0.75) fused via Reciprocal Rank Fusion (k=60) covers both
  semantic paraphrase queries and lexically exact keyword queries.
- Active-version filtering enforces that stale indexed documents are never
  served; evidence always reflects the ingestion registry's current version.
- Every EvidenceItem carries full source provenance (document_id, version_id,
  source_type, source_uri, relative_path, section_titles, page_numbers,
  content_sha256, is_synthetic, license, publication_date).
- Metadata filter allowlist (source_type, is_synthetic, document_id,
  source_id) with parameterized SQL prevents filter injection.
- Parent context expansion (up to 2000 tokens, SnapshotTokenizer) expands
  each child chunk to its parent text, enabling coherent context for
  Phase 05.
- Retrieval observability: per-stage latency (embedding, dense_query,
  sparse_query, fusion, parent_expansion, total) stored in diagnostics and
  written to data/reports/retrieval/.
- Benchmark variants B04-01 (dense only), B04-02 (sparse only), B04-03
  (hybrid), B04-04 (hybrid + parent context) establish the Phase 04 baseline.
- Phase boundary strictly enforced: no LLM, Ollama, OpenAI or answer
  generation code in src/nrg_nexus/retrieval/ (AC-04-045 PASS).

**Retrieval accuracy note:** Phase 04 benchmark metrics are 0.0 baselines
because the fixture (tests/fixtures/retrieval_queries.json) has empty
relevant_chunk_ids (review finding F04-01, open). No minimum threshold is
required in Phase 04; thresholds are set in Phase 12. Evidence relevance
does not imply answer correctness.

**Delivery:** Branch feat/phase-04-hybrid-retrieval. 308 tests pass,
86.11% coverage on nrg_nexus.retrieval (≥85% required), 44/45 ACs pass
(AC-04-034 partial — parent ordering by RRF score instead of sequence_number,
no test failure, review finding F04-06 minor). 7 non-blocking review findings,
all annotation/methodology quality. 0 blocking failures.
