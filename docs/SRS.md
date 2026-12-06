# Software requirements
- FR-01: Establish reproducible configuration and workflow
- FR-02: Parse and version documents with provenance
- FR-03: Build CPU embeddings and persistent index
- FR-04: Fuse dense and BM25 retrieval and rerank
- FR-05: Generate cited answers and abstain without evidence
- FR-06: Validate filters and bounded decomposition
- FR-07: Route and execute allowlisted tools
- FR-08: Extract validated entities and edges
- FR-09: Retrieve bounded multi-hop evidence
- FR-10: Query Canada and synthetic data separately with coverage
- FR-11: Expose API and Streamlit UI with sources
- FR-12: Measure retrieval and answer quality and latency
- FR-13: Test injection, SSRF, uploads and tool restrictions
- FR-14: Document local deployment and reproducible CI
Targets (not results): recall@5 ≥90%, faithfulness ≥90%, citation validity 100%, abstention ≥95%, coverage ≥85%, zero critical security findings. Establish CPU latency baseline. Each phase must refine acceptance tests before implementation.

## FR-03 acceptance (Phase 03, delivered)
CPU MiniLM 384-dim embeddings, 26 parent / 32 child chunks over 14 eligible
dataset documents, version-aware ChromaDB index (cosine), persistent cache
(32 entries), idempotent repeat runs, reconciliation clean. See
.kiro/specs/03-embedding-and-indexing and docs/TRACEABILITY.md.

## FR-04 system requirements (Phase 04, delivered)

**FR-04-001 — Query validation:** Reject empty strings, whitespace-only strings, and
queries exceeding 512 Unicode code points (after strip); raise ERR-RET-001.

**FR-04-002 — Query normalization:** Lower-case and collapse whitespace; preserve
original in diagnostics.

**FR-04-003 — Configuration validation:** Accept top_k (1–50), rrf_k (10–200),
dense_weight (0.0–1.0), sparse_weight (0.0–1.0), parent_budget_tokens (100–4000);
reject out-of-range values with ERR-RET-002.

**FR-04-004 — Active collection:** Read active_generation_id from indexing_meta
(Phase 03 SQLite registry); raise ERR-RET-003 if absent.

**FR-04-005 — Query embedding:** Use SentenceTransformerProvider with same pinned
model, revision, dimension (384), and normalization as Phase 03
(all-MiniLM-L6-v2 @ 1110a243, CPU, L2-normalized); reject any fingerprint mismatch.

**FR-04-006 — ChromaDB query:** Call collection.query() read-only; never call
upsert, delete, get_or_create_collection or create_collection.

**FR-04-007 — Active-vector filtering:** Discard any chunk not in index_entries
(status='active') and indexed_document_versions (status='active').

**FR-04-008 — Stale-version exclusion:** Exclude chunks from documents whose
indexed version differs from the ingestion registry's current version; record
ERR-RET-004 diagnostic per excluded document.

**FR-04-009 — Dense candidate list:** Produce (child_chunk_id, cosine_distance)
ordered by ascending distance; dense rank = i+1.

**FR-04-010 — Sparse index storage:** Maintain custom inverted index in
data/databases/sparse_index.sqlite3 with tables: sparse_meta, sparse_documents,
sparse_terms, sparse_postings, sparse_statistics, sparse_sync_runs. Never
modify ingestion or indexing registries.

**FR-04-011 — BM25 tokenization:** Lower-case, strip punctuation (keep
hyphens between alphanumeric), split on whitespace, discard tokens length
< 2 or > 64. No stopword removal.

**FR-04-012 — Sparse index sync:** Incremental sync in a single SQLite transaction:
insert new active child chunks, update postings, remove retired chunks; record
each run in sparse_sync_runs.

**FR-04-013 — BM25 scoring:** Okapi BM25 with k1=1.5, b=0.75:
TF(t,d) = (freq(t,d)*(k1+1)) / (freq(t,d) + k1*(1-b+b*(|d|/avgdl)));
IDF(t) = ln((N-df(t)+0.5)/(df(t)+0.5)+1); BM25(q,d) = sum_t(IDF*TF).

**FR-04-014 — Sparse query:** Retrieve postings for query terms only; return
top-K by descending BM25 score, restricted to active child_chunk_ids.

**FR-04-015 — Stale-version exclusion for sparse:** Same policy as FR-04-008.

**FR-04-016 — Sparse candidate list:** Produce (child_chunk_id, bm25_score)
ordered by descending score; sparse rank = i+1.

**FR-04-017 — RRF fusion:** rrf_score(d) = dense_weight/(rrf_k+dense_rank)
+ sparse_weight/(rrf_k+sparse_rank); k=60, weights 1.0/1.0 by default; absent
rank contributes 0. Never compare or sum raw BM25 scores and cosine distances.

**FR-04-018 — Top-K selection:** Sort by descending rrf_score; tie-break by
ascending child_chunk_id (lexicographic); return top top_k.

**FR-04-019 — Filter allowlist:** Accept only: source_type, is_synthetic,
document_id, source_id; reject any other key with ERR-RET-005 before any DB access.

**FR-04-020 — Filter value validation:** source_type ∈ {public_summary, synthetic,
reference, external_market}; is_synthetic ∈ {True, False}; document_id/source_id
matching ^[A-Za-z0-9_-]{1,128}$.

**FR-04-021 — Filter application:** Validated filters passed as ChromaDB where
clause (dense) and SQL predicates with bound parameters (sparse).

**FR-04-022 — Injection prevention:** No filter value interpolated into SQL;
all sparse SQL uses parameterized statements.

**FR-04-023 — Parent lookup:** Load parent_chunks row by joining
child_chunks.parent_chunk_id → parent_chunks within same generation_id.

**FR-04-024 — Token budget:** Use SnapshotTokenizer to count cumulative parent
context tokens; stop at parent_budget_tokens (default 2000); never truncate a parent.

**FR-04-025 — Context ordering:** Multiple children sharing same parent: include
parent text once, ordered by parent sequence_number; deduplicate by parent_chunk_id.

**FR-04-026 — Context inclusion:** EvidenceItem.context_text = unmodified
ParentChunk.text from parent_chunks.payload.

**FR-04-027 — Citation metadata:** Every EvidenceItem carries: child_chunk_id,
parent_chunk_id, document_id, version_id, source_type, source_uri, relative_path,
section_titles, page_numbers, content_sha256, is_synthetic, license, publication_date.

**FR-04-028 — Score fields:** Every EvidenceItem carries: rrf_score, dense_rank
(int|None), sparse_rank (int|None), cosine_distance (float|None), bm25_score (float|None).

**FR-04-029 — Evidence deduplication:** Keep highest rrf_score for any duplicate
child_chunk_id.

**FR-04-030 — Source isolation:** synthetic documents flagged via is_synthetic=True;
retrieval layer never suppresses by source classification.

**FR-04-031 — Stage latency:** Record wall-clock ms for: embedding, dense_query,
sparse_query, fusion, parent_expansion, total in RetrievalDiagnostics.stage_latencies_ms.

**FR-04-032 — Retrieval event logging:** Persist structured JSON to
data/reports/retrieval/<run_id>.json; never log raw text or embeddings.

**FR-04-033 — Health check:** validate() confirms: active Phase 03 generation,
sparse index synchronized, Phase 03 reconciliation clean.

**Non-functional requirements (NFR-04-001..NFR-04-011):** CPU-only execution,
deterministic results (lexicographic tie-break), latency baseline recorded,
idempotent sync, parameterized SQL, full provenance traceability, injectable
Protocol interfaces, Phase 02/03 behavior preserved, offline CI, evaluation-data
isolation, no Phase 05 code.

**Coverage:** 86.11% on nrg_nexus.retrieval (required ≥85%). 308 tests pass,
5 skipped (3 actual_model, 2 pre-existing TD). 44/45 ACs pass; 1 partial
(AC-04-034, parent ordering minor deviation). 7 non-blocking review findings.
